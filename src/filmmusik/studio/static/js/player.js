// Playback engine with two sources:
//   LIVE   – the preview MIDI, played in the browser by SpessaSynth with the
//            same GeneralUser-GS SoundFont as the real render; the mixer works here.
//   MASTER – the finished MP3 from output/, exactly what goes into the film.
// Both share one clock (time, rate, loop) for the transport, LCD and tracks.

import { Sequencer, WorkletSynthesizer } from "../vendor/spessasynth.js";
import { audioCtx, masterBus } from "./audio.js";
import { currentSong, emit, on, songUrl, state } from "./core.js";

export const player = {
  mode: "live",   // "live" | "master"
  playing: false,
  loop: false,
  rate: 1,        // tempo preview, 0.5 … 2
  time: 0,
  busy: "",       // short status for the LCD while loading
  synth: null,    // SpessaSynth instance once loaded (mixer uses it)
};

let seq = null;
let synthReady = null;
let midiKey = null;     // "name@score_version" loaded into the sequencer
let audio = null;       // <audio> for MASTER
let masterKey = null;   // "name@mtime" loaded into <audio>
let frame = 0;

const live = () => player.mode === "live";

function busy(text) {
  player.busy = text;
  emit("transport", player);
}

// --- LIVE ------------------------------------------------------------------
function ensureSynth() {
  if (synthReady) return synthReady;
  synthReady = (async () => {
    const ctx = audioCtx();
    busy("Instrumente laden");
    await ctx.audioWorklet.addModule("vendor/spessasynth_processor.min.js");
    const synth = new WorkletSynthesizer(ctx);
    synth.connect(masterBus());
    const res = await fetch("/soundfont.sf2");
    if (!res.ok) throw new Error("SoundFont fehlt");
    await synth.soundBankManager.addSoundBank(await res.arrayBuffer(), "main");
    await synth.isReady;
    seq = new Sequencer(synth, { skipToFirstNoteOn: false });
    seq.eventHandler.addEvent("songEnded", "klangbruecke", () => ended());
    synth.eventHandler.addEvent("noteOn", "klangbruecke", (e) => emit("note", e));
    player.synth = synth;
    emit("synth", synth);
    busy("");
  })().catch((err) => {
    synthReady = null;
    busy("Klang nicht verfügbar");
    throw err;
  });
  return synthReady;
}

async function ensureMidi(song) {
  const key = `${song.name}@${song.engrave?.score_version}`;
  if (key === midiKey) return;
  const res = await fetch(`${songUrl(song.name, "score.midi")}?v=${song.engrave?.score_version}`);
  if (!res.ok) throw new Error("Keine Vorschau");
  seq.loadNewSongList([{ binary: await res.arrayBuffer(), fileName: `${song.name}.mid` }]);
  seq.pause();
  midiKey = key;
  emit("midi", song.name);
}

// --- MASTER ----------------------------------------------------------------
function ensureAudio() {
  if (audio) return audio;
  audio = new Audio();
  audio.preservesPitch = true;
  audio.addEventListener("ended", () => ended());
  audioCtx().createMediaElementSource(audio).connect(masterBus());
  return audio;
}

async function ensureMaster(song) {
  if (!song.master?.exists) throw new Error("Noch kein Master");
  const key = `${song.name}@${song.master.mtime}`;
  if (key === masterKey) return;
  const a = ensureAudio();
  a.src = `${songUrl(song.name, "master.mp3")}?v=${song.master.mtime}`;
  await new Promise((resolve, reject) => {
    a.addEventListener("loadedmetadata", resolve, { once: true });
    a.addEventListener("error", () => reject(new Error("MP3 nicht lesbar")), { once: true });
  });
  masterKey = key;
}

// --- clock -------------------------------------------------------------------
function now() {
  if (live()) return seq ? seq.currentHighResolutionTime ?? seq.currentTime : player.time;
  return audio ? audio.currentTime : player.time;
}

export function duration() {
  const s = currentSong();
  if (!s) return 0;
  if (!live() && audio && masterKey?.startsWith(`${s.name}@`) && Number.isFinite(audio.duration)) return audio.duration;
  return s.duration || 0;
}

function tick() {
  player.time = Math.min(now(), duration() || Infinity);
  emit("tick", player.time);
  if (player.playing) frame = requestAnimationFrame(tick);
}

function ended() {
  if (!player.playing) return;
  if (player.loop) {
    seek(0);
    resume();
    return;
  }
  player.playing = false;
  cancelAnimationFrame(frame);
  player.time = 0;
  if (live()) seq && (seq.currentTime = 0);
  else if (audio) audio.currentTime = 0;
  emit("tick", 0);
  emit("transport", player);
}

