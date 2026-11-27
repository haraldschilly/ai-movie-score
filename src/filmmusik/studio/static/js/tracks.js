// Tracks view: one lane per instrument (piano roll from notes.json) and a lane
// with the waveform of the finished MP3. Playhead, click to jump.

import { currentSong, notes, on, songUrl, state } from "./core.js";
import { currentMix } from "./mixer.js";
import { duration, player, seek } from "./player.js";
import { $, cssColor, el, GROUP_COLOR, upper } from "./ui.js";

let canvas = null;
let labels = null;
let wave = null;       // {key, peaks: Float32Array(min,max …), duration}
let waveLoading = null;

const visible = () => state.view === "tracks";

function axisLength() {
  const s = currentSong();
  return Math.max(s?.duration || 0, wave?.duration || 0, duration() || 0, 1);
}

async function loadWave(song) {
  if (!song?.master?.exists) {
    wave = null;
    return draw();
  }
  const key = `${song.name}@${song.master.mtime}`;
  if (wave?.key === key || waveLoading === key) return;
  waveLoading = key;
  try {
    const bytes = await fetch(`${songUrl(song.name, "master.mp3")}?v=${song.master.mtime}`).then((r) => r.arrayBuffer());
    // OfflineAudioContext decodes without needing a click first
    const buf = await new OfflineAudioContext(1, 1, 48000).decodeAudioData(bytes);
    const N = 1600;
    const peaks = new Float32Array(N * 2);
    const step = Math.max(1, Math.floor(buf.length / N));
    const chans = [...Array(buf.numberOfChannels).keys()].map((c) => buf.getChannelData(c));
    for (let i = 0; i < N; i++) {
      let lo = 0;
      let hi = 0;
      for (let j = i * step; j < Math.min((i + 1) * step, buf.length); j++) {
        for (const d of chans) {
          if (d[j] < lo) lo = d[j];
          if (d[j] > hi) hi = d[j];
        }
      }
      peaks[2 * i] = lo;
      peaks[2 * i + 1] = hi;
    }
    if (state.current === song.name) wave = { key, peaks, duration: buf.duration };
  } catch {
    wave = null;
  } finally {
    waveLoading = null;
  }
  renderLabels();
  draw();
}

function renderLabels() {
  const tracks = notes.data?.tracks || [];
  const s = currentSong();
  const rows = tracks.map((t) =>
    el(
      "div.lane-label",
      { style: { "--grp": `var(${GROUP_COLOR[t.group] || "--c7"})` }, "data-tip": `${t.name} · ${t.instrument || ""} · ${t.notes.length} Noten` },
      el("span.lane-name", {}, upper(t.name)),
      el("span.lane-sub", {}, upper(t.drums ? "Schlagzeug" : t.instrument || "")),
    ),
  );
  const masterTip = s?.master?.exists
    ? s.master.stale
      ? "Die MP3 ist älter als die Noten. Klick oben auf „Master erstellen“."
      : "Die fertige MP3 für deinen Film."
    : "Noch keine MP3. Klick oben auf „Master erstellen“.";
  rows.push(
    el(
      "div.lane-label.master",
      { "data-tip": masterTip },
      el("span.lane-name", {}, "Master · MP3"),
      el("span.lane-sub", {}, s?.master?.exists ? (s.master.stale ? "Veraltet" : "Aktuell") : "Fehlt"),
    ),
  );
  labels.replaceChildren(el("div.lane-ruler-label", {}, "Takt"), ...rows);
}

