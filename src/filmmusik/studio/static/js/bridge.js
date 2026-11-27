// The bridge: top block row, system status LEDs, song title, master button,
// error banner, left-arm toggles (follow, palette, sounds, engineer) and the clock.

import { api, currentSong, emit, on, savePrefs, songUrl, state } from "./core.js";
import { blip } from "./sfx.js";
import { $, $$, el, pad, upper } from "./ui.js";

const LEDS = [
  ["lilypond", "Noten", "LilyPond setzt die Noten."],
  ["fluidsynth", "Klang", "FluidSynth macht aus Noten Klang."],
  ["soundfont", "Instr.", "Der SoundFont enthält die Instrumente."],
  ["ffmpeg", "MP3", "ffmpeg macht die fertige MP3."],
  ["chat", "Claude", "Die Verbindung zu Claude für die Kommunikation."],
  ["link", "Link", "Die Verbindung zwischen dieser Seite und dem Studio."],
];

export function initBridge() {
  // --- tabs ---------------------------------------------------------------
  for (const tab of $$(".topbar .tab")) {
    tab.addEventListener("click", () => {
      blip("tap");
      showView(tab.dataset.view);
    });
  }

  // --- toggles in the left arm -------------------------------------------
  const toggles = {
    "#btn-follow": "follow",
    "#btn-sounds": "sounds",
    "#btn-engineer": "engineer",
  };
  for (const [sel, key] of Object.entries(toggles)) {
    $(sel).addEventListener("click", () => {
      state.prefs[key] = !state.prefs[key];
      savePrefs();
      applyPrefs();
      blip("toggle");
      if (key === "follow" && state.prefs.follow) followLatest();
    });
  }
  $("#btn-palette").addEventListener("click", () => {
    state.prefs.palette = state.prefs.palette === "abendrot" ? "bruecke" : "abendrot";
    savePrefs();
    applyPrefs();
    blip("toggle");
    emit("palette", state.prefs.palette);
  });
  applyPrefs();

  // --- master button + error banner --------------------------------------
  $("#btn-master").addEventListener("click", async () => {
    const song = currentSong();
    if (!song || state.mastering.has(song.name)) return;
    blip("send");
    const r = await api(songUrl(song.name, "master"), { method: "POST" });
    if (!r.ok && r.status !== 409) blip("alert");
  });
  $("#alert-code").addEventListener("click", () => {
    const err = currentSong()?.engrave?.errors?.[0];
    showView("code");
    if (err) emit("code:goto", { line: err.line, col: err.col });
  });
  $("#alert-ask").addEventListener("click", () => {
    const song = currentSong();
    const err = song?.engrave?.errors?.[0];
    if (!err) return;
    emit("chat:draft", {
      text: `In ${song.file} ist ein Fehler in Zeile ${err.line}: „${err.message}“. Kannst du ihn reparieren?`,
    });
  });

  // --- clock (real time, LCARS-style) ------------------------------------
  const tick = () => {
    const d = new Date();
    $("#arm-clock").textContent = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  };
  tick();
  setInterval(tick, 10_000);

  on("song:select", renderSong);
  on("song:update", renderSong);
  on("engraving", () => renderSong(currentSong()));
  on("mastering", () => renderSong(currentSong()));
  on("status", renderLeds);
  on("link", renderLeds);
  on("chat:state", renderLeds);
  on("view", layoutViews);
  on("split", layoutViews);
  layoutViews();
  renderLeds();
}

/** Score and code side by side when the split preference is on. */
function layoutViews() {
  const v = state.view;
  const split = state.prefs.split && v === "score";
  for (const tab of $$(".topbar .tab")) tab.classList.toggle("is-active", tab.dataset.view === v);
  for (const view of $$(".stage .view")) {
    const id = view.id.replace("view-", "");
    view.classList.toggle("show", id === v || (split && id === "code"));
  }
  $(".stage-body").classList.toggle("split", split);
}

export function toggleSplit() {
  state.prefs.split = !state.prefs.split;
  savePrefs();
  emit("split", state.prefs.split);
}

export function showView(view) {
  if (state.view === view) return;
  state.view = view;
  emit("view", view);
}

