// Playhead in the score: a line that runs along the notes while the song plays, and the
// notes that sound right now light up. The preview SVG carries the musical time of every
// note head (data-w, data-l in whole notes, data-sys = line of music; see
// lilypond/studio-settings.ly), notes.json the tempo map to turn that into seconds.

import { notes, on } from "./core.js";
import { duration, player } from "./player.js";
import { el } from "./ui.js";

let paper = null;
let scroller = null;
let line = null;
let heads = [];     // [{el, start, end, sys}]
let onsets = [];    // [{sec, sys, x}] sorted by time, one per (time, line of music)
let systems = new Map(); // sys -> {top, bottom, right}
let geometry = false;    // positions measured for the current layout
let lit = new Set();
let lastSys = null;

/** Whole notes from the start -> seconds, via the tempo map (q = quarter-note position). */
function toSeconds(w, tempos) {
  const q = w * 4;
  let t = tempos[0] || { q: 0, sec: 0, bpm: 120 };
  for (const tp of tempos) if (tp.q <= q + 1e-9) t = tp;
  return t.sec + ((q - t.q) * 60) / t.bpm;
}

function tempoMap() {
  const tempos = (notes.data?.tempos || []).map((t) => ({ ...t }));
  if (!tempos.length) return [{ q: 0, sec: 0, bpm: 120 }];
  // notes.json from an older studio has no q yet: derive it from seconds and tempo
  for (let i = 0; i < tempos.length; i++) {
    if (tempos[i].q != null) continue;
    const p = tempos[i - 1];
    tempos[i].q = p ? p.q + ((tempos[i].sec - p.sec) * p.bpm) / 60 : 0;
  }
  return tempos;
}

/** Read the note heads of a freshly inserted score. */
export function collect() {
  const tempos = tempoMap();
  heads = [];
  for (const g of paper.querySelectorAll("g[data-w]")) {
    const w = Number(g.dataset.w);
    const l = Number(g.dataset.l) || 0;
    if (!Number.isFinite(w)) continue;
    const start = toSeconds(w, tempos);
    heads.push({ el: g, start, end: l > 0 ? toSeconds(w + l, tempos) : start + 0.05, sys: Number(g.dataset.sys) || 0 });
  }
  lit = new Set();
  lastSys = null;
  geometry = false;
  update(player.time);
}

function measure() {
  const base = paper.getBoundingClientRect();
  systems = new Map();
  for (const staff of paper.querySelectorAll("g.ly-staff")) {
    const r = staff.getBoundingClientRect();
    const sys = Number(staff.dataset.sys) || 0;
    const s = systems.get(sys) || { top: Infinity, bottom: -Infinity, left: Infinity, right: -Infinity };
    s.top = Math.min(s.top, r.top - base.top);
    s.bottom = Math.max(s.bottom, r.bottom - base.top);
    s.left = Math.min(s.left, r.left - base.left);
    s.right = Math.max(s.right, r.right - base.left);
    systems.set(sys, s);
  }
  const byKey = new Map();
  for (const h of heads) {
    const r = h.el.getBoundingClientRect();
    const x = r.left + r.width / 2 - base.left;
    const key = `${h.start.toFixed(3)}|${h.sys}`;
    const o = byKey.get(key);
    if (!o) byKey.set(key, { sec: h.start, sys: h.sys, x });
    else o.x = Math.min(o.x, x);
  }
  onsets = [...byKey.values()].sort((a, b) => a.sec - b.sec || a.sys - b.sys);
  geometry = true;
}

function place(t) {
  if (!onsets.length) return null;
  let i = -1;
  while (i + 1 < onsets.length && onsets[i + 1].sec <= t + 1e-6) i++;
  if (i < 0) return { x: onsets[0].x, sys: onsets[0].sys };
  const cur = onsets[i];
  const next = onsets[i + 1];
  const sys = systems.get(cur.sys);
  let x = cur.x;
  if (next && next.sec > cur.sec) {
    const f = Math.min(1, (t - cur.sec) / (next.sec - cur.sec));
    // the next note is on the next line: run on to the end of this one
    const target = next.sys === cur.sys ? next.x : sys ? sys.right - 4 : cur.x;
    x = cur.x + (target - cur.x) * f;
  } else if (sys) {
    const rest = Math.max(0.5, (duration() || cur.sec + 1) - cur.sec);
    x = cur.x + (sys.right - 4 - cur.x) * Math.min(1, (t - cur.sec) / rest);
  }
  return { x, sys: cur.sys };
}

function follow(sys) {
  if (!player.playing || sys === lastSys) return;
  lastSys = sys;
  const s = systems.get(sys);
  if (!s) return;
  const view = scroller.getBoundingClientRect();
  const base = paper.getBoundingClientRect();
  const top = base.top - view.top + scroller.scrollTop + s.top;
  const bottom = top + (s.bottom - s.top);
  if (top < scroller.scrollTop + 8 || bottom > scroller.scrollTop + scroller.clientHeight - 8) {
    scroller.scrollTo({ top: Math.max(0, top - 24), behavior: "smooth" });
  }
}

function update(t) {
  if (!paper || !line) return;
  const visible = enabled && heads.length > 0 && (player.playing || t > 0.01);
  line.hidden = !visible;
  if (!visible) {
    for (const g of lit) g.classList.remove("now");
    lit = new Set();
    return;
  }
  if (!geometry) measure();
  const now = new Set(heads.filter((h) => h.start <= t + 0.02 && t < h.end).map((h) => h.el));
  for (const g of lit) if (!now.has(g)) g.classList.remove("now");
  for (const g of now) if (!lit.has(g)) g.classList.add("now");
  lit = now;
  const p = place(t);
  const s = p && systems.get(p.sys);
  if (!s) {
    line.hidden = true;
    return;
  }
  line.style.transform = `translate(${p.x}px, ${s.top - 6}px)`;
  line.style.height = `${s.bottom - s.top + 12}px`;
  follow(p.sys);
}

export function initPlayhead(paperEl, scrollEl) {
  paper = paperEl;
  scroller = scrollEl;
  line = el("div.playhead", { hidden: true, "aria-hidden": "true" });
  paper.append(line);
  new ResizeObserver(() => {
    geometry = false;
    update(player.time);
  }).observe(paper);
  on("tick", (t) => update(t));
  on("transport", () => update(player.time));
  on("notes", () => heads.length && collect());
}

let enabled = true;

/** The score was replaced: keep the line element inside the paper. */
export function attach(on = true) {
  enabled = on;
  if (line && !line.isConnected) paper.append(line);
  collect();
}
