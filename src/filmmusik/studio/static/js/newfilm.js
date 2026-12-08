// "+ Neuer Film": a small form where everything is optional. The server makes songs/<film>/
// with its film.md (POST /api/films); the film shows up in the song list and the chat starts
// its first piece (the same "newsong" event as the "+" of a film).

import { api, emit, savePrefs, setFilms, state } from "./core.js";
import { blip } from "./sfx.js";
import { $, el } from "./ui.js";

// the buttons; the server takes any short word, so this list is the only place to extend
const MOODS = ["gruselig", "spannend", "fröhlich", "traurig", "abenteuerlich"];
const FREE = "Alles hier ist freiwillig. Du kannst es jetzt ausfüllen, musst aber nicht. "
  + "Später kannst du es jederzeit ergänzen oder Claude davon erzählen.";

let isOpen = false;

function moodButton(mood) {
  return el(
    "button.pill.small.nf-mood",
    {
      type: "button",
      "aria-pressed": "false",
      onclick: (e) => {
        const b = e.currentTarget;
        b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true"));
        blip("toggle");
      },
    },
    mood,
  );
}

function showFilm(name) {
  // a film folded earlier under the same name opens up; the new group scrolls into view
  const folded = state.prefs.folded || [];
  if (folded.includes(name)) {
    state.prefs.folded = folded.filter((f) => f !== name);
    savePrefs();
  }
  requestAnimationFrame(() => {
    for (const g of document.querySelectorAll("#songrows .film-group")) {
      if (g.dataset.film === name) g.scrollIntoView({ block: "nearest" });
    }
  });
}

function openDialog() {
  if (isOpen || !state.connected) return;
  isOpen = true;
  blip("select");
  let busy = false;

  const title = el("input.nf-input#nf-title", {
    type: "text", maxlength: 60, autocomplete: "off",
    placeholder: "z. B. Die Nacht im Wald, sonst heißt er Film 1",
  });
  const about = el("textarea.nf-input#nf-about", {
    maxlength: 600, rows: 3,
    placeholder: "z. B. Zwei Freunde verlaufen sich im Wald. Am Ende finden sie heim.",
  });
  const moods = MOODS.map(moodButton);
  const error = el("p.nf-error", { role: "alert", hidden: true });
  const cancel = el("button.pill", { type: "button", onclick: () => !busy && dlg.close() }, "Abbrechen");
  const create = el("button.pill.primary", { type: "submit" }, "Anlegen");

  async function submit(e) {
    e.preventDefault();
    if (busy) return;
    busy = true;
    create.setAttribute("aria-disabled", "true");
    error.hidden = true;
    blip("send");
    const body = {
      title: title.value,
      about: about.value,
      moods: moods.filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => b.textContent),
    };
    const r = await api("/api/films", { method: "POST", body }).catch(() => ({ ok: false, data: null }));
    busy = false;
    create.removeAttribute("aria-disabled");
    if (!r.ok || !r.data?.film) {
      blip("alert");
      error.textContent = r.data?.error || "Das hat nicht geklappt. Versuch es nochmal.";
      error.hidden = false;
      return;
    }
    const film = r.data.film;
    setFilms(r.data.films);
    showFilm(film.name);
    dlg.close();
    blip("done");
    emit("newsong", { film: film.name, title: film.title }); // fresh chat for its first piece
  }

  const dlg = el(
    "dialog.ask.nf",
    { "aria-labelledby": "nf-head" },
    el(
      "form.nf-form",
      { onsubmit: submit },
      el("div.ask-head#nf-head", {}, "Neuer Film"),
      el("p.ask-text.nf-free", {}, FREE),
      el("label.nf-label", { for: "nf-title" }, "Wie heißt dein Film? ", el("span.nf-opt", {}, "(freiwillig)")),
      title,
      el("label.nf-label", { for: "nf-about" }, "Worum geht es? ", el("span.nf-opt", {}, "(freiwillig)")),
      about,
      el("div.nf-label", { id: "nf-moods-label" }, "Stimmung ", el("span.nf-opt", {}, "(freiwillig, mehrere gehen)")),
      el("div.nf-moods", { role: "group", "aria-labelledby": "nf-moods-label" }, ...moods),
      error,
      el("div.ask-buttons", {}, cancel, create),
    ),
  );
  dlg.addEventListener("cancel", (e) => {
    if (busy) e.preventDefault(); // Esc while the server works: wait for it
  });
  dlg.addEventListener("close", () => {
    dlg.remove();
    isOpen = false;
  });
  document.body.append(dlg);
  dlg.showModal();
  title.focus();
}

export function initNewFilm() {
  $("#btn-newfilm").addEventListener("click", () => {
    if ($("#btn-newfilm").getAttribute("aria-disabled") === "true") return;
    openDialog();
  });
}
