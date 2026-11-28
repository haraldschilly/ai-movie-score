// Score view: the LilyPond SVG, inline and coloured by CSS. Every note is a
// link `textedit://file:line:char:column`; clicking one jumps to the code,
// moving the cursor in the code lights up the matching notes.

import { currentSong, emit, on, songUrl, state } from "./core.js";
import { describe, locate } from "./lyinfo.js";
import { blip } from "./sfx.js";
import { showView, toggleSplit } from "./bridge.js";
import { attach as attachPlayhead, initPlayhead } from "./playhead.js";
import { $, el, upper } from "./ui.js";

const XLINK = "http://www.w3.org/1999/xlink";
const SVG_NS = "http://www.w3.org/2000/svg";
let loadedVersion = null;
let anchorsByLine = new Map();
let source = "";
let zoom = Number(localStorage.getItem("klangbruecke-zoom") || 100);

export function initScore() {
  const view = $("#view-score");
  const paper = el("div.score-paper");
  const readout = el("div.score-readout", {}, el("span.label", {}, "Auswahl"), el("span.value#score-sel", {}, "Klick auf eine Note"));
  const zoomOut = el("button.pill.small.left", { "data-tip": "Noten kleiner", onclick: () => setZoom(zoom - 20) }, "−");
  const zoomIn = el("button.pill.small.right", { "data-tip": "Noten größer", onclick: () => setZoom(zoom + 20) }, "+");
  const zoomVal = el("span.num.zoom-val", {}, `${zoom}`);
  const splitBtn = el("button.pill.small.split-btn", {
    "data-tip": "Code daneben: Noten und LilyPond-Datei nebeneinander zeigen.",
    onclick: () => {
      blip("toggle");
      toggleSplit();
    },
  }, "Code daneben");
  const scroller = el("div.score-scroll", {}, paper);
  view.replaceChildren(
    scroller,
    el("div.score-foot", {}, readout, el("span.spacer"), splitBtn, zoomOut, zoomVal, zoomIn),
  );
  initPlayhead(paper, scroller);
  const syncSplit = () => splitBtn.classList.toggle("is-on", Boolean(state.prefs.split));
  syncSplit();
  on("split", syncSplit);

  function setZoom(z) {
    zoom = Math.max(40, Math.min(300, z));
    localStorage.setItem("klangbruecke-zoom", zoom);
    paper.style.setProperty("--score-w", `${zoom}%`);
    zoomVal.textContent = `${zoom}`;
    blip("tap");
  }
  paper.style.setProperty("--score-w", `${zoom}%`); // 100 = fit the width of the panel

  async function load(song, force = false) {
    if (!song) return;
    const version = `${song.name}@${song.engrave?.score_version}`;
    if (!song.engrave?.score_version) {
      paper.replaceChildren(el("div.standby", {}, el("span.num", {}, "47"), "Noten werden gesetzt"));
      loadedVersion = null;
      return;
    }
    if (!force && version === loadedVersion) return;
    const changed = loadedVersion !== null && loadedVersion !== version && loadedVersion.startsWith(`${song.name}@`);
    loadedVersion = version;
    const [svgText, info] = await Promise.all([
      fetch(`${songUrl(song.name, "score.svg")}?v=${song.engrave.score_version}`).then((r) => r.text()),
      fetch(songUrl(song.name)).then((r) => r.json()),
    ]);
    if (state.current !== song.name || loadedVersion !== version) return; // a newer load is under way
    source = info.source || "";
    const doc = new DOMParser().parseFromString(svgText, "image/svg+xml");
    const svg = doc.documentElement;
    if (svg.nodeName !== "svg") return;
    svg.removeAttribute("width");
    svg.removeAttribute("height");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `Partitur ${song.title}`);
    anchorsByLine = new Map();
    for (const a of svg.querySelectorAll("a")) {
      const href = a.getAttributeNS(XLINK, "href") || a.getAttribute("href") || "";
      const m = href.match(/:(\d+):(\d+):(\d+)$/);
      a.removeAttributeNS(XLINK, "href");
      a.removeAttribute("href");
      a.removeAttribute("style");
      if (!m) continue;
      const line = Number(m[1]);
      const col = Number(m[2]);
      a.dataset.line = line;
      a.dataset.col = col;
      a.classList.add("note");
      if (!anchorsByLine.has(line)) anchorsByLine.set(line, []);
      anchorsByLine.get(line).push(a);
    }
    sanitize(svg);
    paper.replaceChildren(document.importNode(svg, true));
    const inserted = paper.querySelector("svg");
    document.fonts.load('10px "LilyText"').finally(() => fitViewBox(inserted)); // measure with the real font
    // repeats that the score shows once but the sound plays twice: note times would not match
    attachPlayhead(!/\\repeat\s+(volta|segno|percent)\b/.test(source));
    if (changed) {
      // new version of the same song: line numbers may have moved, so the old pick is stale
      $("#score-sel").textContent = "Klick auf eine Note";
      emit("context", null);
    }
    // re-collect the live (imported) anchors
    anchorsByLine = new Map();
    for (const a of paper.querySelectorAll("a.note")) {
      const line = Number(a.dataset.line);
      if (!anchorsByLine.has(line)) anchorsByLine.set(line, []);
      anchorsByLine.get(line).push(a);
    }
  }

  // The SVG comes from a song file that Claude or a kid wrote, and LilyPond copies some
  // strings into it unescaped (e.g. \with-url "x\" onclick=\"…"). It goes into this page,
  // so strip anything that could run script or load something.
  // Allowlist of what LilyPond's SVG backend writes. Some song strings reach the SVG
  // unescaped (lysafe refuses the known ways), so nothing here may run script, load a
  // URL or style the page: no <style>, no style/href/on… attributes, no url(…) values.
  const SVG_OK = new Set(["svg", "g", "path", "rect", "line", "polygon", "polyline", "circle",
    "ellipse", "text", "tspan", "a", "title", "desc", "defs"]);
  const ATTR_OK = new Set(["transform", "fill", "d", "width", "height", "x", "y", "rx", "ry", "r",
    "cx", "cy", "x1", "y1", "x2", "y2", "points", "stroke", "stroke-width", "stroke-linecap",
    "stroke-linejoin", "stroke-dasharray", "font-family", "font-size", "font-weight", "font-style", "font-variant",
    "text-anchor", "color", "version", "viewbox", "preserveaspectratio", "xmlns", "xmlns:xlink",
    "class", "role", "aria-label"]);
  function sanitize(svg) {
    for (const node of [...svg.querySelectorAll("*")]) {
      if (node.namespaceURI !== SVG_NS || !SVG_OK.has(node.localName)) node.remove();
    }
    for (const node of [svg, ...svg.querySelectorAll("*")]) {
      for (const attr of [...node.attributes]) {
        const name = attr.name.toLowerCase();
        const ok = (ATTR_OK.has(name) || name.startsWith("data-")) && !/url\s*\(|javascript:/i.test(attr.value);
        if (!ok) node.removeAttributeNode(attr);
      }
    }
  }

  // Noteheads are tiny at fit width: a click picks the nearest note within reach.
  function noteAt(e) {
    const direct = e.target.closest("a.note");
    if (direct) return direct;
    let best = null;
    let bestD = 28 * 28;
    for (const a of paper.querySelectorAll("a.note")) {
      const r = a.getBoundingClientRect();
      const dx = Math.max(r.left - e.clientX, 0, e.clientX - r.right);
      const dy = Math.max(r.top - e.clientY, 0, e.clientY - r.bottom);
      const d = dx * dx + dy * dy;
      if (d < bestD) {
        bestD = d;
        best = a;
      }
    }
    return best;
  }

  paper.addEventListener("click", (e) => {
    const a = noteAt(e);
    if (!a) return;
    const line = Number(a.dataset.line);
    const col = Number(a.dataset.col);
    const loc = locate(source, line, col);
    mark([a], "sel");
    $("#score-sel").textContent = upper(describe(loc));
    blip("select");
    emit("score:note", { ...loc, song: state.current });
    emit("context", { kind: "note", label: describe(loc), loc });
  });

  paper.addEventListener("dblclick", (e) => {
    // with the code beside the score there is nothing to switch; it may be hidden on narrow screens
    if (noteAt(e) && $("#view-code").offsetParent === null) showView("code");
  });

  on("code:cursor", ({ line, col }) => {
    const list = anchorsByLine.get(line) || [];
    const exact = list.filter((a) => Number(a.dataset.col) === col);
    mark(exact.length ? exact : list, "cur");
    if (exact[0] || list[0]) (exact[0] || list[0]).scrollIntoView({ block: "nearest", inline: "nearest" });
  });

  on("song:select", (s) => {
    loadedVersion = null;
    $("#score-sel").textContent = "Klick auf eine Note";
    load(s);
  });
  on("song:update", (s) => load(s));
  on("score:reload", () => load(currentSong(), true));
}

/** LilyPond crops with its own font metrics; the browser's serif can be wider, so an
 *  instrument name like "Glockenspiel" would stick out on the left. Grow the viewBox to
 *  what is really drawn. */
function fitViewBox(svg) {
  if (!svg?.viewBox?.baseVal) return;
  const vb = svg.viewBox.baseVal;
  let bb;
  try {
    bb = svg.getBBox();
  } catch {
    return;
  }
  const pad = 0.8;
  const x0 = Math.min(vb.x, bb.x - pad);
  const x1 = Math.max(vb.x + vb.width, bb.x + bb.width + pad);
  if (x0 < vb.x || x1 > vb.x + vb.width) svg.setAttribute("viewBox", `${x0} ${vb.y} ${x1 - x0} ${vb.height}`);
}

function mark(list, cls) {
  for (const a of document.querySelectorAll(`.score-paper a.${cls}`)) a.classList.remove(cls);
  for (const a of list) a.classList.add(cls);
}
