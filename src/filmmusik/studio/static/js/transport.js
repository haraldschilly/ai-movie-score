// Transport wheel (segmented ring like the round control in reference image 2)
// and the framed LCD with time, bar and beat.

import { currentSong, notes, on } from "./core.js";
import { pause, player, position, seek, setLoop, setMode, setRate, stop, toggle } from "./player.js";
import { blip } from "./sfx.js";
import { $, fmtTime, upper } from "./ui.js";

const SVG = "http://www.w3.org/2000/svg";
const C = 100;          // centre of the 200×200 view box
const R_OUT = 97;
const R_IN = 60;
const R_CORE = 52;
const GAP = 3.2;        // degrees of black seam between segments

// clockwise from the top
const SEGMENTS = [
  { id: "start", color: "--c1", tip: "Zum Anfang (Taste Pos1)", icon: "start" },
  { id: "faster", color: "--c3", tip: "Schneller anhören (ändert die Noten nicht)", icon: "plus" },
  { id: "loop", color: "--c4", tip: "Schleife: spielt das Stück immer wieder", icon: "loop" },
  { id: "stop", color: "--c2", tip: "Stopp", icon: "stop" },
  { id: "mode", color: "--c5", tip: "LIVE: die Noten mit Mischpult. MP3: die fertige Datei für deinen Film.", icon: "mode" },
  { id: "slower", color: "--c3", tip: "Langsamer anhören (ändert die Noten nicht)", icon: "minus" },
];

const polar = (deg, r) => {
  const a = ((deg - 90) * Math.PI) / 180;
  return [C + r * Math.cos(a), C + r * Math.sin(a)];
};

function sector(a0, a1) {
  const [x0, y0] = polar(a0, R_OUT);
  const [x1, y1] = polar(a1, R_OUT);
  const [x2, y2] = polar(a1, R_IN);
  const [x3, y3] = polar(a0, R_IN);
  const large = a1 - a0 > 180 ? 1 : 0;
  return `M${x0} ${y0}A${R_OUT} ${R_OUT} 0 ${large} 1 ${x1} ${y1}L${x2} ${y2}A${R_IN} ${R_IN} 0 ${large} 0 ${x3} ${y3}Z`;
}

function icon(kind, x, y) {
  const g = document.createElementNS(SVG, "g");
  g.setAttribute("transform", `translate(${x} ${y})`);
  g.setAttribute("class", "wheel-icon");
  const paths = {
    start: "M-9 -8h3.5v16h-3.5z M9 -8v16l-12 -8z",
    stop: "M-7 -7h14v14h-14z",
    plus: "M-2.2 -9h4.4v6.8h6.8v4.4h-6.8v6.8h-4.4v-6.8h-6.8v-4.4h6.8z",
    minus: "M-9 -2.2h18v4.4h-18z",
    loop: "M-8 1a8 8 0 1 0 2.6 -6.4l-2.6 -2.6v8.6h8.6l-2.9 -2.9a4.6 4.6 0 1 1 -1.6 3.3z",
  };
  if (kind === "mode") {
    const t = document.createElementNS(SVG, "text");
    t.setAttribute("text-anchor", "middle");
    t.setAttribute("dominant-baseline", "central");
    t.setAttribute("class", "wheel-text");
    t.textContent = "LIVE";
    g.append(t);
    return g;
  }
  const p = document.createElementNS(SVG, "path");
  p.setAttribute("d", paths[kind]);
  g.append(p);
  return g;
}

