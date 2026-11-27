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
