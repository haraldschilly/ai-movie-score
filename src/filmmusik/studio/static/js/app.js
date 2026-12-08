// Klangbrücke – entry point: connects to the studio server and wires all panels.

import {
  clearSong, connect, emit, latestIn, loadNotes, on, project, projectOf, select, setFilms, setSongs, state, updateSong,
} from "./core.js";
import { initAnalysis } from "./analysis.js";
import { initBridge } from "./bridge.js";
import { initChat } from "./chat.js";
import { initEditor } from "./editor.js";
import { initMixer } from "./mixer.js";
import { initNewFilm } from "./newfilm.js";
import { initPlayer } from "./player.js";
import { initScore } from "./score.js";
import { blip } from "./sfx.js";
import { initSongList } from "./songlist.js";
import { initTechnik } from "./technik.js";
import { initTicker } from "./ticker.js";
import { initTracks } from "./tracks.js";
import { initTransport } from "./transport.js";
import { initTooltips } from "./ui.js";

initTooltips();
initBridge();
initSongList();
initScore();
initEditor();
initPlayer();
initTransport();
initMixer();
initTracks();
initAnalysis();
initTicker();
initChat();
initNewFilm();
initTechnik();

on("song:select", loadNotes);
on("song:update", loadNotes);

// --- server events -------------------------------------------------------
on("ws:hello", (m) => {
  state.status = m.status || {};
  state.engraving = m.engraving;
  state.mastering = new Set(m.mastering || []);
  state.chat = m.chat || { available: false };
  setFilms(m.films || []);
  setSongs(m.songs || []);
  emit("status", state.status);
  emit("chat:state", state.chat);
  // after a reconnect: stay on the open song. At the start: stay in the film picked last time,
  // there with "Folgen" on the song that was changed last (that is where the work is), otherwise
  // the one open last. First visit (or that film is gone): the same choice over all songs.
  const keep = state.current && state.songs.has(state.current) ? state.current : null;
  const saved = state.prefs.project;
  const inSaved = typeof saved === "string" && project() === saved;
  const latest = inSaved ? latestIn(saved) : [...state.songs.values()].sort((a, b) => b.mtime - a.mtime)[0]?.name;
  const last = inSaved ? state.prefs.lastIn?.[saved] : state.prefs.last;
  const wanted = [keep, state.prefs.follow ? latest : last, latest]
    .find((n) => n && state.songs.has(n) && (!inSaved || n === keep || projectOf(n) === saved));
  state.current = null; // force a fresh render after reconnect
  if (wanted) select(wanted, { user: true });
  else clearSong(); // an empty film, or no songs at all
});

on("ws:status", (m) => {
  state.status = m.status;
  emit("status", state.status);
});

on("ws:engrave_started", (m) => {
  state.engraving = m.name;
  emit("engraving", m.name);
});

on("ws:song_updated", (m) => {
  if (state.engraving === m.name) state.engraving = null;
  updateSong(m.song);
  emit("engraving", null);
  if (m.song?.engrave?.errors?.length && m.name === state.current) blip("alert");
});

on("ws:song_changed", (m) => {
  if (state.prefs.follow && m.name !== state.current) select(m.name);
});

on("ws:song_added", (m) => {
  // the summary arrives with the first song_updated; refresh the list now
  fetch("/api/songs")
    .then((r) => r.json())
    .then((list) => {
      setSongs(list);
      if (state.prefs.follow) select(m.name);
    });
});

on("ws:films_changed", (m) => setFilms(m.films));

on("ws:song_removed", (m) => {
  state.songs.delete(m.name);
  emit("songs", state.songs);
  if (state.current === m.name) {
    // stay in the film: its newest song, or the hint card when it was the last one
    const next = latestIn(project());
    state.current = null;
    if (next) select(next, { user: true });
    else clearSong();
  }
});

on("ws:master_started", (m) => {
  state.mastering.add(m.name);
  emit("mastering", m.name);
});
on("ws:master_done", (m) => {
  state.mastering.delete(m.name);
  emit("mastering", m.name);
  if (m.name === state.current) blip(m.ok ? "done" : "alert");
});
on("ws:master_updated", (m) => updateSong(m.song));

on("follow", (name) => select(name));

connect();
