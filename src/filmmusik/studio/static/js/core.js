// Shared state, event bus, HTTP helper and the WebSocket link to the server.

export const state = {
  songs: new Map(),        // name -> summary from the server
  current: null,           // selected song name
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
  };
  try {
    return { ...defaults, ...JSON.parse(localStorage.getItem("klangbruecke") || "{}") };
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

export const songUrl = (name, file) => `/api/songs/${encodeURIComponent(name)}${file ? "/" + file : ""}`;
export const currentSong = () => (state.current ? state.songs.get(state.current) : null);

// --- songs --------------------------------------------------------------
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
  savePrefs();
  emit("song:select", state.songs.get(name));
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
