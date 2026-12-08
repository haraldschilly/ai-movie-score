// Live mixer (reference image 1: vertical 1–6 scales with a colour ramp, rings).
// One strip per instrument: level meter, fader, pan ring, mute and solo.
// Works on the LIVE preview only; the MP3 is only changed via the notes.

import { audioCtx, level, masterAnalyser } from "./audio.js";
import { emit, notes, on, state } from "./core.js";
import { player } from "./player.js";
import { blip } from "./sfx.js";
import { $, clamp, el, groupVar, pad, upper } from "./ui.js";

const MAX_GAIN = 1.5;
const SEGS = 6;
const mixes = new Map(); // song name -> Map(channel -> {gain, pan, mute, solo})
let strips = [];         // [{channel, track, root, meter, handle, ring, …}]
let analysers = new Map(); // channel -> AnalyserNode (needs the synth)
let masterMeter = null;
let frame = 0;
const buf = new Float32Array(1024);

const mixFor = (name) => {
  if (!mixes.has(name)) mixes.set(name, new Map());
  return mixes.get(name);
};
const chan = (mix, ch) => {
  if (!mix.has(ch)) mix.set(ch, { gain: 1, pan: 0, mute: false, solo: false });
  return mix.get(ch);
};

export function currentMix() {
  return state.current ? mixFor(state.current) : new Map();
}

/** Human-readable description of the mix (for the chat, later). */
export function describeMix() {
  const mix = currentMix();
  const tracks = notes.data?.tracks || [];
  const parts = [];
  const anySolo = [...mix.values()].some((c) => c.solo);
  for (const t of tracks) {
    const c = mix.get(t.channel);
    if (!c) continue;
    if (c.mute || (anySolo && !c.solo)) {
      parts.push(`${t.name} stumm`);
      continue;
    }
    if (Math.abs(c.gain - 1) > 0.04) parts.push(`${t.name} ${c.gain < 1 ? "leiser" : "lauter"} (${Math.round(c.gain * 100)} %)`);
    if (Math.abs(c.pan) > 0.1) parts.push(`${t.name} ${c.pan < 0 ? "links" : "rechts"} (${Math.round(Math.abs(c.pan) * 100)} %)`);
  }
  if (player.rate !== 1) parts.push(`Tempo ${Math.round(player.rate * 100)} % vom jetzigen`);
  return parts;
}

function apply() {
  const synth = player.synth;
  if (!synth) return;
  const mix = currentMix();
  const anySolo = [...mix.values()].some((c) => c.solo);
  for (let ch = 0; ch < 16; ch++) {
    const c = mix.get(ch) || { gain: 1, pan: 0, mute: false, solo: false };
    const channel = synth.midiChannels[ch];
    if (!channel) continue;
    channel.setSystemParameter("isMuted", c.mute || (anySolo && !c.solo));
    channel.setSystemParameter("gain", c.gain);
    channel.setSystemParameter("pan", c.pan);
  }
}

function connectMeters(synth) {
  const ctx = audioCtx();
  analysers = new Map();
  for (let ch = 0; ch < 16; ch++) {
    const an = ctx.createAnalyser();
    an.fftSize = 1024;
    synth.connectChannel(an, ch);
    analysers.set(ch, an);
  }
}

// --- strip widgets ---------------------------------------------------------------
function scale() {
  const segs = [];
  for (let i = SEGS; i >= 1; i--) segs.push(el("i.seg", { "data-n": i }, String(i)));
  return el("div.scale", {}, ...segs);
}

