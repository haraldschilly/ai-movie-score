// Klangbrücke – entry point: connects to the studio server and wires all panels.

import { connect, emit, loadNotes, on, select, setSongs, state, updateSong } from "./core.js";
import { initAnalysis } from "./analysis.js";
import { followLatest, initBridge } from "./bridge.js";
import { initChat } from "./chat.js";
import { initEditor } from "./editor.js";
import { initMixer } from "./mixer.js";
import { initPlayer } from "./player.js";
import { initScore } from "./score.js";
import { blip } from "./sfx.js";
import { initSongList } from "./songlist.js";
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

on("song:select", loadNotes);
on("song:update", loadNotes);

// --- server events -------------------------------------------------------
on("ws:hello", (m) => {
  state.status = m.status || {};
  state.engraving = m.engraving;
  state.mastering = new Set(m.mastering || []);
  state.chat = m.chat || { available: false };
  setSongs(m.songs || []);
  emit("status", state.status);
  emit("chat:state", state.chat);
  const wanted = state.current || state.prefs.last;
  if (wanted && state.songs.has(wanted)) {
    const keep = state.current;
    state.current = null; // force a fresh render after reconnect
    select(keep || wanted, { user: true });
  } else if (state.songs.size) {
    const latest = [...state.songs.values()].sort((a, b) => b.mtime - a.mtime)[0];
    select(latest.name, { user: true });
  }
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

on("ws:song_removed", (m) => {
  state.songs.delete(m.name);
  emit("songs", state.songs);
  if (state.current === m.name) {
    state.current = null;
    followLatest();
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