function applyPrefs() {
  const p = state.prefs;
  document.body.classList.toggle("pal-bruecke", p.palette === "bruecke");
  document.body.classList.toggle("pal-abendrot", p.palette !== "bruecke");
  document.body.classList.toggle("engineer", p.engineer);
  for (const [sel, on_] of [["#btn-follow", p.follow], ["#btn-sounds", p.sounds], ["#btn-engineer", p.engineer]]) {
    $(sel).classList.toggle("is-on", on_);
    $(sel).setAttribute("aria-pressed", String(on_));
  }
  $("#btn-palette .label").textContent = p.palette === "bruecke" ? "Brücke" : "Abendrot";
}

export function followLatest() {
  const latest = [...state.songs.values()].sort((a, b) => b.mtime - a.mtime)[0];
  if (latest) emit("follow", latest.name);
}

function renderLeds() {
  const box = $("#leds");
  const st = state.status || {};
  box.replaceChildren(
    ...LEDS.map(([key, label, tip]) => {
      let cls = "";
      if (key === "link") cls = state.connected ? "ok" : "bad";
      else if (key === "chat") cls = state.chat.available ? (state.chat.busy ? "busy" : "ok") : "";
      else if (st[key]) cls = st[key].ok ? "ok" : "bad";
      const detail = key === "link" || key === "chat" ? "" : st[key]?.detail ? ` (${st[key].detail})` : "";
      return el("span", { "data-tip": tip + (state.prefs.engineer ? detail : "") }, el(`i.led${cls ? "." + cls : ""}`), upper(label));
    }),
  );
  $("#arm-link").textContent = state.connected ? "Link 1" : "Link 0";
}

function renderSong(song) {
  if (!song) return;
  $("#song-title").textContent = upper(song.title);
  const meta = [song.key, song.time, song.tempo_text].filter(Boolean).map(upper).join(" · ");
  $("#song-meta").textContent = meta;
  $("#hd-bpm").textContent = song.bpm ?? "--";
  $("#hd-bars").textContent = song.bars ? pad(song.bars) : "--";
  $("#hd-sec").textContent = song.duration ? Math.round(song.duration) : "--";
  document.title = `${song.title} · Klangbrücke`;

  // engrave state
  const chip = $("#engrave-chip");
  const errors = song.engrave?.errors || [];
  chip.className = "chip";
  if (state.engraving === song.name) {
    chip.classList.add("busy");
    chip.textContent = "Setze Noten …";
  } else if (errors.length) {
    chip.classList.add("alert");
    chip.textContent = `Fehler in Zeile ${errors[0].line}`;
  } else if (song.engrave?.ok) {
    chip.classList.add("ok");
    chip.textContent = "Vorschau aktuell";
  } else {
    chip.textContent = "Vorschau";
  }

  // error banner
  const alert = $("#stage-alert");
  alert.classList.toggle("show", errors.length > 0);
  if (errors.length) {
    const e = errors[0];
    const where = e.line ? `Zeile ${e.line}` : "In den Noten";
    $("#alert-msg").textContent = "";
    $("#alert-msg").append(
      `${where}: Da stimmt etwas nicht. Die Partitur zeigt noch die letzte funktionierende Version.`,
      el("span.eng-only", {}, ` (${e.message})`),
    );
  }

  // master state
  const busy = state.mastering.has(song.name);
  const btn = $("#btn-master");
  btn.textContent = busy ? "Master läuft …" : "Master erstellen";
  btn.classList.toggle("blink", busy);
  btn.setAttribute("aria-disabled", String(busy));
  const mchip = $("#master-chip");
  if (!song.master?.exists) {
    mchip.hidden = false;
    mchip.className = "chip";
    mchip.textContent = "Noch kein Master";
  } else if (song.master.stale) {
    mchip.hidden = false;
    mchip.className = "chip alert";
    mchip.textContent = "Master veraltet";
  } else {
    mchip.hidden = false;
    mchip.className = "chip ok";
    mchip.textContent = "Master fertig";
  }
  mchip.dataset.tip = song.master?.exists
    ? `Die MP3 für deinen Film liegt im Ordner ${song.master.folder}`
    : "Noch keine MP3. Klick auf „Master erstellen“.";
}
