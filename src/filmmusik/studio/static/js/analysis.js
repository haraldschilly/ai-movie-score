// "Klanganalyse" (reference image 2, top right: violet curves). Real data:
// the spectrum of whatever plays right now, low notes left, high notes right.
// Three curves: now, a slow average and the peak that falls back slowly.

import { masterAnalyser } from "./audio.js";
import { on } from "./core.js";
import { player } from "./player.js";
import { $, cssColor } from "./ui.js";

const BANDS = 64;
let frame = 0;

export function initAnalysis() {
  const canvas = $("#analysis");
  const avg = new Float32Array(BANDS);
  const peak = new Float32Array(BANDS);
  let bins = null;

  function bands() {
    const an = masterAnalyser();
    if (!bins) bins = new Uint8Array(an.frequencyBinCount);
    an.getByteFrequencyData(bins);
    // logarithmic bands from ~40 Hz to ~16 kHz
    const nyq = an.context.sampleRate / 2;
    const out = new Float32Array(BANDS);
    for (let b = 0; b < BANDS; b++) {
      const f0 = 40 * Math.pow(400, b / BANDS);
      const f1 = 40 * Math.pow(400, (b + 1) / BANDS);
      const i0 = Math.floor((f0 / nyq) * bins.length);
      const i1 = Math.max(i0 + 1, Math.floor((f1 / nyq) * bins.length));
      let m = 0;
      for (let i = i0; i < i1 && i < bins.length; i++) m = Math.max(m, bins[i]);
      out[b] = m / 255;
    }
    return out;
  }

  function curve(g, values, W, H, color, width, alpha) {
    g.strokeStyle = color;
    g.lineWidth = width;
    g.globalAlpha = alpha;
    g.beginPath();
    for (let b = 0; b < BANDS; b++) {
      const x = (b / (BANDS - 1)) * W;
      const y = H - 4 - values[b] * (H - 10);
      if (b === 0) g.moveTo(x, y);
      else {
        const px = ((b - 0.5) / (BANDS - 1)) * W;
        const py = H - 4 - ((values[b] + values[b - 1]) / 2) * (H - 10);
        g.quadraticCurveTo(((b - 1) / (BANDS - 1)) * W, H - 4 - values[b - 1] * (H - 10), px, py);
      }
    }
    g.stroke();
    g.globalAlpha = 1;
  }

  function draw() {
    const dpr = devicePixelRatio || 1;
    const W = canvas.clientWidth;
    const H = canvas.clientHeight;
    if (canvas.width !== Math.round(W * dpr)) canvas.width = Math.round(W * dpr);
    if (canvas.height !== Math.round(H * dpr)) canvas.height = Math.round(H * dpr);
    const g = canvas.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, W, H);

    // grid like a data display
    g.fillStyle = cssColor("--c4");
    g.globalAlpha = 0.35;
    for (let i = 1; i < 8; i++) g.fillRect(Math.round((i / 8) * W), 4, 1, H - 8);
    g.fillRect(0, H - 4, W, 1);
    g.globalAlpha = 1;

    const now = player.playing ? bands() : new Float32Array(BANDS);
    let alive = player.playing;
    for (let b = 0; b < BANDS; b++) {
      avg[b] = avg[b] * 0.93 + now[b] * 0.07;
      peak[b] = Math.max(now[b], peak[b] - 0.006);
      if (avg[b] > 0.004 || peak[b] > 0.004) alive = true;
    }
    curve(g, peak, W, H, cssColor("--c3"), 1.2, 0.7);
    curve(g, avg, W, H, cssColor("--c4"), 2.2, 0.9);
    curve(g, now, W, H, cssColor("--curve"), 1.6, 1);
    frame = alive ? requestAnimationFrame(draw) : 0;
  }

  on("transport", () => {
    if (!frame) frame = requestAnimationFrame(draw);
  });
  on("palette", () => !frame && draw());
  new ResizeObserver(() => !frame && draw()).observe(canvas);
}
