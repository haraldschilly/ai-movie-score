// The bridge: top block row, system status LEDs, song title, master button,
// error banner, left-arm toggles (follow, palette, sounds, engineer) and the clock.

import { api, currentSong, emit, filmOf, on, project, projectTitle, savePrefs, songUrl, state } from "./core.js";
import { blip } from "./sfx.js";
import { describeMix } from "./mixer.js";
import { $, $$, ask, el, pad, upper } from "./ui.js";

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
    "#btn-chat": "chat",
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
      if (key === "engineer") emit("engineer", state.prefs.engineer);
      if (key === "chat") $("#btn-chat").classList.remove("blink");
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
    // the mixer only changes the LIVE preview; the MP3 comes from the notes
    const mix = describeMix();
    if (mix.length) {
      blip("alert");
      const choice = await ask({
        title: "Mischung noch nicht in den Noten",
        text: `Dein Mischpult (${mix.join(", ")}) wirkt nur beim Vorhören. Die MP3 entsteht aus den Noten. ` +
          "Soll Claude die Mischung zuerst in die Noten schreiben?",
        buttons: [
          { label: "Erst an Claude", value: "claude", primary: true },
          { label: "Trotzdem erstellen", value: "anyway" },
          { label: "Abbrechen", value: null },
        ],
      });
      if (choice === "claude") return emit("chat:mix");
      if (choice !== "anyway") return;
    }
    blip("send");
    const r = await api(songUrl(song.name, "master"), { method: "POST" });
    if (!r.ok && r.status !== 409) blip("alert");
  });
  $("#btn-download").addEventListener("click", () => blip("done"));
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
  on("films", () => renderSong(currentSong())); // the film's title comes from film.md
  on("project", () => renderSong(currentSong()));
  on("engraving", () => renderSong(currentSong()));
  on("mastering", () => renderSong(currentSong()));
  on("status", renderLeds);
  on("link", renderLeds);
  on("chat:state", renderLeds);
  on("chat:state-lite", renderLeds);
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
  document.body.classList.toggle("chat-folded", !p.chat);
  for (const [sel, on_] of [["#btn-follow", p.follow], ["#btn-sounds", p.sounds], ["#btn-engineer", p.engineer], ["#btn-chat", p.chat]]) {
    $(sel).classList.toggle("is-on", on_);
    $(sel).setAttribute("aria-pressed", String(on_));
  }
  $("#btn-palette .label").textContent = p.palette === "bruecke" ? "Brücke" : "Abendrot";
}

/** Open the folded chat (something was handed to Claude). */
export function openChat() {
  if (state.prefs.chat) return;
  state.prefs.chat = true;
  savePrefs();
  applyPrefs();
  $("#btn-chat").classList.remove("blink");
}

function followLatest() {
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
}

/** No song open (an empty film): the film's name on top and a hint card instead of the views. */
function renderEmpty() {
  const p = project();
  document.body.classList.add("no-song");
  $("#song-title").textContent = upper(projectTitle(p));
  $("#song-meta").textContent = upper(p ? "Film · noch kein Stück" : "noch kein Stück");
  for (const id of ["#hd-bpm", "#hd-bars", "#hd-sec"]) $(id).textContent = "--";
  $("#stage-alert").classList.remove("show");
  $("#stage-empty .head").textContent = p ? "Noch kein Stück in diesem Film." : "Noch keine Einzelstücke.";
  document.title = `${projectTitle(p)} · Klangbrücke`;
}

function renderSong(song) {
  if (!song) return state.connected ? renderEmpty() : undefined;
  document.body.classList.remove("no-song");
  $("#song-title").textContent = upper(song.title);
  const film = filmOf(song);
  const meta = [film ? `Film: ${film.title}` : null, song.key, song.time, song.tempo_text].filter(Boolean).map(upper).join(" · ");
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

  // master state: one button to make the MP3, one to take it home
  const busy = state.mastering.has(song.name);
  const btn = $("#btn-master");
  const m = song.master || {};
  btn.textContent = busy ? "Master läuft …" : m.stale ? "Master neu erstellen" : "Master erstellen";
  btn.classList.toggle("blink", busy);
  btn.classList.toggle("secondary", Boolean(m.exists && !m.stale && !busy));
  btn.classList.toggle("attention", Boolean(m.stale && !busy));
  btn.setAttribute("aria-disabled", String(busy));
  btn.dataset.tip = m.stale
    ? "Die Noten sind neuer als die MP3. Master neu erstellen, dann passt die MP3 wieder."
    : "Master erstellen: macht aus den Noten die fertige MP3 für deinen Film (dauert ein paar Sekunden).";
  const dl = $("#btn-download");
  dl.hidden = !m.exists;
  if (m.exists) {
    dl.href = `${songUrl(song.name, "master.mp3")}?download=1&v=${m.mtime}`;
    dl.textContent = m.stale ? "Alte MP3" : "MP3 herunterladen";
    dl.classList.toggle("stale", Boolean(m.stale));
    dl.dataset.tip = m.stale
      ? "Das ist noch die MP3 von vorher, ohne deine letzten Änderungen."
      : `Die fertige Musik für dein Videoprogramm. Sie liegt auch im Ordner ${m.folder}.`;
  }
}
