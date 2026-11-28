// Code view: the .ly file in CodeMirror 6 with LilyPond colours, error lines,
// save with conflict protection (Claude may have changed the file meanwhile)
// and an unsaved draft per song, so switching songs never loses work.

import {
  Decoration,
  EditorState,
  EditorView,
  GutterMarker,
  HighlightStyle,
  RangeSetBuilder,
  StateEffect,
  StateField,
  StreamLanguage,
  bracketMatching,
  defaultKeymap,
  drawSelection,
  gutter,
  highlightActiveLine,
  highlightActiveLineGutter,
  highlightSelectionMatches,
  history,
  historyKeymap,
  indentWithTab,
  keymap,
  lineNumbers,
  searchKeymap,
  syntaxHighlighting,
  tags,
} from "../vendor/codemirror.js";
import { api, currentSong, emit, on, songUrl, state } from "./core.js";
import { describe, locate, tokenEnd } from "./lyinfo.js";
import { blip } from "./sfx.js";
import { $, el, upper } from "./ui.js";

// --- LilyPond, simple stream tokenizer ------------------------------------
const KEYWORDS = new Set(
  ("version header score layout midi new relative fixed with repeat unfold volta tremolo " +
    "alternative key time tempo clef partial bar mark override set unset once context " +
    "include language transpose times tuplet grace acciaccatura appoggiatura ottava " +
    "unfoldRepeats autoChange drummode chordmode chords markup paper book bookpart " +
    "major minor dorian phrygian lydian mixolydian aeolian locrian break pageBreak " +
    "voiceOne voiceTwo voiceThree voiceFour oneVoice skip").split(" "),
);
const DYNAMICS = /^(ppppp|pppp|ppp|pp|p|mp|mf|fff|ffff|ff|f|fp|sfz|sff|sf|sp|spp|rfz|cresc|decresc|dim|<|>|!)$/;
const NOTE = /^([a-g](?:isis|eses|is|es|ses|s)?|[rRsq])$/;

