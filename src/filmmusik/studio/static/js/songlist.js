// Song list in the style of reference image 1 (left): number pill · name block · big number.

import { on, select, state } from "./core.js";
import { blip } from "./sfx.js";
import { $, el, pad, upper } from "./ui.js";

const drafts = new Set(); // songs with unsaved edits in the code view

export function initSongList() {
  const rows = $("#songrows");

  function render() {
    const songs = [...state.songs.values()];
    rows.replaceChildren(
      ...songs.map((s, i) => {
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
      }),
    );
    $("#arm-count").textContent = pad(songs.length);
  }

  on("songs", render);
  on("song:select", render);
  on("engraving", render);
  on("mastering", render);
  on("editor:dirty", ({ name, dirty }) => {
    if (dirty === drafts.has(name)) return;
    if (dirty) drafts.add(name);
    else drafts.delete(name);
    render();
  });
}
