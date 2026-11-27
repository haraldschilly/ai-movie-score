// Footer number columns (reference image 1, bottom). Shows real data only:
// song facts when idle, the render log while mastering, played notes during playback.

import { currentSong, on, state } from "./core.js";
import { $, el, pad, upper } from "./ui.js";

const MAX = 40;
let items = [];

export function push(text, cls = "") {
  items.push({ text, cls });
  if (items.length > MAX) items = items.slice(-MAX);
  render();
}

export function clear() {
  items = [];
  render();
}

function render() {
  const box = $("#ticker");
  box.replaceChildren(...items.slice(-14).reverse().map((i) => el(`span${i.cls ? "." + i.cls : ""}`, {}, i.text)));
}

function idle(song) {
  if (!song) return;
  // newest item is shown first, so push the facts in reverse reading order
  const facts = [`${upper(song.name)} · ${song.file}`];
  if (song.duration) facts.push(`${song.duration.toFixed(1)} S · ${pad(song.bars || 0)} TAKTE`);
  for (const t of song.tracks || []) {
    facts.push(`${pad((t.channel ?? 0) + 1)} · ${upper(t.name)} · ${upper(t.instrument || "")} · ${pad(t.count, 3)}`);
  }
  if (song.engrave?.seconds) facts.push(`GESETZT IN ${song.engrave.seconds.toFixed(2)} S`);
  items = facts.reverse().map((text) => ({ text, cls: "" }));
  render();
}

export function initTicker() {
  on("song:select", idle);
  on("ws:master_started", (m) => m.name === state.current && clear());
  on("ws:master_log", (m) => {
    if (m.name !== state.current) return;
    push(upper(m.line.replace(/^\s+/, "")), /fehler|error/i.test(m.line) ? "err" : "");
  });
  on("ws:master_done", (m) => m.name === state.current && push(m.ok ? "MASTER FERTIG" : "MASTER FEHLGESCHLAGEN", m.ok ? "" : "err"));
  on("song:update", (s) => {
    if (!state.mastering.size && !state.playing) idle(currentSong() || s);
  });
}
