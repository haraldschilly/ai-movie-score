// Technik: with the "Technik" switch on, this panel takes the mixer's place and shows what
// the studio did: LilyPond's log for the preview, the master log, the system check and
// Claude's last turn (with every refused or failed tool call and the reason).

import { clock, liveWindows, modelLabel, pausedNow, WINDOWS } from "./chat.js";
import { api, currentSong, on, songUrl, state } from "./core.js";
import { blip } from "./sfx.js";
import { $, el, upper } from "./ui.js";

const TABS = [
  ["noten", "Noten"],
  ["master", "Master"],
  ["system", "System"],
  ["claude", "Claude"],
];

let tab = "noten";
let engrave = null;           // engrave.json of the current song
const masterLog = new Map();  // song -> [lines]
let lastTurn = null;          // {seconds, turns, cost, ok}
let body = null;

const time = (ts) => (ts ? new Date(ts * 1000).toLocaleTimeString("de-DE") : "--");
const row = (k, v, cls = "") => el(`div.tk-row${cls ? "." + cls : ""}`, {}, el("span.k", {}, k), el("span.v", {}, v ?? "--"));

function notenTab() {
  const s = currentSong();
  if (!s) return [el("p.tk-empty", {}, "Kein Song offen.")];
  const e = engrave || {};
  const out = [
    row("Datei", s.file),
    row("Vorschau", e.ok ? "ok" : e.ok === false ? "Fehler" : "--", e.ok === false ? "bad" : ""),
    row("Gesetzt", `${time(e.engraved_at)} · ${e.seconds ?? "--"} s`),
    row("Länge", s.duration ? `${s.duration.toFixed(1)} s · ${s.bars} Takte` : "--"),
  ];
  for (const x of [...(e.errors || []), ...(e.warnings || [])]) {
    const bad = (e.errors || []).includes(x);
    out.push(row(bad ? "Fehler" : "Warnung", `${x.line ? `Zeile ${x.line}: ` : ""}${x.message}`, bad ? "bad" : "warn"));
  }
  out.push(el("div.tk-sub", {}, "LilyPond-Protokoll"));
  out.push(el("pre.tk-log", {}, e.log?.trim() || "(leer: keine Meldungen)"));
  return out;
}

function masterTab() {
  const s = currentSong();
  if (!s) return [el("p.tk-empty", {}, "Kein Song offen.")];
  const m = s.master || {};
  const lines = masterLog.get(s.name) || [];
  return [
    row("MP3", m.exists ? m.file : "noch keine"),
    row("Erstellt", m.exists ? time(m.mtime) : "--"),
    row("Stand", !m.exists ? "--" : m.stale ? "veraltet (Noten sind neuer)" : "aktuell", m.stale ? "warn" : ""),
    row("Ordner", m.folder),
    el("div.tk-sub", {}, "Protokoll vom letzten Master in dieser Sitzung"),
    el("pre.tk-log", {}, lines.length ? lines.join("\n") : "(noch kein Master erstellt)"),
  ];
}

function systemTab() {
  const st = state.status || {};
  const out = Object.values(st).map((v) =>
    row(v.label, `${v.ok ? "ok" : v.optional ? "Hinweis" : "FEHLT"} · ${v.detail}`, v.ok ? "" : v.optional ? "warn" : "bad"));
  out.push(row("Verbindung", state.connected ? "verbunden" : "getrennt", state.connected ? "" : "bad"));
  return out.length ? out : [el("p.tk-empty", {}, "Systemcheck läuft …")];
}

