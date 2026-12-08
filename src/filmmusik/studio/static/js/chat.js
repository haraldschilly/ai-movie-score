// Communication panel: chat with Claude, streamed live. Tool calls show up as
// LCARS status chips ("NOTEN SCHREIBEN · ABENTEUER"), not as raw commands.
// Context chips (current song, clicked note, mixer settings) travel with the message.

import { openChat } from "./bridge.js";
import { currentSong, emit, on, project, projectTitle, send, state } from "./core.js";
import { describeMix } from "./mixer.js";
import { blip } from "./sfx.js";
import { $, el, upper } from "./ui.js";

const QUICK = [
  { label: "Schneller", text: "Mach den Song etwas schneller." },
  { label: "Langsamer", text: "Mach den Song etwas langsamer." },
  { label: "Gruseliger", text: "Mach den Song gruseliger." },
  { label: "Fröhlicher", text: "Mach den Song fröhlicher." },
  { label: "Lauter Schluss", text: "Lass den Song am Ende lauter und größer werden." },
];
const NEW_SONG = "Neuer Song: ";
// starts something new: not about the open song ("Neuer Film: …" can still be typed by hand)
const FRESH = /^neuer (song|film)\b/i;

let log;
let live = null;        // the bubble that is filling right now
let liveText = "";
let context = null;     // {kind, label, loc} from the score / code
let pauseBlink = 0;     // timer: PAUSE blinks briefly when someone sends during a pause
let mixContext = null;  // text from the mixer
let newFor = null;      // film whose "+ Neuer Song" started this new song

// --- tiny, safe markdown: **bold**, `code`, line breaks, "- " lists ---------------
function inline(text) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let last = 0;
  for (const m of text.matchAll(re)) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const t = m[0];
    out.push(t.startsWith("**") ? el("strong", {}, t.slice(2, -2)) : el("code", {}, t.slice(1, -1)));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

