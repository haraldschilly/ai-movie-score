// Own short UI blips made with an oscillator (no samples from anywhere).

import { audioCtx } from "./audio.js";
import { state } from "./core.js";

const SOUNDS = {
  tap: [[1320, 0.035]],
  toggle: [[880, 0.04], [1320, 0.05]],
  select: [[990, 0.03], [1480, 0.04]],
  send: [[660, 0.04], [990, 0.04], [1320, 0.06]],
  done: [[1320, 0.05], [1760, 0.08]],
  alert: [[330, 0.09], [262, 0.12]],
};

export function blip(kind = "tap") {
  if (!state.prefs.sounds) return;
  const seq = SOUNDS[kind] || SOUNDS.tap;
  const ctx = audioCtx();
  let t = ctx.currentTime + 0.005;
  for (const [freq, dur] of seq) {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "triangle";
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(0.0001, t);
    gain.gain.exponentialRampToValueAtTime(0.05, t + 0.006);
    gain.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    osc.connect(gain).connect(ctx.destination); // UI sounds bypass the analysis
    osc.start(t);
    osc.stop(t + dur + 0.02);
    t += dur * 0.9;
  }
}