function claudeTab() {
  const c = state.chat || {};
  const tools = (c.history || []).filter((e) => e.role === "tool");
  const odd = tools.filter((e) => e.status === "blocked" || e.status === "error").slice(-12).reverse();
  const out = [
    row("Verfügbar", c.available ? (c.offline ? `nein · ${c.offline}` : "ja") : "nein", c.available ? "" : "bad"),
    row("Modell", c.model_name ? `${modelLabel(c)} (${c.model_name})` : c.model || "--"),
    row("Anmeldung", c.api_key ? `API-Key${c.key_source && c.key_source !== "none" ? ` (${c.key_source})` : ""}`
      : c.key_source === "none" ? "Claude-Abo" : "--"),
    ...(c.api_key ? [] : liveWindows(c)).map(([name, w, pct]) => {
      const over = pausedNow(c)?.window === name || (c.reserve && pct >= 100 - c.reserve);
      const reset = w.resets_at ? ` · neu ab ${clock(w.resets_at)}` : "";
      return row(`Kontingent ${WINDOWS[name] || name}`, `${pct} % verbraucht${reset}`, over ? "bad" : "");
    }),
    row("Reserve", c.reserve ? `${c.reserve} % · Pause ab ${100 - c.reserve} % (STUDIO_RESERVE)` : "aus (STUDIO_RESERVE=0)"),
    row("Stand", c.limits?.at ? new Date(c.limits.at * 1000).toLocaleString("de-DE") : "noch keine Meldung"),
    ...(pausedNow(c) ? [row("Pause", "ja, bis das Fenster neu beginnt", "bad")] : []),
    row("Letzte Runde", lastTurn
      ? `${lastTurn.seconds ?? "--"} s · ${lastTurn.turns ?? "--"} Schritte · ${lastTurn.cost != null ? lastTurn.cost.toFixed(3) + " $ (API-Preis)" : "--"}`
      : "--"),
    row("Werkzeuge", `${tools.length} Aufrufe, davon ${tools.filter((e) => e.status === "blocked").length} gesperrt`),
    el("div.tk-sub", {}, "Gesperrt oder fehlgeschlagen (neueste zuerst)"),
  ];
  if (!odd.length) out.push(el("p.tk-empty", {}, "Nichts. Alles lief glatt."));
  for (const e of odd) {
    out.push(
      el(
        `div.tk-call.${e.status}`,
        {},
        el("div.tk-call-head", {}, `${e.status === "blocked" ? "GESPERRT" : "FEHLER"} · ${upper(e.label)} · ${e.tool || ""}`),
        e.input ? el("code", {}, e.input) : null,
        e.reason ? el("div.reason", {}, e.reason) : null,
      ),
    );
  }
  return out;
}

function render() {
  if (!body || !state.prefs.engineer) return;
  for (const b of document.querySelectorAll("#technik .tk-tab")) b.classList.toggle("is-on", b.dataset.tab === tab);
  const view = { noten: notenTab, master: masterTab, system: systemTab, claude: claudeTab }[tab];
  body.replaceChildren(...view());
}

let loadSeq = 0;

async function loadEngrave() {
  if (!state.prefs.engineer) return; // only while the view is visible
  const s = currentSong();
  const seq = ++loadSeq;
  engrave = null;
  if (!s) return render();
  const r = await api(songUrl(s.name, "engrave"));
  if (seq !== loadSeq) return; // a newer load won
  engrave = r.ok ? r.data : null;
  render();
}

export function initTechnik() {
  const box = $("#technik");
  body = el("div.tk-body");
  box.append(
    el(
      "div.tk-tabs",
      {},
      ...TABS.map(([id, label]) =>
        el("button.pill.small.tk-tab", { type: "button", "data-tab": id, onclick: () => ((tab = id), blip("tap"), render()) }, label),
      ),
    ),
    body,
  );
  on("song:select", loadEngrave);
  on("song:update", loadEngrave);
  on("engineer", (onOff) => onOff && loadEngrave());
  on("status", render);
  on("link", render);
  on("ws:master_started", (m) => masterLog.set(m.name, []));
  on("ws:master_log", (m) => {
    const lines = masterLog.get(m.name) || [];
    lines.push(m.line);
    masterLog.set(m.name, lines.slice(-200));
    if (tab === "master") render();
  });
  on("ws:master_done", () => tab === "master" && render());
  on("ws:chat_state", () => tab === "claude" && render());
  on("chat:tick", () => tab === "claude" && render()); // a pause or a window may have run out
  on("ws:chat_tool", (m) => {
    const h = state.chat?.history;
    if (h) {
      const i = h.findIndex((e) => e.id === m.entry.id);
      if (i >= 0) h[i] = m.entry;
      else h.push(m.entry);
    }
    if (tab === "claude") render();
  });
  on("ws:chat_done", (m) => {
    lastTurn = m;
    if (tab === "claude") render();
  });
}
