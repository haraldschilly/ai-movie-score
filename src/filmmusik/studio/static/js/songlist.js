// Song list in the style of reference image 1 (left): number pill · name block · big number.
// With films (folders songs/<film>/) the list is grouped: loose songs first, then one
// foldable group per film with its title from film.md and a "+" for a new song in that film.

import { emit, on, savePrefs, select, state } from "./core.js";
import { blip } from "./sfx.js";
import { $, el, pad, upper } from "./ui.js";

const drafts = new Set(); // songs with unsaved edits in the code view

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

function folded(film) {
  return (state.prefs.folded || []).includes(film);
}

function toggleFold(film) {
  const set = new Set(state.prefs.folded || []);
  if (set.has(film)) set.delete(film);
  else set.add(film);
  state.prefs.folded = [...set];
  savePrefs();
  blip("toggle");
  emit("songs", state.songs);
}

function filmTip(f, count) {
  const head = `Film „${f.title}“ (Ordner songs/${f.name}/), ${count === 1 ? "1 Stück" : `${count} Stücke`}.`;
  const about = f.summary ? ` ${f.summary}` : f.notes ? "" : " Erzähl Claude, worum es im Film geht, dann schreibt es eine Filmmappe.";
  return `${head}${about} Klick: auf- oder zuklappen.`;
}

function filmGroup(f, songs) {
  const closed = folded(f.name);
  const hasCurrent = songs.some((s) => s.name === state.current);
  // folded: only the open song stays visible, so you never lose track of it
  const shown = closed ? songs.filter((s) => s.name === state.current) : songs;
  const head = el(
    "div.film-head",
    {},
    el(
      "button.film-toggle",
      {
        type: "button",
        "aria-expanded": String(!closed),
        "data-tip": filmTip(f, songs.length),
        onclick: () => toggleFold(f.name),
      },
      el("span.arrow", {}, closed ? "▸" : "▾"),
      el("span.title", {}, upper(f.title)),
      el("span.count.num", {}, pad(songs.length)),
    ),
    el(
      "button.film-new",
      {
        type: "button",
        "aria-label": `Neuer Song für ${f.title}`,
        "aria-disabled": String(state.newBlocked ?? true),
        "data-tip": `Neuer Song für „${f.title}“: Claude schreibt ein weiteres Stück für diesen Film.`,
        onclick: () => emit("newsong", { film: f.name, title: f.title }),
      },
      "+",
    ),
  );
  const group = el(
    "div.film-group",
    { "data-film": f.name },
    head,
    el("div.film-rows", {}, ...shown.map((s) => songRow(s, songs.indexOf(s)))),
  );
  group.classList.toggle("folded", closed);
  group.classList.toggle("has-current", hasCurrent);
  return group;
}

export function initSongList() {
  const rows = $("#songrows");

  function render() {
    const songs = [...state.songs.values()];
    const films = [...(state.films || [])];
    // a song may arrive before its film's header (or its film.md title): give it a plain one
    for (const s of songs) {
      if (s.film && !films.some((f) => f.name === s.film)) films.push({ name: s.film, title: s.film, notes: false, summary: "" });
    }
    const loose = songs.filter((s) => !s.film);
    if (!films.length) {
      rows.replaceChildren(...loose.map(songRow)); // no films: the list as it always was
    } else {
      const looseGroup = loose.length
        ? el(
            "div.film-group.loose",
            {},
            el("div.film-head", {}, el("span.film-label", { "data-tip": "Einzelstücke: Songs, die zu keinem Film gehören." }, "Einzelstücke")),
            el("div.film-rows", {}, ...loose.map(songRow)),
          )
        : null;
      rows.replaceChildren(
        ...[looseGroup, ...films.map((f) => filmGroup(f, songs.filter((s) => s.film === f.name)))].filter(Boolean),
      );
    }
    $("#arm-count").textContent = pad(songs.length);
  }

  on("songs", render);
  on("films", render);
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
