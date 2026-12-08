// Song list in the style of reference image 1 (left): number pill · name block · big number.
// It shows one project at a time: a film (folder songs/<film>/) or the Einzelstücke. The film bar
// on top names it; a click there turns the list into the list of films, ending in "+ Neuer Film".

import { emit, on, project, projectSongs, projectTitle, select, setProject, state } from "./core.js";
import { blip } from "./sfx.js";
import { $, el, pad, upper } from "./ui.js";

const drafts = new Set(); // songs with unsaved edits in the code view
let picking = false;      // the film list is open instead of the songs

function songRow(s, i) {
  const errors = s.engrave?.errors?.length;
  const row = el(
    "button.song-row",
    {
      "data-name": s.name,
      "aria-current": s.name === state.current ? "true" : null,
      "data-tip": `${s.title}${s.subtitle ? " – " + s.subtitle : ""}`,
      onclick: () => {
        blip("select");
        select(s.name, { user: true });
      },
    },
    el("span.nr", {}, pad(i + 1)),
    el("span.name", {}, el("span", {}, upper(s.title))),
    el("span.sec.num", {}, s.duration ? Math.round(s.duration) : "--"),
  );
  row.classList.toggle("active", s.name === state.current);
  row.classList.toggle("busy", state.engraving === s.name || state.mastering.has(s.name));
  row.classList.toggle("error", Boolean(errors));
  row.classList.toggle("draft", drafts.has(s.name));
  if (drafts.has(s.name)) row.dataset.tip += " (nicht gespeichert)";
  return row;
}

const pieces = (n) => (n === 1 ? "1 Stück" : `${n} Stücke`);

/** An empty film: a dashed row where its first piece will appear. */
function ghostRow() {
  return el(
    "div.song-row.ghost",
    { "data-tip": "Hier erscheint dein erstes Stück. Klick auf + Neuer Song oder erzähl Claude im Chat von deiner Szene." },
    el("span.nr", {}, "01"),
    el("span.name", {}, el("span", {}, "Erstes Stück")),
    el("span.sec.num", {}, "--"),
  );
}

function filmTip(f, count) {
  if (f.name === "") return `Einzelstücke: Songs, die zu keinem Film gehören, zum Beispiel die Beispiele. ${pieces(count)}.`;
  const head = `Film „${f.title}“ (Ordner songs/${f.name}/), ${pieces(count)}.`;
  const about = f.summary ? ` ${f.summary}` : f.notes ? "" : " Erzähl Claude, worum es im Film geht, dann schreibt es eine Filmmappe.";
  return head + about;
}

/** Every project for the film list: the films, then the Einzelstücke. */
function projects() {
  const films = [...(state.films || [])];
  // a song may arrive before its film's entry (or its film.md title): give it a plain one
  for (const s of state.songs.values()) {
    if (s.film && !films.some((f) => f.name === s.film)) films.push({ name: s.film, title: s.film, notes: false, summary: "" });
  }
  return [...films, { name: "", title: "Einzelstücke", notes: true, summary: "" }];
}

function closePicker() {
  if (!picking) return;
  picking = false;
  render();
}

function filmPick(f, active) {
  const count = projectSongs(f.name).length;
  return el(
    `button.film-pick${f.name === "" ? ".loose" : ""}`,
    {
      type: "button",
      "aria-current": f.name === active ? "true" : null,
      "data-tip": filmTip(f, count),
      onclick: (e) => {
        blip("select");
        picking = false;
        if (f.name === project()) render();
        else setProject(f.name); // renders through the "project" and "song:select" events
        if (e.detail === 0) $("#film-switch").focus(); // keyboard: back to the bar
      },
    },
    el("span.title", {}, el("span", {}, upper(f.title))),
    el("span.count.num", {}, pad(count)),
  );
}

function newFilmButton() {
  return el(
    "button.film-pick.new",
    {
      type: "button",
      "aria-disabled": String(!state.connected),
      "data-tip": "Neuer Film: legt einen Ordner mit Filmmappe an. Name, Handlung und Stimmung kannst du eintragen, musst aber nicht. Danach schreibt Claude das erste Stück.",
      onclick: () => {
        if (!state.connected) return;
        picking = false;
        render();
        emit("newfilm");
      },
    },
    el("span.plus", {}, "+"),
    el("span.label", {}, "Neuer Film"),
  );
}

function render({ opened = false } = {}) {
  const rows = $("#songrows");
  const p = project();
  const songs = projectSongs(p);
  const bar = $("#film-switch");
  bar.setAttribute("aria-expanded", String(picking));
  bar.querySelector(".arrow").textContent = picking ? "▴" : "▾";
  bar.querySelector(".title").textContent = picking ? "Film wählen" : upper(projectTitle(p));
  bar.querySelector(".count").textContent = picking ? "" : pad(songs.length);
  $(".songlist").classList.toggle("picking", picking); // "+ Neuer Song" steps aside meanwhile
  $("#arm-count").textContent = pad(songs.length);
  $("#btn-newsong").dataset.tip = p
    ? `Neuer Song für „${projectTitle(p)}“: Claude fängt ein neues Gespräch an und schreibt ein weiteres Stück für diesen Film.`
    : "Neuer Song: Claude fängt ein neues Gespräch an. Erzähl, was in deiner Szene passiert.";

  if (picking) {
    // the film list hangs from the bar like an LCARS bracket (lcars.css: .film-menu)
    const menu = el("div.film-menu", { role: "group", "aria-label": "Filme" }, ...projects().map((f) => filmPick(f, p)), newFilmButton());
    menu.classList.toggle("drop", opened);
    rows.replaceChildren(menu);
    rows.scrollTop = 0;
    return;
  }
  // the list in file order (01-vorspann, 02-…), as the film runs
  rows.replaceChildren(
    ...(songs.length
      ? songs.map(songRow)
      : [ghostRow()]),
  );
}

let flashTimer = 0;
function flash() {
  const bar = $("#film-switch");
  bar.classList.remove("flash");
  void bar.offsetWidth; // restart the animation
  bar.classList.add("flash");
  clearTimeout(flashTimer);
  flashTimer = setTimeout(() => bar.classList.remove("flash"), 2200);
}

export function initSongList() {
  const rows = $("#songrows");
  $("#film-switch").addEventListener("click", (e) => {
    picking = !picking;
    blip("toggle");
    render({ opened: picking });
    // keyboard (Enter/Space): straight into the list, on the film that is open now
    if (picking && e.detail === 0) rows.querySelector(".film-pick[aria-current]")?.focus({ preventScroll: true });
  });
  // Esc closes the film list (the list or its bar has the focus)
  $(".songlist").addEventListener("keydown", (e) => {
    if (e.key === "Escape" && picking) {
      e.preventDefault();
      closePicker();
      $("#film-switch").focus();
    }
  });

  on("songs", render);
  on("films", render);
  on("link", render);
  on("project", ({ from, user }) => {
    picking = false;
    render();
    if (!user && from != null) flash(); // "Folgen" took the list into another film
  });
  on("song:select", () => {
    render();
    rows.querySelector(".song-row.active")?.scrollIntoView({ block: "nearest" });
  });
  on("engraving", render);
  on("mastering", render);
  on("editor:dirty", ({ name, dirty }) => {
    if (dirty === drafts.has(name)) return;
    if (dirty) drafts.add(name);
    else drafts.delete(name);
    render();
  });
}