function ring() {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 40 40");
  svg.setAttribute("class", "ring");
  const track = document.createElementNS(NS, "circle");
  Object.entries({ cx: 20, cy: 20, r: 15, class: "ring-track" }).forEach(([k, v]) => track.setAttribute(k, v));
  const arc = document.createElementNS(NS, "path");
  arc.setAttribute("class", "ring-arc");
  const dot = document.createElementNS(NS, "circle");
  Object.entries({ r: 4, class: "ring-dot" }).forEach(([k, v]) => dot.setAttribute(k, v));
  svg.append(track, arc, dot);
  svg.update = (pan) => {
    // pan -1 … 1 maps to -135° … 135°, 0 = top
    const a = (pan * 135 - 90) * (Math.PI / 180);
    dot.setAttribute("cx", 20 + 15 * Math.cos(a));
    dot.setAttribute("cy", 20 + 15 * Math.sin(a));
    const a0 = -Math.PI / 2;
    const sweep = pan >= 0 ? 1 : 0;
    const x0 = 20 + 15 * Math.cos(a0);
    const y0 = 20 + 15 * Math.sin(a0);
    const x1 = 20 + 15 * Math.cos(a);
    const y1 = 20 + 15 * Math.sin(a);
    // the arc spans at most 135°, so always the small one: with large-arc = 1 SVG would draw
    // the same end points on a circle with a different centre (the shifted arc at full left/right)
    arc.setAttribute("d", Math.abs(pan) < 0.01 ? "" : `M${x0} ${y0}A15 15 0 0 ${sweep} ${x1} ${y1}`);
  };
  return svg;
}

function drag(target, onMove, onEnd) {
  target.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    target.setPointerCapture(e.pointerId);
    onMove(e, true);
    const move = (ev) => onMove(ev, false);
    const up = () => {
      target.removeEventListener("pointermove", move);
      target.removeEventListener("pointerup", up);
      target.removeEventListener("pointercancel", up);
      onEnd?.();
    };
    target.addEventListener("pointermove", move);
    target.addEventListener("pointerup", up);
    target.addEventListener("pointercancel", up);
  });
}

function buildStrip(track) {
  const mix = currentMix();
  const c = chan(mix, track.channel);
  const meter = scale();
  const handle = el("div.fader-handle");
  const value = el("span.fader-value.num", {}, "100");
  const faderBox = el(
    "div.fader",
    {
      "data-tip": `${track.name}: Lautstärke. Ziehen nach oben = lauter. Doppelklick = zurück auf 100.`,
      role: "slider",
      tabindex: "0",
      "aria-label": `Lautstärke ${track.name}`,
      "aria-valuemin": "0",
      "aria-valuemax": String(MAX_GAIN * 100),
    },
    meter,
    handle,
  );
  const pan = ring();
  const panBox = el("div.pan", { "data-tip": "Panorama: nach links oder rechts ziehen. Doppelklick = Mitte." }, pan);
  const mute = el("button.pill.small.left.mute", { "data-tip": "Stumm: dieses Instrument ausschalten" }, "Stumm");
  const solo = el("button.pill.small.right.solo", { "data-tip": "Solo: nur dieses Instrument hören" }, "Solo");
  const root = el(
    "div.strip",
    { style: { "--grp": groupVar(track.group) } },
    el("div.strip-head", { "data-tip": `${track.name} · ${track.instrument || ""}` },
      el("span.strip-nr", {}, pad(track.channel + 1)),
      el("span.strip-name", {}, upper(track.name))),
    faderBox,
    value,
    panBox,
    el("div.strip-btns", {}, mute, solo),
  );

  const strip = { channel: track.channel, track, root, meter, handle, value, pan, mute, solo, level: 0 };

  drag(faderBox, (e) => {
    const r = faderBox.getBoundingClientRect();
    c.gain = clamp(((r.bottom - e.clientY) / r.height) * MAX_GAIN, 0, MAX_GAIN);
    if (Math.abs(c.gain - 1) < 0.04) c.gain = 1; // snap to 100
    changed();
  });
  faderBox.addEventListener("dblclick", () => ((c.gain = 1), changed()));
  faderBox.addEventListener("keydown", (e) => {
    const step = { ArrowUp: 0.05, ArrowRight: 0.05, ArrowDown: -0.05, ArrowLeft: -0.05 }[e.key];
    if (step) {
      e.preventDefault();
      c.gain = clamp(c.gain + step, 0, MAX_GAIN);
      changed();
    }
  });
  let startX = 0;
  let startPan = 0;
  drag(panBox, (e, first) => {
    if (first) {
      startX = e.clientX;
      startPan = c.pan;
    }
    c.pan = clamp(startPan + (e.clientX - startX) / 60, -1, 1);
    if (Math.abs(c.pan) < 0.05) c.pan = 0;
    changed(false);
  });
  panBox.addEventListener("dblclick", () => ((c.pan = 0), changed()));
  mute.addEventListener("click", () => ((c.mute = !c.mute), blip("toggle"), changed()));
  solo.addEventListener("click", () => ((c.solo = !c.solo), blip("toggle"), changed()));

  function changed() {
    apply();
    renderStrips();
    emit("mix", currentMix());
  }
  return strip;
}