function draw() {
  if (!canvas || !visible()) return;
  const dpr = devicePixelRatio || 1;
  const W = canvas.clientWidth;
  const H = canvas.clientHeight;
  if (!W || !H) return;
  if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) {
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
  }
  const g = canvas.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, W, H);

  const data = notes.data;
  const tracks = data?.tracks || [];
  const len = axisLength();
  const x = (t) => (t / len) * W;
  const RULER = 22;
  const lanes = tracks.length + 1;
  const laneH = (H - RULER) / lanes;
  const t = player.time;
  const mix = currentMix();
  const anySolo = [...mix.values()].some((c) => c.solo);

  // bar lines and numbers
  g.font = `13px ${getComputedStyle(document.body).fontFamily}`;
  g.textBaseline = "middle";
  const bars = data?.bars || [];
  bars.forEach((b, i) => {
    const bx = Math.round(x(b.sec)) + 0.5;
    g.fillStyle = cssColor("--c4");
    g.fillRect(bx, RULER, 1, H - RULER);
    g.fillStyle = cssColor("--c3");
    g.fillText(String(i + 1), bx + 4, RULER / 2);
  });

  // lanes
  tracks.forEach((tr, li) => {
    const y0 = RULER + li * laneH;
    const color = cssColor(GROUP_COLOR[tr.group] || "--c7");
    const c = mix.get(tr.channel);
    const off = c && (c.mute || (anySolo && !c.solo));
    g.globalAlpha = 1;
    g.fillStyle = li % 2 ? "rgba(255,255,255,0.035)" : "rgba(255,255,255,0.015)";
    g.fillRect(0, y0, W, laneH);
    if (!tr.notes.length) return;
    let lo = 127;
    let hi = 0;
    for (const n of tr.notes) {
      lo = Math.min(lo, n[2]);
      hi = Math.max(hi, n[2]);
    }
    lo -= 1;
    hi += 1;
    const span = Math.max(hi - lo, 6);
    const pad = 4;
    const noteH = Math.max(2, Math.min(8, (laneH - 2 * pad) / span));
    for (const [start, dur, pitch, vel] of tr.notes) {
      const nx = x(start);
      const nw = Math.max(2, x(start + dur) - nx - 1);
      const ny = y0 + pad + (1 - (pitch - lo) / span) * (laneH - 2 * pad - noteH);
      const sounding = player.playing && t >= start && t < start + dur;
      g.globalAlpha = off ? 0.18 : sounding ? 1 : 0.45 + (vel / 127) * 0.4;
      g.fillStyle = sounding ? cssColor("--c7") : color;
      g.beginPath();
      g.roundRect(nx, ny, nw, noteH, noteH / 2);
      g.fill();
    }
  });
  g.globalAlpha = 1;

  // master waveform
  const wy = RULER + tracks.length * laneH;
  const mid = wy + laneH / 2;
  const s = currentSong();
  if (wave) {
    g.fillStyle = s?.master?.stale ? cssColor("--alert") : cssColor("--c2");
    g.globalAlpha = s?.master?.stale ? 0.55 : 0.9;
    const N = wave.peaks.length / 2;
    const wx = (wave.duration / len) * W;
    for (let i = 0; i < N; i++) {
      const px = (i / N) * wx;
      const lo = wave.peaks[2 * i];
      const hi = wave.peaks[2 * i + 1];
      g.fillRect(px, mid - hi * (laneH / 2 - 3), Math.max(1, wx / N), Math.max(1, (hi - lo) * (laneH / 2 - 3)));
    }
    g.globalAlpha = 1;
  } else {
    g.fillStyle = cssColor("--dim");
    g.fillRect(0, mid, W, 1);
  }

  // playhead
  const px = Math.round(x(t)) + 0.5;
  g.fillStyle = cssColor("--c5");
  g.fillRect(px - 1, 0, 2, H);
  g.beginPath();
  g.moveTo(px - 7, 0);
  g.lineTo(px + 7, 0);
  g.lineTo(px, 10);
  g.fill();
}

export function initTracks() {
  const view = $("#view-tracks");
  labels = el("div.lane-labels");
  canvas = el("canvas.lanes", { "data-tip": "Klick: an diese Stelle springen" });
  view.replaceChildren(el("div.tracks", {}, labels, el("div.lanes-box", {}, canvas)));

  let dragging = false;
  const jump = (e) => {
    const r = canvas.getBoundingClientRect();
    seek(((e.clientX - r.left) / r.width) * axisLength());
  };
  canvas.addEventListener("pointerdown", (e) => {
    dragging = true;
    canvas.setPointerCapture(e.pointerId);
    jump(e);
  });
  canvas.addEventListener("pointermove", (e) => dragging && jump(e));
  canvas.addEventListener("pointerup", () => (dragging = false));

  new ResizeObserver(() => draw()).observe(canvas);
  on("notes", () => {
    renderLabels();
    draw();
  });
  on("song:select", (s) => {
    wave = null;
    loadWave(s);
  });
  on("song:update", (s) => {
    renderLabels();
    loadWave(s);
  });
  on("tick", draw);
  on("mix", draw);
  on("palette", draw);
  on("view", (v) => v === "tracks" && requestAnimationFrame(draw));
}