function resume() {
  if (live()) {
    seq.playbackRate = player.rate;
    seq.play();
  } else {
    audio.playbackRate = player.rate;
    audio.play();
  }
}

// --- public API ----------------------------------------------------------------
export async function play() {
  const s = currentSong();
  if (!s || player.playing) return;
  audioCtx(); // must happen inside the click
  try {
    if (live()) {
      await ensureSynth();
      await ensureMidi(s);
    } else {
      await ensureMaster(s);
    }
  } catch (err) {
    busy(err.message);
    setTimeout(() => player.busy === err.message && busy(""), 2500);
    return;
  }
  if (player.time >= duration() - 0.05) player.time = 0;
  setPosition(player.time);
  resume();
  player.playing = true;
  state.playing = true;
  emit("transport", player);
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(tick);
}

export function pause() {
  if (!player.playing) return;
  player.time = now();
  if (live()) seq?.pause();
  else audio?.pause();
  player.playing = false;
  state.playing = false;
  cancelAnimationFrame(frame);
  emit("transport", player);
  emit("tick", player.time);
}

export const toggle = () => (player.playing ? pause() : play());

export function stop() {
  pause();
  seek(0);
}

function setPosition(t) {
  if (live()) {
    if (seq && midiKey) seq.currentTime = t;
  } else if (audio && masterKey) {
    audio.currentTime = t;
  }
}

export function seek(t) {
  player.time = Math.max(0, Math.min(t, duration()));
  setPosition(player.time);
  emit("tick", player.time);
}

export async function setMode(mode) {
  if (mode === player.mode) return;
  const was = player.playing;
  pause();
  player.mode = mode;
  player.time = Math.min(player.time, duration());
  emit("transport", player);
  if (was) await play();
}

export function setRate(rate) {
  player.rate = Math.round(Math.max(0.5, Math.min(2, rate)) * 100) / 100;
  if (player.playing) {
    if (live()) seq.playbackRate = player.rate;
    else audio.playbackRate = player.rate;
  }
  emit("transport", player);
}

export function setLoop(onOff) {
  player.loop = onOff;
  emit("transport", player);
}

/** Bar and beat at a time, from the tempo and bar map in notes.json. */
export function position(notes, t) {
  const bars = notes?.bars || [];
  if (!bars.length) return { bar: 1, beat: 1 };
  let i = 0;
  while (i + 1 < bars.length && bars[i + 1].sec <= t + 1e-6) i++;
  const bar = bars[i];
  const tempos = notes.tempos || [];
  let bpm = 120;
  for (const tp of tempos) if (tp.sec <= t + 1e-6) bpm = tp.bpm;
  const beatSec = (60 / bpm) * (4 / bar.den);
  const beat = Math.min(bar.num, Math.floor((t - bar.sec) / beatSec + 1e-6) + 1);
  return { bar: i + 1, beat: Math.max(1, beat), of: bar.num };
}

export function initPlayer() {
  // a new song: stop, back to the start
  on("song:select", (s) => {
    pause();
    player.time = 0;
    if (player.mode === "master" && !s?.master?.exists) player.mode = "live"; // no MP3 yet
    emit("transport", player);
    emit("tick", 0);
  });
  // the same song changed (Claude, editor): keep playing from the same spot
  on("song:update", async (s) => {
    if (!live() || !seq || !s.engrave?.score_version) return;
    const key = `${s.name}@${s.engrave.score_version}`;
    if (key === midiKey) return;
    const was = player.playing;
    const t = was ? now() : player.time;
    if (was) seq.pause();
    try {
      await ensureMidi(s);
    } catch (err) {
      // no new preview MIDI (e.g. \midi removed): stop properly instead of a silent
      // sequencer behind a running clock
      if (was && player.playing) {
        player.time = t;
        player.playing = false;
        state.playing = false;
        cancelAnimationFrame(frame);
        emit("tick", player.time);
      }
      busy(err.message);
      setTimeout(() => player.busy === err.message && busy(""), 2500);
      return;
    }
    player.time = Math.min(t, s.duration || t);
    setPosition(player.time);
    if (was && player.playing) resume(); // not if someone pressed pause meanwhile
  });
  // a new MP3 while listening to the master: load it next time
  on("ws:master_updated", (m) => {
    if (m.name === state.current && !live()) {
      const was = player.playing;
      pause();
      masterKey = null;
      if (was) play();
    }
  });
}