function renderStrips() {
  const mix = currentMix();
  const anySolo = [...mix.values()].some((c) => c.solo);
  for (const s of strips) {
    const c = chan(mix, s.channel);
    const off = c.mute || (anySolo && !c.solo);
    s.root.classList.toggle("off", off);
    s.mute.classList.toggle("is-on", c.mute);
    s.solo.classList.toggle("is-on", c.solo);
    s.handle.style.bottom = `calc(${(c.gain / MAX_GAIN) * 100}% - 3px)`;
    s.value.textContent = Math.round(c.gain * 100);
    s.root.querySelector(".fader").setAttribute("aria-valuenow", String(Math.round(c.gain * 100)));
    s.pan.update(c.pan);
  }
  $("#mixer-strips").classList.toggle("master-mode", player.mode === "master");
}

function build() {
  const box = $("#mixer-strips");
  const tracks = notes.data?.tracks || [];
  strips = tracks.map(buildStrip);
  const mm = scale();
  masterMeter = mm;
  const reset = el("button.pill.small", {
    "data-tip": "Alle Regler zurück auf Anfang",
    onclick: () => {
      currentMix().clear();
      blip("tap");
      apply();
      renderStrips();
      emit("mix", currentMix());
    },
  }, "Zurücksetzen");
  const toClaude = el("button.pill.small.to-claude", {
    "data-tip": "An Claude senden: Claude schreibt deine Mischung in die Noten, damit sie auch in der MP3 ist.",
    onclick: () => {
      blip("tap");
      emit("chat:mix");
    },
  }, "An Claude");
  const master = el(
    "div.strip.master",
    {},
    el("div.strip-head", {}, el("span.strip-nr", {}, "M"), el("span.strip-name", {}, "Summe")),
    el("div.fader.readonly", { "data-tip": "Summe: so laut ist alles zusammen." }, mm),
    el("div.master-actions", {}, toClaude, reset),
  );
  const hint = el("div.mixer-hint", {}, "Das Mischpult wirkt in LIVE. Umschalten am Rad: LIVE / MP3.");
  box.replaceChildren(...strips.map((s) => s.root), master, hint);
  if (!tracks.length) box.prepend(el("div.standby", {}, el("span.num", {}, "16"), "Keine Spuren"));
  renderStrips();
}

function setLevel(scaleEl, v) {
  const lit = Math.round(v * SEGS);
  const segs = scaleEl.children;
  for (let i = 0; i < segs.length; i++) {
    const n = SEGS - i; // first child is 6
    segs[i].classList.toggle("lit", n <= lit);
  }
}

function meterLoop() {
  const live = player.mode === "live" && player.playing;
  for (const s of strips) {
    const an = analysers.get(s.channel);
    const target = live && an ? level(an, buf) : 0;
    s.level = target > s.level ? target : s.level * 0.86;
    setLevel(s.meter, s.level);
  }
  if (masterMeter) {
    const target = player.playing ? level(masterAnalyser(), buf) : 0;
    masterMeter.level = target > (masterMeter.level || 0) ? target : (masterMeter.level || 0) * 0.86;
    setLevel(masterMeter, masterMeter.level);
  }
  const quiet = !player.playing && strips.every((s) => s.level < 0.01);
  frame = quiet ? 0 : requestAnimationFrame(meterLoop);
}

export function initMixer() {
  on("notes", build);
  on("song:select", (s) => {
    strips = [];
    apply();
    if (s) return; // the new song's strips come with its notes
    masterMeter = null; // an empty film: nothing to mix
    $("#mixer-strips").replaceChildren(el("div.standby", {}, el("span.num", {}, "16"), "Mischpult bereit"));
  });
  on("synth", (synth) => {
    connectMeters(synth);
    apply();
  });
  on("midi", () => apply());
  on("transport", () => {
    renderStrips();
    if (!frame) frame = requestAnimationFrame(meterLoop);
  });
}