export function initTransport() {
  const host = $("#wheel");
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 200 200");
  svg.setAttribute("role", "group");
  svg.setAttribute("aria-label", "Abspielen");
  const span = 360 / SEGMENTS.length;
  const nodes = {};
  SEGMENTS.forEach((s, i) => {
    const mid = i * span;
    const g = document.createElementNS(SVG, "g");
    g.setAttribute("class", `wheel-seg seg-${s.id}`);
    g.setAttribute("tabindex", "0");
    g.setAttribute("role", "button");
    g.setAttribute("aria-label", s.tip);
    g.dataset.tip = s.tip;
    g.style.setProperty("--seg", `var(${s.color})`);
    const path = document.createElementNS(SVG, "path");
    path.setAttribute("d", sector(mid - span / 2 + GAP / 2, mid + span / 2 - GAP / 2));
    const [ix, iy] = polar(mid, (R_OUT + R_IN) / 2);
    g.append(path, icon(s.icon, ix, iy));
    g.addEventListener("click", () => press(s.id));
    g.addEventListener("keydown", (e) => activate(e, s.id));
    svg.append(g);
    nodes[s.id] = g;
  });
  // centre: play / pause
  const core = document.createElementNS(SVG, "g");
  core.setAttribute("class", "wheel-core");
  core.setAttribute("tabindex", "0");
  core.setAttribute("role", "button");
  core.setAttribute("aria-label", "Abspielen");
  core.dataset.tip = "Abspielen / Pause (Leertaste)";
  const circle = document.createElementNS(SVG, "circle");
  circle.setAttribute("cx", C);
  circle.setAttribute("cy", C);
  circle.setAttribute("r", R_CORE);
  const glyph = document.createElementNS(SVG, "path");
  glyph.setAttribute("class", "wheel-glyph");
  core.append(circle, glyph);
  core.addEventListener("click", () => press("play"));
  core.addEventListener("keydown", (e) => activate(e, "play"));
  svg.append(core);
  host.replaceChildren(svg);

  // Enter/Space on a focused wheel button; stopPropagation keeps the page-wide
  // Space shortcut from pressing play a second time
  function activate(e, id) {
    if (e.key !== "Enter" && e.key !== " ") return;
    e.preventDefault();
    e.stopPropagation();
    press(id);
  }

  function press(id) {
    if (!currentSong()) return;
    blip(id === "play" ? "select" : "tap");
    if (id === "play") toggle();
    else if (id === "start") seek(0);
    else if (id === "stop") stop();
    else if (id === "loop") setLoop(!player.loop);
    else if (id === "faster") setRate(player.rate + 0.1);
    else if (id === "slower") setRate(player.rate - 0.1);
    else if (id === "mode") setMode(player.mode === "live" ? "master" : "live");
  }

  function render() {
    glyph.setAttribute("d", player.playing ? "M86 80h10v40h-10z M104 80h10v40h-10z" : "M88 78v44l36 -22z");
    core.classList.toggle("playing", player.playing);
    core.setAttribute("aria-label", player.playing ? "Pause" : "Abspielen");
    nodes.loop.classList.toggle("on", player.loop);
    nodes.faster.classList.toggle("on", player.rate > 1);
    nodes.slower.classList.toggle("on", player.rate < 1);
    nodes.mode.classList.toggle("on", player.mode === "master");
    nodes.mode.querySelector("text").textContent = player.mode === "live" ? "LIVE" : "MP3";
    const s = currentSong();
    nodes.mode.classList.toggle("muted", !s?.master?.exists);
    renderLcd(player.time);
  }

  // --- LCD -------------------------------------------------------------------
  const timeEl = $("#lcd-time");
  const posEl = $("#lcd-pos");
  const labelEl = $("#lcd .framebox-label");
  function renderLcd(t) {
    const { main, tenth } = fmtTime(t);
    timeEl.replaceChildren(main, Object.assign(document.createElement("small"), { textContent: tenth }));
    if (player.busy) {
      posEl.textContent = upper(player.busy) + " …";
      posEl.classList.add("blink");
    } else {
      const p = position(notes.data, t);
      const parts = [`Takt ${p.bar}`, `Schlag ${p.beat}`];
      if (player.rate !== 1) parts.push(`${Math.round(player.rate * 100)} %`);
      posEl.textContent = upper(parts.join(" · "));
      posEl.classList.remove("blink");
    }
    labelEl.textContent = player.mode === "live" ? "Zeit · Live" : "Zeit · MP3";
  }

  on("transport", render);
  on("tick", renderLcd);
  on("notes", () => renderLcd(player.time));
  on("song:select", render);
  on("song:update", render);

  // --- keyboard: space = play/pause, Home = start -----------------------------
  document.addEventListener("keydown", (e) => {
    const typing = e.target.closest?.("textarea, input, select, .cm-editor, [contenteditable]");
    if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.code === "Space") {
      e.preventDefault();
      press("play");
    } else if (e.key === "Home") {
      e.preventDefault();
      press("start");
    }
  });
  // leaving the page: stop the sound
  addEventListener("pagehide", () => pause());
  render();
}
