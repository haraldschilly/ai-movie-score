// Shared state, event bus, HTTP helper and the WebSocket link to the server.

export const state = {
  songs: new Map(),        // song ID ("band", "nachtwald/01-vorspann") -> summary from the server
  films: [],               // film folders: {name, title, notes, summary}
  current: null,           // selected song ID
  status: {},              // system status (LilyPond, FluidSynth, …)
  engraving: null,         // song currently being engraved
  mastering: new Set(),    // songs with a running master job
  chat: { available: false },
  connected: false,
  editorDirty: false,      // unsaved changes in the code editor
  view: "score",
  prefs: loadPrefs(),
};

function loadPrefs() {
  const defaults = {
    follow: true,
    palette: "abendrot",
    sounds: true,
    engineer: false,
    split: window.innerWidth >= 1600, // score and code side by side on big screens
    chat: window.innerWidth >= 1200,  // chat column open; folded on small screens
    last: null,
    project: null,  // film the song list shows ("" = Einzelstücke, null = never picked)
    lastIn: {},     // project -> the song open there last
  };
  try {
    const { folded, ...saved } = JSON.parse(localStorage.getItem("klangbruecke") || "{}"); // folded: before the film bar
    return { ...defaults, ...saved };
  } catch {
    return defaults;
  }
}

export function savePrefs() {
  localStorage.setItem("klangbruecke", JSON.stringify(state.prefs));
}

// --- event bus ----------------------------------------------------------
const bus = new EventTarget();
export const on = (type, fn) => bus.addEventListener(type, (e) => fn(e.detail));
export const emit = (type, detail) => bus.dispatchEvent(new CustomEvent(type, { detail }));

// --- HTTP ---------------------------------------------------------------
export async function api(path, { method = "GET", body } = {}) {
  const res = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  return { ok: res.ok, status: res.status, data };
}

// a film's song travels as one URL segment: nachtwald/01-vorspann -> nachtwald~01-vorspann
export const songUrl = (name, file) =>
  `/api/songs/${encodeURIComponent(name.replace("/", "~"))}${file ? "/" + file : ""}`;
export const filmOf = (song) => (song?.film ? state.films.find((f) => f.name === song.film) : null);
export const currentSong = () => (state.current ? state.songs.get(state.current) : null);

// --- projects: the song list shows one film at a time ("" = the Einzelstücke) -----
// The open song always belongs to the active project; an empty film has no open song.
export const projectOf = (name) => state.songs.get(name)?.film ?? "";
const known = (p) =>
  p === "" || state.films.some((f) => f.name === p) || [...state.songs.values()].some((s) => s.film === p);

/** The active project; a film whose folder is gone falls back to the open song's one. */
export function project() {
  const p = state.prefs.project;
  if (typeof p === "string" && known(p)) return p;
  return state.current ? projectOf(state.current) : "";
}

export const projectTitle = (p = project()) =>
  p === "" ? "Einzelstücke" : state.films.find((f) => f.name === p)?.title || p;
export const projectSongs = (p = project()) => [...state.songs.values()].filter((s) => (s.film ?? "") === p);
export const latestIn = (p = project()) => projectSongs(p).sort((a, b) => b.mtime - a.mtime)[0]?.name ?? null;

function enterProject(p, user) {
  const from = state.prefs.project;
  if (from === p) return;
  state.prefs.project = p;
  emit("project", { project: p, from, user });
}

// --- songs --------------------------------------------------------------
export function setFilms(list) {
  state.films = list || [];
  emit("films", state.films);
}

export function setSongs(list) {
  state.songs = new Map(list.map((s) => [s.name, s]));
  emit("songs", state.songs);
}

export function updateSong(song) {
  if (!song) return;
  state.songs.set(song.name, song);
  emit("songs", state.songs);
  if (song.name === state.current) emit("song:update", song);
}

export function select(name, { user = false } = {}) {
  if (!state.songs.has(name)) return;
  if (name === state.current) return;
  if (!user && state.editorDirty) return; // never pull the rug while someone types
  state.current = name;
  state.prefs.last = name;
  const p = projectOf(name);
  state.prefs.lastIn = { ...state.prefs.lastIn, [p]: name };
  enterProject(p, user); // "Folgen" into another film takes the list along
  savePrefs();
  emit("song:select", state.songs.get(name));
}

/** No song open: an empty film. The stage shows a hint card instead of another film's song. */
export function clearSong() {
  state.current = null;
  notes.key = null; // the old song's tracks must not linger in mixer, ticker or playhead
  notes.data = null;
  emit("song:select", null);
}

/** Switch the song list to another film: open the song last open there, else its newest. */
export function setProject(p) {
  enterProject(p, true);
  savePrefs();
  const last = state.prefs.lastIn?.[p];
  const pick = last && state.songs.has(last) && projectOf(last) === p ? last : latestIn(p);
  if (pick) select(pick, { user: true });
  else clearSong();
}

// --- WebSocket ----------------------------------------------------------
let ws = null;
let retry = 500;

export function send(msg) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(msg));
    return true;
  }
  return false;
}

export function connect() {
  ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  ws.onopen = () => {
    retry = 500;
    state.connected = true;
    emit("link", true);
  };
  ws.onmessage = (e) => {
    const msg = JSON.parse(e.data);
    emit("ws", msg);
    emit(`ws:${msg.type}`, msg);
  };
  ws.onclose = () => {
    state.connected = false;
    emit("link", false);
    setTimeout(connect, retry);
    retry = Math.min(retry * 2, 8000);
  };
}

// --- notes.json of the current song (tracks, tempo map, bars) ---------------
export const notes = { key: null, data: null };

export async function loadNotes(song) {
  if (!song?.engrave?.score_version) return;
  const key = `${song.name}@${song.engrave.score_version}`;
  if (key === notes.key) return;
  const r = await api(songUrl(song.name, "notes"));
  if (!r.ok || state.current !== song.name) return;
  notes.key = key;
  notes.data = r.data;
  emit("notes", r.data);
}