const lilypond = StreamLanguage.define({
  name: "lilypond",
  startState: () => ({ block: false }),
  token(stream, st) {
    if (st.block) {
      if (stream.skipTo("%}")) {
        stream.pos += 2;
        st.block = false;
      } else stream.skipToEnd();
      return "comment";
    }
    if (stream.eatSpace()) return null;
    if (stream.match("%{")) {
      st.block = true;
      return "comment";
    }
    if (stream.eat("%")) {
      stream.skipToEnd();
      return "comment";
    }
    if (stream.eat('"')) {
      let escaped = false;
      let ch;
      while ((ch = stream.next()) != null) {
        if (ch === '"' && !escaped) break;
        escaped = !escaped && ch === "\\";
      }
      return "string";
    }
    if (stream.eat("\\")) {
      if (stream.match(/^[<>!]/)) return "meta";
      if (stream.match(/^[A-Za-z]+/)) {
        const word = stream.current().slice(1);
        if (DYNAMICS.test(word)) return "meta";
        return KEYWORDS.has(word) ? "keyword" : "variableName.special";
      }
      stream.next();
      return "keyword";
    }
    if (stream.match(/^(<<|>>)/)) return "bracket";
    if (stream.match(/^[{}]/)) return "bracket";
    if (stream.match(/^</) ) return "bracket";
    if (stream.match(/^>/)) return "bracket";
    if (stream.eat("|")) return "operator";
    if (stream.match(/^-[.^>_!+-]/)) return "meta";
    if (stream.match(/^[~()[\]]/)) return "punctuation";
    if (stream.match(/^[A-Za-z]+/)) {
      const word = stream.current();
      if (NOTE.test(word)) {
        stream.match(/^[',]*!?\??\d*\.*(?::\d+)?(?:\*\d+(?:\/\d+)?)?/);
        return "atom";
      }
      if (stream.match(/^\s*=/, false)) return "def";
      return "variableName";
    }
    if (stream.match(/^\d+(?:\.\d+)?/)) return "number";
    if (stream.eat("=")) return "operator";
    stream.next();
    return null;
  },
  languageData: { commentTokens: { line: "%", block: { open: "%{", close: "%}" } } },
});

const highlight = HighlightStyle.define([
  { tag: tags.comment, color: "var(--c3)", fontStyle: "italic" },
  { tag: tags.string, color: "var(--c5)" },
  { tag: tags.keyword, color: "var(--c2)" },
  { tag: tags.special(tags.variableName), color: "var(--c6)" },
  { tag: tags.definition(tags.variableName), color: "var(--c1)", fontWeight: "600" },
  { tag: tags.variableName, color: "var(--c1)" },
  { tag: tags.atom, color: "var(--c7)" },
  { tag: tags.meta, color: "var(--alert)" },
  { tag: tags.number, color: "var(--c5)" },
  { tag: tags.operator, color: "var(--c4)" },
  { tag: tags.bracket, color: "var(--c2)" },
  { tag: tags.punctuation, color: "var(--c3)" },
]);

const theme = EditorView.theme(
  {
    "&": { height: "100%", backgroundColor: "#000", color: "var(--c7)", fontSize: "var(--code-size, 17px)" },
    ".cm-scroller": { fontFamily: "var(--code-font)", lineHeight: "1.45" },
    ".cm-content": { caretColor: "var(--c5)", padding: "6px 0" },
    ".cm-cursor, .cm-dropCursor": { borderLeft: "2px solid var(--c5)" },
    "&.cm-focused .cm-selectionBackground, .cm-selectionBackground, ::selection": {
      backgroundColor: "color-mix(in srgb, var(--c6) 45%, transparent) !important",
    },
    ".cm-activeLine": { backgroundColor: "color-mix(in srgb, var(--c4) 22%, transparent)" },
    ".cm-gutters": { backgroundColor: "#000", color: "var(--c4)", border: "none", fontFamily: "var(--font)" },
    ".cm-activeLineGutter": { backgroundColor: "var(--c4)", color: "#000" },
    ".cm-lineNumbers .cm-gutterElement": { padding: "0 10px 0 6px", minWidth: "40px" },
    ".cm-matchingBracket": { outline: "1px solid var(--c2)", backgroundColor: "transparent" },
    ".cm-error-line": { backgroundColor: "color-mix(in srgb, var(--alert) 28%, transparent)" },
    ".cm-err-gutter": { width: "14px" },
    ".cm-err-mark": { width: "10px", height: "10px", borderRadius: "50%", background: "var(--alert)", margin: "6px 2px 0" },
    ".cm-flash": { backgroundColor: "var(--c2)", color: "#000", borderRadius: "3px" },
    ".cm-searchMatch": { backgroundColor: "color-mix(in srgb, var(--c5) 35%, transparent)" },
    ".cm-panels": { backgroundColor: "#140d07", color: "var(--c7)" },
  },
  { dark: true },
);

// --- error lines + gutter --------------------------------------------------
const setErrors = StateEffect.define();
class ErrMark extends GutterMarker {
  toDOM() {
    return el("div.cm-err-mark");
  }
}
const errMark = new ErrMark();
const errorField = StateField.define({
  create: () => ({ lines: Decoration.none, marks: [] }),
  update(value, tr) {
    for (const e of tr.effects) if (e.is(setErrors)) return build(tr.state, e.value);
    if (!tr.docChanged) return value;
    return { lines: value.lines.map(tr.changes), marks: value.marks };
  },
  provide: (f) => EditorView.decorations.from(f, (v) => v.lines),
});
function build(st, lines) {
  const b = new RangeSetBuilder();
  const uniq = [...new Set(lines)].filter((l) => l >= 1 && l <= st.doc.lines).sort((a, b2) => a - b2);
  for (const l of uniq) {
    const line = st.doc.line(l);
    b.add(line.from, line.from, Decoration.line({ class: "cm-error-line" }));
  }
  return { lines: b.finish(), marks: uniq };
}
const errorGutter = gutter({
  class: "cm-err-gutter",
  lineMarker(view, line) {
    const n = view.state.doc.lineAt(line.from).number;
    return view.state.field(errorField).marks.includes(n) ? errMark : null;
  },
  lineMarkerChange: (u) => u.transactions.some((t) => t.effects.some((e) => e.is(setErrors))),
});

// --- flash a note after a click in the score --------------------------------
const flash = StateEffect.define();
const flashField = StateField.define({
  create: () => Decoration.none,
  update(value, tr) {
    for (const e of tr.effects) {
      if (e.is(flash)) {
        return e.value ? Decoration.set([Decoration.mark({ class: "cm-flash" }).range(e.value.from, e.value.to)]) : Decoration.none;
      }
    }
    return tr.docChanged ? Decoration.none : value;
  },
  provide: (f) => EditorView.decorations.from(f),
});

// --- the editor panel -------------------------------------------------------
let view = null;
let song = null;          // name of the song in the editor
let baseMtime = null;     // mtime of the file version the editor is based on
let baseSource = "";      // that version's text
const drafts = new Map(); // name -> {source, mtime} of unsaved edits
let loading = false;

export function initEditor() {
  const panel = $("#view-code");
  const status = el("span.code-status", {}, "");
  const file = el("span.code-file", {}, "");
  const where = el("span.code-where", {}, "");
  const saveBtn = el("button.pill.right.code-save", {
    "data-tip": "Speichern (Strg+S): Danach setzt das Studio die Noten neu und du siehst sie in der Partitur.",
    onclick: () => save(),
  }, "Speichern");
  const undoBtn = el("button.pill.left.small", {
    "data-tip": "Rückgängig (Strg+Z)",
    onclick: () => view && cmUndo(),
  }, "Zurück");
  const conflict = el(
    "div.code-conflict",
    { role: "alert" },
    el("span.msg", {}, "Die Datei wurde gerade woanders geändert (vielleicht von Claude)."),
    el("button.pill.small", { onclick: () => resolve("theirs"), "data-tip": "Die neue Version laden. Deine Änderungen hier gehen verloren." }, "Neue Version laden"),
    el("button.pill.small", { onclick: () => resolve("mine"), "data-tip": "Deine Version speichern und die andere überschreiben." }, "Meine behalten"),
  );
  const host = el("div.code-host");
  panel.replaceChildren(
    el("div.code-bar", {}, file, el("span.spacer"), where, status, undoBtn, saveBtn),
    conflict,
    host,
  );

  let conflictData = null;

  view = new EditorView({
    parent: host,
    state: makeState(""),
  });

  function makeState(doc) {
    return EditorState.create({
      doc,
      extensions: [
        lineNumbers(),
        errorGutter,
        highlightActiveLineGutter(),
        history(),
        drawSelection(),
        highlightActiveLine(),
        highlightSelectionMatches(),
        bracketMatching(),
        lilypond,
        syntaxHighlighting(highlight),
        theme,
        errorField,
        flashField,
        EditorView.lineWrapping,
        keymap.of([
          { key: "Mod-s", preventDefault: true, run: () => (save(), true) },
          indentWithTab,
          ...defaultKeymap,
          ...historyKeymap,
          ...searchKeymap,
        ]),
        EditorView.updateListener.of((u) => {
          if (u.docChanged && !loading) markDirty();
          if (u.selectionSet || u.docChanged) cursorMoved(u.state);
        }),
      ],
    });
  }

  function cmUndo() {
    const undo = historyKeymap.find((k) => k.key === "Mod-z");
    undo?.run(view);
    view.focus();
  }

  function setDoc(text, keepCursor = true) {
    const pos = keepCursor ? Math.min(view.state.selection.main.head, text.length) : 0;
    const top = keepCursor ? view.scrollDOM.scrollTop : 0; // a new version from Claude: stay where you were
    loading = true;
    view.setState(makeState(text));
    view.dispatch({ selection: { anchor: pos } });
    loading = false;
    view.scrollDOM.scrollTop = top;
    requestAnimationFrame(() => (view.scrollDOM.scrollTop = top));
    cursorMoved(view.state);
    showErrors();
  }

  function markDirty() {
    const dirty = view.state.doc.toString() !== baseSource;
    state.editorDirty = dirty;
    if (dirty) drafts.set(song, { source: view.state.doc.toString(), mtime: baseMtime });
    else drafts.delete(song);
    renderStatus();
    emit("editor:dirty", { name: song, dirty });
  }

  function renderStatus() {
    const s = currentSong();
    file.textContent = s ? s.file : "";
    const dirty = state.editorDirty;
    status.className = `code-status ${dirty ? "dirty" : "clean"}`;
    status.textContent = dirty ? "Nicht gespeichert" : "Gespeichert";
    saveBtn.classList.toggle("pulse", dirty);
    saveBtn.setAttribute("aria-disabled", String(!dirty));
  }

  function showErrors() {
    const s = currentSong();
    const lines = s && s.name === song ? (s.engrave?.errors || []).map((e) => e.line).filter(Boolean) : [];
    view.dispatch({ effects: setErrors.of(lines) });
  }

  let cursorTimer = null;
  function cursorMoved(st) {
    clearTimeout(cursorTimer);
    cursorTimer = setTimeout(() => {
      const head = st.selection.main.head;
      const line = st.doc.lineAt(head);
      const col = head - line.from;
      const loc = locate(st.doc.toString(), line.number, col);
      where.textContent = upper(describe(loc));
      emit("code:cursor", { line: line.number, col });
    }, 60);
  }

  async function load(s, { force = false } = {}) {
    if (!s) return;
    if (s.name === song && !force) return;
    song = s.name;
    conflict.classList.remove("show");
    const r = await api(songUrl(s.name));
    if (!r.ok || song !== s.name) return;
    baseSource = r.data.source;
    baseMtime = r.data.mtime;
    const draft = drafts.get(s.name);
    setDoc(draft ? draft.source : baseSource, false);
    state.editorDirty = Boolean(draft);
    if (draft && draft.mtime !== baseMtime) showConflict({ source: baseSource, mtime: baseMtime });
    renderStatus();
  }

  async function save(overwrite = false) {
    if (!song || (!state.editorDirty && !overwrite)) return;
    const source = view.state.doc.toString();
    const r = await api(songUrl(song), {
      method: "PUT",
      body: { source, mtime: overwrite ? conflictData?.mtime : baseMtime },
    });
    if (r.ok) {
      baseSource = source;
      baseMtime = r.data.mtime;
      drafts.delete(song);
      state.editorDirty = false;
      conflict.classList.remove("show");
      conflictData = null;
      renderStatus();
      emit("editor:dirty", { name: song, dirty: false });
      blip("done");
    } else if (r.status === 409) {
      showConflict(r.data);
      blip("alert");
    } else {
      blip("alert");
    }
  }

  function showConflict(data) {
    conflictData = data;
    conflict.classList.add("show");
  }

  function resolve(which) {
    if (!conflictData) return;
    blip("tap");
    if (which === "theirs") {
      baseSource = conflictData.source;
      baseMtime = conflictData.mtime;
      drafts.delete(song);
      setDoc(baseSource);
      state.editorDirty = false;
      conflict.classList.remove("show");
      conflictData = null;
      renderStatus();
      emit("editor:dirty", { name: song, dirty: false });
    } else {
      save(true);
    }
  }

  // file changed on disk (Claude, the kid in another editor, git …)
  async function external(s) {
    if (s.name !== song || s.mtime === baseMtime) return showErrors();
    const r = await api(songUrl(s.name));
    if (!r.ok || s.name !== song) return;
    if (r.data.mtime === baseMtime) return showErrors();
    if (state.editorDirty) {
      showConflict(r.data);
    } else if (r.data.source !== baseSource) {
      baseSource = r.data.source;
      baseMtime = r.data.mtime;
      setDoc(baseSource);
    } else {
      baseMtime = r.data.mtime;
    }
    showErrors();
  }

  on("song:select", (s) => load(s));
  on("song:update", (s) => external(s));
  on("ws:song_changed", (m) => {
    const s = state.songs.get(m.name);
    if (s && m.name === song) external({ ...s, mtime: m.mtime });
  });
  on("score:note", ({ line, col }) => goto(line, col, true));
  on("code:goto", ({ line, col }) => goto(line, col || 0, false));
  // the code was hidden (display: none) when a note was clicked, so it could not scroll there
  const reveal = () => {
    if (!panel.classList.contains("show")) return;
    requestAnimationFrame(() => {
      view.requestMeasure();
      view.dispatch({ effects: EditorView.scrollIntoView(view.state.selection.main.head, { y: "center" }) });
    });
  };
  on("view", reveal);
  on("split", reveal);
  renderStatus();
}

/** Put the cursor at a LilyPond position (1-based line, 0-based char). */
function goto(line, col, mark) {
  if (!view || !line) return;
  const doc = view.state.doc;
  if (line > doc.lines) return;
  const l = doc.line(line);
  const from = Math.min(l.from + col, l.to);
  const to = mark ? Math.min(l.from + tokenEnd(l.text, col), l.to) : from;
  view.dispatch({
    selection: { anchor: from },
    effects: [flash.of(mark && to > from ? { from, to } : null), EditorView.scrollIntoView(from, { y: "center" })],
  });
  if (!mark) view.focus();
}

export const hasDraft = (name) => drafts.has(name);