function markdown(text) {
  const box = el("div.md");
  let list = null;
  for (const raw of text.replace(/\r/g, "").split("\n")) {
    const line = raw.replace(/^#+\s*/, "");
    const item = line.match(/^\s*(?:[-*•]|\d+\.)\s+(.*)$/);
    if (item) {
      if (!list) box.append((list = el("ul")));
      list.append(el("li", {}, ...inline(item[1])));
      continue;
    }
    list = null;
    if (line.trim()) box.append(el("p", {}, ...inline(line)));
  }
  return box;
}

// --- entries -------------------------------------------------------------------------
function bubble(entry) {
  if (entry.role === "tool") return chip(entry);
  if (entry.role === "status") return el("div.chat-status", { "data-id": entry.id }, upper(entry.text));
  if (entry.role === "error") {
    return el(
      "div.chat-entry.error",
      { "data-id": entry.id },
      el("span.who", {}, "Hinweis"),
      el("div.body", {}, markdown(entry.text), entry.detail ? el("div.eng-only.detail", {}, entry.detail) : null),
    );
  }
  const mine = entry.role === "user";
  return el(
    `div.chat-entry.${mine ? "user" : "claude"}`,
    { "data-id": entry.id },
    el("span.who", {}, mine ? "Du" : "Claude"),
    el("div.body", {}, mine ? el("p", {}, entry.text) : markdown(entry.text), entry.context ? el("span.chip.ctx", {}, upper(entry.context)) : null),
  );
}

const STATE_TEXT = { run: "läuft", ok: "fertig", error: "Fehler", blocked: "gesperrt" };

function chip(entry) {
  const why = [entry.input, entry.reason].filter(Boolean);
  const node = el(
    "div.chat-tool-box",
    { "data-id": entry.id, "data-tool": entry.tool_id },
    el(
      `div.chat-tool.${entry.status}`,
      {
        "data-kind": entry.kind,
        "data-tip": entry.status === "blocked"
          ? "Das darf Claude im Studio nicht. Claude nimmt dann einen anderen, erlaubten Weg."
          : null,
      },
      el("i.led"),
      el("span.label", {}, upper(entry.label)),
      entry.detail ? el("span.detail", {}, upper(entry.detail)) : null,
      el("span.state", {}, STATE_TEXT[entry.status] || ""),
    ),
    // Technik: what exactly was asked, and why it was refused or failed
    why.length ? el("div.chat-tool-why.eng-only", {}, ...why.map((t, i) => el(i ? "div.reason" : "code", {}, t))) : null,
  );
  return node;
}

function scrollDown(force = false) {
  const nearBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 120;
  if (force || nearBottom) log.scrollTop = log.scrollHeight;
}

function append(node) {
  log.querySelector(".standby, .chat-welcome")?.remove();
  log.append(node);
  scrollDown(true);
}

function renderHistory(history) {
  log.replaceChildren();
  live = null;
  if (!history?.length) {
    log.append(
      el(
        "div.chat-welcome",
        {},
        el("span.num", {}, "01"),
        el("p", {}, "Erzähl Claude, was in deiner Szene passiert und wie lang sie ist."),
        el("p.hint", {}, "Zum Beispiel: „20 Sekunden gruselige Musik, jemand schleicht durch einen dunklen Keller.“"),
      ),
    );
    return;
  }
  for (const e of history) log.append(bubble(e));
  scrollDown(true);
}

// --- input -----------------------------------------------------------------------------
function renderContext() {
  const box = $("#chat-context");
  const s = currentSong();
  const chips = [];
  if (s) chips.push(el("span.chip.song", { "data-tip": "Dieser Song ist gerade offen. Claude weiß das." }, `Song · ${upper(s.title)}`));
  else if (project()) {
    // an empty film: Claude still knows which film (and its Filmmappe) the message is about
    chips.push(el("span.chip.song", { "data-tip": "Dieser Film ist gerade gewählt. Claude weiß das." }, `Film · ${upper(projectTitle())}`));
  }
  if (context) {
    chips.push(
      el(
        "button.chip.ctx",
        { "data-tip": "Bezug: Claude weiß, worauf du geklickt hast. Klick = entfernen.", onclick: () => ((context = null), renderContext()) },
        `${upper(context.label)} ✕`,
      ),
    );
  }
  if (mixContext) {
    chips.push(el("button.chip.mix", { "data-tip": "Mischpult-Einstellungen gehen mit. Klick = entfernen.", onclick: () => ((mixContext = null), renderContext()) }, "Mischpult ✕"));
  }
  box.replaceChildren(...chips);
}

// --- model and Claude quota (limits.py) ------------------------------------------------
export const WINDOWS = { five_hour: "5 Std", seven_day: "Woche" }; // the same two as limits.py
export const clock = (ts) => new Date(ts * 1000).toLocaleString("de-DE", { weekday: "short", hour: "2-digit", minute: "2-digit" });

/** "claude-opus-5-5" -> "Opus 5.5" (a date suffix is dropped); before the first answer the
 *  alias from STUDIO_MODEL ("opus"). */
export function modelLabel(c) {
  const m = /claude-([a-z]+)-(\d{1,2})(?:-(\d{1,2}))?(?!\d)/.exec(c.model_name || "");
  const name = m ? `${m[1]} ${m[2]}${m[3] ? "." + m[3] : ""}` : c.model || "--";
  return name.charAt(0).toUpperCase() + name.slice(1);
}

/** Windows that still count (their reset time is ahead), as [name, window, whole percent]. */
export function liveWindows(c) {
  const now = Date.now() / 1000;
  return Object.entries(c.limits?.windows || {})
    .filter(([name, w]) => name in WINDOWS && typeof w?.used === "number" && !(w.resets_at && w.resets_at <= now))
    .map(([name, w]) => [name, w, Math.round(w.used * 100)]); // same rounding as limits.percent()
}

/** The pause the server reported (reserve reached), unless its window has started over by now. */
export function pausedNow(c) {
  const p = c.paused;
  return p && !(p.until && p.until * 1000 <= Date.now()) ? p : null;
}

function renderMeter(c) {
  const reserve = c.reserve ?? 0;
  const limit = 100 - reserve;
  const parts = [el("span.model", {}, modelLabel(c))];
  const tips = [`Modell: ${c.model_name || c.model || "unbekannt"}.`];
  const api = Boolean(c.api_key);
  const paused = pausedNow(c);
  if (api) {
    parts.push(el("span", {}, "API-Key"));
    tips.push("Mit API-Key kostet jede Anfrage Guthaben; ein Abo-Kontingent gibt es dann nicht.");
  }
  for (const [name, w, pct] of api ? [] : liveWindows(c)) {
    const cls = paused?.window === name || (reserve && pct >= limit) ? ".bad" : reserve && pct >= limit - 15 ? ".warn" : "";
    const label = WINDOWS[name] || name;
    parts.push(el(`span.win${cls}`, {}, `${label} `, el("b", {}, `${pct} %`)));
    tips.push(`${label}: ${pct} % verbraucht${w.resets_at ? `, neu ab ${clock(w.resets_at)}` : ""}.`);
  }
  tips.push(reserve
    ? `Ab ${limit} % macht der Chat Pause, damit für die Erwachsenen etwas übrig bleibt (STUDIO_RESERVE=${reserve}).`
    : "Keine Reserve eingestellt (STUDIO_RESERVE=0).");
  if (c.limits?.at) tips.push(`Stand: ${clock(c.limits.at)}.`);
  const box = $("#chat-meter");
  box.replaceChildren(...parts);
  box.dataset.tip = tips.join(" ");
}

function renderControls() {
  const c = state.chat || {};
  const online = state.connected && c.available;
  const paused = pausedNow(c);
  const blocked = !online || c.busy || Boolean(paused);
  const text = $("#chat-text");
  text.disabled = !online;
  text.placeholder = !online ? "Kommunikation nicht verbunden" : c.busy ? "Claude arbeitet …"
    : paused ? `Claude macht Pause${paused.until ? ` bis ${clock(paused.until)}` : ""}` : "Nachricht an Claude";
  $("#chat-send").setAttribute("aria-disabled", String(blocked));
  $("#btn-stop").setAttribute("aria-disabled", String(!c.busy));
  $("#btn-newchat").setAttribute("aria-disabled", String(!online || c.busy));
  $("#btn-newsong").setAttribute("aria-disabled", String(blocked));
  $("#btn-stage-newsong").setAttribute("aria-disabled", String(blocked)); // the same, on the empty film's card
  // "Schneller" & co. change the open song: nothing to change in an empty film
  for (const b of document.querySelectorAll("#chat-quick .pill")) b.setAttribute("aria-disabled", String(blocked || !state.current));
  renderMeter(c);
  const st = $("#chat-state");
  st.textContent = !online ? "OFFLINE" : c.busy ? "ARBEITET" : paused ? "PAUSE" : "BEREIT";
  st.classList.toggle("blink", Boolean(c.busy));
  $("#arm-link").textContent = state.connected ? (c.busy ? "Sende" : "Link 1") : "Link 0";
  document.body.classList.toggle("chat-busy", Boolean(c.busy));
}

function submit(text, { songWide = false } = {}) {
  const c = state.chat || {};
  text = (text ?? $("#chat-text").value).trim();
  if (pausedNow(c)) {
    // keeps what was typed; the status says why nothing happens
    blip("alert");
    const st = $("#chat-state");
    st.classList.add("blink");
    clearTimeout(pauseBlink);
    pauseBlink = setTimeout(() => st.classList.toggle("blink", Boolean(state.chat?.busy)), 1800);
    return;
  }
  if (!text || c.busy || !c.available) return;
  if (songWide && !state.current) return; // a quick button without an open song
  // a new song must not be mistaken for a change to the song that happens to be open;
  // "Schneller" & co. mean the whole song: a note clicked long ago must not go with it
  // without an open song (an empty film) the chosen film goes along, so Claude writes into it
  const fresh = FRESH.test(text);
  const film = newFor ?? project();
  const ctx = fresh ? (film && /^neuer song\b/i.test(text) ? { film } : {})
    : state.current ? { song: state.current, label: songWide ? null : context?.label, mix: mixContext }
    : project() ? { film: project() } : {};
  if (!send({ type: "chat.send", text, context: ctx })) return;
  blip("send");
  $("#chat-text").value = "";
  context = null;
  mixContext = null;
  newFor = null;
  renderContext();
}

function draft(text, focusEnd = true) {
  openChat();
  const t = $("#chat-text");
  t.value = text;
  t.focus();
  if (focusEnd) t.setSelectionRange(text.length, text.length);
}

// "Neuer Song": fresh conversation (Claude forgets the old song), then a prefilled prompt.
// In a film (the film bar), and for a film just made with "+ Neuer Film", the song goes into that film.
function startNew(text, film = null) {
  const c = state.chat || {};
  if (!state.connected || !c.available || c.busy || pausedNow(c)) return;
  blip("select");
  if (c.history?.length) send({ type: "chat.reset" });
  context = null;
  mixContext = null;
  newFor = film;
  renderContext();
  draft(text);
}

function newSong() {
  const p = project();
  if (p) startNew(`Neuer Song für „${projectTitle(p)}“: `, p);
  else startNew(NEW_SONG);
}

export function initChat() {
  log = $("#chat-log");
  // percentages and a pause run out by themselves: look again now and then
  setInterval(() => (renderControls(), emit("chat:tick")), 30_000);

  $("#chat-quick").replaceChildren(
    ...QUICK.map((q) =>
      el(
        "button.pill",
        {
          type: "button",
          "data-tip": `Schickt an Claude: „${q.text}“`,
          onclick: () => submit(q.text, { songWide: true }),
        },
        q.label,
      ),
    ),
  );

  $("#chat-form").addEventListener("submit", (e) => {
    e.preventDefault();
    submit();
  });
  $("#chat-text").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      submit();
    }
  });
  $("#btn-stop").addEventListener("click", () => {
    if (!state.chat?.busy) return;
    blip("alert");
    send({ type: "chat.stop" });
  });
  $("#btn-newsong").addEventListener("click", newSong);
  $("#btn-stage-newsong").addEventListener("click", newSong);
  on("newsong", ({ film, title }) => startNew(`Neuer Song für „${title}“: `, film));
  $("#btn-newchat").addEventListener("click", () => {
    if (state.chat?.busy) return;
    blip("toggle");
    send({ type: "chat.reset" });
  });

  // --- server events ---
  on("chat:state", (c) => {
    renderControls();
    if (c?.history) renderHistory(c.history);
  });
  on("ws:chat_state", (m) => {
    const hadHistory = state.chat?.history?.length;
    state.chat = m.chat;
    emit("chat:state-lite", m.chat);
    renderControls();
    if (!m.chat.history.length && hadHistory) renderHistory([]);
  });
  on("ws:chat_delta", (m) => {
    if (!live) {
      live = el("div.chat-entry.claude.live", {}, el("span.who", {}, "Claude"), el("div.body", {}, el("div.md")));
      liveText = "";
      append(live);
    }
    liveText += m.text;
    live.querySelector(".body").replaceChildren(markdown(liveText));
    scrollDown();
  });
  on("ws:chat_message", (m) => {
    if (log.querySelector(`[data-id="${m.entry.id}"]`)) return;
    const node = bubble(m.entry);
    if (m.replaces_stream && live) {
      live.replaceWith(node);
      live = null;
      scrollDown();
      return;
    }
    live = null;
    append(node);
    if (!state.prefs.chat && m.entry.role !== "user") $("#btn-chat").classList.add("blink"); // folded: show there is news
    if (m.entry.role === "assistant") blip("tap");
    if (m.entry.role === "error") blip("alert");
  });
  on("ws:chat_tool", (m) => {
    live = null;
    const existing = log.querySelector(`[data-id="${m.entry.id}"]`);
    const node = chip(m.entry);
    if (existing) existing.replaceWith(node);
    else append(node);
  });
  on("ws:chat_done", (m) => {
    live = null;
    if (m.ok !== false && state.prefs.engineer && m.cost != null) {
      append(el("div.chat-status.eng-only", {}, `${m.seconds} S · ${m.turns} SCHRITTE · ${m.cost.toFixed(3)} $`));
    }
    blip(m.ok === false ? "alert" : "done");
  });
  on("ws:chat_error", (m) => {
    append(el("div.chat-status.warn", {}, upper(m.message)));
    blip("alert");
  });
  on("link", renderControls);

  // --- context from other panels ---
  on("context", (c) => {
    if (!c && context?.kind !== "note") return;
    context = c;
    renderContext();
  });
  on("chat:draft", ({ text }) => draft(text));
  on("chat:mix", () => {
    openChat();
    const parts = describeMix();
    if (!parts.length) {
      append(el("div.chat-status.warn", {}, "Stell erst am Mischpult etwas ein (leiser, stumm, links …)."));
      return;
    }
    mixContext = parts.join(", ");
    renderContext();
    draft(`Bitte übernimm meine Mischung in die Noten: ${mixContext}.`);
  });
  on("song:select", () => {
    context = null;
    renderContext();
    renderControls();
  });
  on("project", renderContext);
  on("films", renderContext); // a film's title comes from film.md
  renderContext();
  renderControls();
}
