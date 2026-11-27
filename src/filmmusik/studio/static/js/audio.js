// One shared AudioContext for the whole studio (synth, master player, UI sounds).
// Browsers only allow sound after a click, so it is created lazily.

let ctx = null;
let master = null;

export function audioCtx() {
  if (!ctx) {
    ctx = new AudioContext({ latencyHint: "interactive" });
    master = ctx.createGain();
    master.connect(ctx.destination);
  }
  if (ctx.state === "suspended") ctx.resume();
  return ctx;
}

/** Everything audible goes through this node (analysis taps it too). */
export function masterBus() {
  audioCtx();
  return master;
}

let analyser = null;

/** One analyser on the master bus, shared by the level meter and the spectrum. */
export function masterAnalyser() {
  if (!analyser) {
    analyser = audioCtx().createAnalyser();
    analyser.fftSize = 2048;
    analyser.smoothingTimeConstant = 0.72;
    masterBus().connect(analyser);
  }
  return analyser;
}

/** Level of an analyser as 0 … 1 (‑48 dB … 0 dB, RMS). */
export function level(an, buf) {
  an.getFloatTimeDomainData(buf);
  let sum = 0;
  for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
  const db = 20 * Math.log10(Math.sqrt(sum / buf.length) + 1e-9);
  return Math.max(0, Math.min(1, (db + 48) / 48));
}
