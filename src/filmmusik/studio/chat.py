"""Kommunikation: Chat mit Claude direkt im Studio (Claude Agent SDK).

Claude arbeitet hier genauso wie in Claude Desktop (lädt CLAUDE.md → AGENTS.md),
aber mit einer Kindersicherung:

- Werkzeuge: Read, Glob, Grep, Write, Edit und die Studio-Werkzeuge aus `actions.py`
  (render_song, save_take, song_history, song_diff, old_song_version, check_setup).
- **Keine Shell.** Die Studio-Werkzeuge starten genau ein Programm mit einer Argumentliste,
  die wir selbst bauen; es gibt keinen Befehlstext, den man prüfen müsste.
- Lesen nur im Repo, Schreiben nur Songs (`songs/<name>.ly`, `songs/<film>/<name>.ly`) ohne
  Scheme-Code (`lysafe`) und Filmmappen (`songs/<film>/film.md`, Text mit Größengrenze).

Die Prüfung läuft doppelt: ein PreToolUse-Hook lehnt alles andere ab (greift auch,
wenn eine Einstellung ein Werkzeug automatisch erlauben würde), und `can_use_tool`
erlaubt nur, was die Prüfung besteht. Rückfragen an das Kind gibt es nicht.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import time
from collections.abc import Container
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    CLINotFoundError,
    HookMatcher,
    PermissionResultAllow,
    PermissionResultDeny,
    RateLimitEvent,
    ResultMessage,
    StreamEvent,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    create_sdk_mcp_server,
    tool,
)

from .. import lysafe
from ..tools import (FILM_NOTES, FILM_NOTES_MAX, FILM_RE, NAME_RE, ROOT, SONGS, film_info, film_of, films,
                     read_film_notes, song_id)
from . import actions, library, limits
from .engrave import STUDIO, read_json, write_json

HISTORY = STUDIO / "chat.json"
MAX_HISTORY = 200
FILM_BRIEF_MAX = 6000  # characters of film.md in every message about a film (the file may hold 20 kB)
TOOLS = ["Read", "Glob", "Grep", "Write", "Edit"]  # built-in tools; no Bash: the studio tools below instead
SERVER = "studio"
STUDIO_PREFIX = f"mcp__{SERVER}__"

STUDIO_HINWEIS = """
# Du sprichst über das Klangbrücke-Studio

Das Kind sitzt vor dem Studio (Browser-Oberfläche) und schreibt dir im Chatfenster.
Das Studio zeigt alles live: Sobald du eine `songs/<name>.ly` speicherst, setzt es die
Noten neu, zeigt Partitur, Spuren und Mischpult und spielt die Vorschau ab. Deshalb:

- **Jede Nachricht auf Deutsch**, auch kurze Zwischenbemerkungen („Ich ändere jetzt das Tempo.“).
- **Hier gibt es keine Shell und keine Befehle.** Statt `uv run …` und `git …` nimmst du die
  Studio-Werkzeuge (genau mit diesen Namen):
  - `mcp__studio__render_song` (song): macht MP3 und Noten-PDF, wie `uv run render <name>`.
  - `mcp__studio__save_take` (song, message): sichert den Song im Verlauf (die Werkstatt, sie
    bleibt auf diesem Computer).
  - `mcp__studio__song_history` (song, count), `mcp__studio__song_diff` (song, revision),
    `mcp__studio__old_song_version` (song, revision): frühere Versionen ansehen, z. B. für
    „die Version von gestern“.
  - `mcp__studio__check_setup`: wie `uv run check`. Das Studio hat das schon erledigt (Systemstatus unten).
- Songs liest du mit Read und änderst sie mit Edit (neue mit Write), nur `songs/<name>.ly` oder,
  wenn der Song zu einem Film gehört, `songs/<film>/<name>.ly`. Die Filmmappe
  `songs/<film>/film.md` darfst du auch schreiben (siehe „Filme“ in AGENTS.md).
- Bei den Studio-Werkzeugen heißt ein Song im Film `<film>/<name>`, z. B. `nachtwald/01-vorspann`.
- Filme legt das Kind meist selbst mit dem Knopf „+ Neuer Film“ an: Das Studio macht dann den Ordner
  und die `film.md` mit dem, was das Kind eingetragen hat. Tippt es stattdessen „Neuer Film: …“,
  legst du Ordner und `film.md` nach der Vorlage in AGENTS.md an; dann das erste Stück.
  Steht in [Studio: …] ein Film, kommt ein neues Stück in dessen Ordner, nummeriert nach den
  Stücken, die schon da sind.
- Gehört die Nachricht zu einem Film, steht seine Filmmappe direkt unter der Zeile [Studio: …]
  (zwischen „--- Filmmappe …“ und „--- Ende Filmmappe ---“). Halte dich an „Klang für alle Stücke“,
  damit alle Stücke des Films zusammenpassen. Steht dort „noch offen“, legst du es beim ersten
  Stück selbst fest und trägst es in die `film.md` ein (Read, dann Edit).
- Die Filmmappe auszufüllen ist für das Kind **freiwillig**. Eine leere oder halbleere Mappe ist in
  Ordnung: Frag nicht extra nach Titel, Handlung oder Stimmung. Erzählt das Kind von selbst etwas
  über den Film, ergänzt du die Mappe.
- Ablauf für „schneller“: Edit an der Zeile `\\tempo … 4 = 96`, dann `mcp__studio__render_song`, dann
  `mcp__studio__save_take`.
- Die fertige MP3 holt sich das Kind im Studio mit dem Knopf „MP3 herunterladen“ oben bei der
  Partitur. Sag das statt eines Ordnerpfads (den nennst du nur, wenn das Kind danach fragt).
  Statt „öffne den Ordner“ sag z. B. „Schau ins Studio, da siehst und hörst du es schon.“
- Jede Nachricht beginnt mit einer Zeile [Studio: …]. Sie sagt dir, welcher Song gerade offen
  ist und worauf das Kind geklickt hat (Takt, Instrument, Zeile). Nutze das.
- Wird etwas abgelehnt, steht im Grund, was stattdessen geht; probier es nicht auf anderem Weg.
- Antworte kurz (3–6 Sätze), ohne Überschriften, Tabellen oder Code-Blöcke. **Fett** ist ok.
""".strip()

FRIENDLY_ERRORS = {
    "authentication_failed": "Claude ist hier noch nicht angemeldet. Dafür brauchst du kurz einen "
    "Erwachsenen: einmal „claude“ im Terminal starten und anmelden.",
    "billing_error": "Das Claude-Konto hat gerade kein Guthaben. Frag bitte einen Erwachsenen.",
    "rate_limit": "Claude braucht eine kurze Pause. Versuch es in ein paar Minuten nochmal.",
}
OFFLINE = "Die Kommunikation ist gerade nicht verfügbar. Das Studio funktioniert trotzdem."


def film_brief(film: str) -> str | None:
    """The film's film.md for the prompt, so Claude has it with every message about the film."""
    text = read_film_notes(film) if isinstance(film, str) and FILM_RE.match(film) else None
    if text is None or not text.strip():
        return None
    text = text.strip()
    if len(text) > FILM_BRIEF_MAX:
        text = text[:FILM_BRIEF_MAX].rstrip() + "\n… (gekürzt, die ganze Datei liest du mit Read)"
    return (f"--- Filmmappe songs/{film}/film.md (gilt für alle Stücke dieses Films) ---\n"
            f"{text}\n--- Ende Filmmappe ---")


# --- Kindersicherung ---------------------------------------------------------------

def _inside(path: str | None, base: Path) -> Path | None:
    if not path:
        return None
    p = Path(path)
    p = (p if p.is_absolute() else ROOT / p).resolve()
    try:
        p.relative_to(base.resolve())
    except ValueError:
        return None
    return p


PRIVATE = (".git", ".werkstatt")


def _private(p: Path) -> bool:
    """Inside the repo, but not for the chat: git's own folder (config may hold a token) and the
    werkstatt's (the songs' history: song_history and old_song_version read it)."""
    return any(part.casefold() in PRIVATE for part in p.relative_to(ROOT.resolve()).parts)  # .GIT on macOS too


def _in_film(p: Path) -> bool:
    """p sits directly in a film folder songs/<film>/ (resolved, so a linked folder never is)."""
    return p.parent.parent == SONGS.resolve() and bool(FILM_RE.match(p.parent.name))


def _song_file(path: str | None) -> Path | None:
    """songs/<name>.ly or songs/<film>/<name>.ly; the film folder may not exist yet."""
    p = _inside(path, SONGS)
    if p and p.suffix == ".ly" and NAME_RE.match(p.stem) and (p.parent == SONGS.resolve() or _in_film(p)):
        return p
    return None


def _notes_file(path: str | None) -> Path | None:
    """songs/<film>/film.md, the film's description (plain text for Claude and the song list)."""
    p = _inside(path, SONGS)
    return p if p and p.name == FILM_NOTES and _in_film(p) else None


def _name_clash(p: Path) -> str | None:
    """A film and a loose song with the same name would make `render <name>` ambiguous."""
    songs = SONGS.resolve()
    if p.parent == songs and (songs / p.stem).is_dir():
        return f"„{p.stem}“ ist schon ein Film (Ordner songs/{p.stem}/). Nimm einen anderen Songnamen."
    if p.parent != songs and not p.parent.exists() and (songs / f"{p.parent.name}.ly").exists():
        return (f"„{p.parent.name}“ heißt schon ein Song (songs/{p.parent.name}.ly). "
                "Nimm für den Film einen anderen Namen.")
    return None


def _notes_content_problem(name: str, data: dict[str, Any]) -> str | None:
    path = _notes_file(data.get("file_path"))
    whole = _edited_text(name, data, path) if path else None
    if whole is None:
        if name != "Write" and path and path.exists():
            return ("Der zu ersetzende Text steht so nicht in der Datei. Lies die Datei neu (Read) und "
                    "nimm den Text genau so, wie er dort steht.")
        return None
    if "\x00" in whole or len(whole.encode("utf-8")) > FILM_NOTES_MAX:
        return f"Die Filmmappe ist zu lang (höchstens {FILM_NOTES_MAX // 1000} kB Text). Fass dich kürzer."
    return None


# file patterns for Glob/Grep: an allowlist of plain forms (songs/*.ly, **/*.md, *.ly, AGENTS.md).
# ripgrep lets a later positive glob override its own !.git, and `*`, `**` or {…} can match
# dot folders; these forms cannot reach .git, leave the repo or name an absolute path.
_SAFE_GLOB = re.compile(r"(?:[A-Za-z0-9_-][A-Za-z0-9_.-]*/)*(?:\*\*/)?[A-Za-z0-9_-]*\*?[A-Za-z0-9_-]*\.[A-Za-z0-9]+")


def _pattern_ok(pattern: Any) -> bool:
    if pattern is None:
        return True
    s = str(pattern)
    return bool(_SAFE_GLOB.fullmatch(s)) and ".." not in s.split("/")


def _edited_text(name: str, data: dict[str, Any], path: Path) -> str | None:
    """The whole file as it would be after this Write/Edit/MultiEdit, or None if unknown.

    The check needs the whole file: a fragment like `Sekunden"` (end of a title) looks like
    an unclosed string on its own, and fragments could also be combined into code."""
    if name == "Write":
        return str(data.get("content") or "")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    edits = [data] if name == "Edit" else [e for e in data.get("edits") or [] if isinstance(e, dict)]
    for e in edits:
        old, new = str(e.get("old_string") or ""), str(e.get("new_string") or "")
        if not old or old not in text:
            return None  # the tool itself will fail; check what we can
        text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
    return text


def _ly_content_problem(name: str, data: dict[str, Any]) -> str | None:
    """Early feedback for Claude; render/engrave check the whole file again anyway."""
    path = _song_file(data.get("file_path"))
    whole = _edited_text(name, data, path) if path else None
    if whole is None and name != "Write" and path and path.exists():
        # the fragment alone proves nothing (it may close a string the file opened)
        return ("Der zu ersetzende Text steht so nicht in der Datei. Lies die Datei neu (Read) und "
                "nimm den Text genau so, wie er dort steht.")
    if whole is not None:
        texts = [whole]
    elif name == "Edit":
        texts = [data.get("new_string")]
    else:
        texts = [e.get("new_string") for e in data.get("edits") or [] if isinstance(e, dict)]
    for text in texts:
        try:
            lysafe.check_source(str(text or ""))
        except lysafe.UnsafeLy as e:
            where = f"Zeile {e.line}: " if whole is not None else ""
            return (f"Das ist in Songs aus Sicherheitsgründen nicht erlaubt ({where}{e.what}). "
                    "Schreib die Musik ohne das, und versuch es nicht auf anderem Weg.")
    return None


DENY_MARK = "[Studio-Sperre]"


def check_tool(name: str, data: dict[str, Any]) -> str | None:
    """None = erlaubt, sonst der Grund (für Claude), beginnend mit DENY_MARK."""
    reason = _check_tool(name, data)
    return None if reason is None else f"{DENY_MARK} {reason}"


def chip_status(tool_use_id: str, is_error: bool | None, text: str, blocked: Container[str]) -> str:
    """Status of a tool chip: blocked only if *our* check refused it, never because the
    output happens to contain words like "nicht erlaubt" (docs/studio.md does)."""
    if tool_use_id in blocked or (is_error and DENY_MARK in text):
        return "blocked"
    return "error" if is_error else "ok"


def _check_tool(name: str, data: dict[str, Any]) -> str | None:
    if name in ("Read",):
        p = _inside(data.get("file_path"), ROOT)
        if p and _private(p):
            return "Die Git-Ordner liest du im Studio nicht; für den Verlauf gibt es song_history."
        return None if p else "Im Studio darfst du nur Dateien im Repo lesen."
    if name in ("Glob", "Grep"):
        path = data.get("path")
        globs = [data.get("pattern")] if name == "Glob" else [data.get("glob")]
        inside = None if path is None else _inside(path, ROOT)
        if not all(_pattern_ok(g) for g in globs):
            return ("Suchmuster im Studio nur in einfacher Form: *.ly, songs/*.ly, songs/**/*.ly, "
                    "**/*.md oder ein Dateiname.")
        ok = path is None or (inside and not _private(inside))
        return None if ok else "Im Studio darfst du nur im Repo suchen (nicht in den Git-Ordnern)."
    if name in ("Write", "Edit", "MultiEdit"):
        if _notes_file(data.get("file_path")):
            return _notes_content_problem(name, data)
        p = _song_file(data.get("file_path"))
        if not p:
            return ("Im Studio darfst du nur Songs schreiben: songs/<name>.ly oder songs/<film>/<name>.ly, "
                    "dazu die Filmmappe songs/<film>/film.md (Namen klein, ohne Umlaute und Leerzeichen).")
        return _name_clash(p) or _ly_content_problem(name, data)
    if name.startswith(STUDIO_PREFIX):
        action = name[len(STUDIO_PREFIX):]
        if action not in actions.ACTIONS:
            return f"Das Studio-Werkzeug {action} gibt es nicht."
        return actions.problem(action, data)
    if name == "Bash":
        return ("Im Studio gibt es keine Befehle. Nimm die Studio-Werkzeuge: "
                + ", ".join(STUDIO_PREFIX + n for n in actions.ACTIONS)
                + ". Songs liest du mit Read und änderst sie mit Edit.")
    return f"Das Werkzeug {name} ist im Studio nicht verfügbar."


# --- Status-Chips für die Oberfläche ---------------------------------------------------

def tool_chip(name: str, data: dict[str, Any]) -> dict[str, str]:
    def song_of(path: str | None) -> str:
        if not path:
            return ""
        p = Path(path)
        return (song_id(p if p.is_absolute() else ROOT / p)).upper()

    def film_of_notes(path: str | None) -> str:
        return Path(path).parent.name.upper() if path else ""

    notes = str(data.get("file_path", "")).endswith(FILM_NOTES)
    if name in ("Write", "Edit", "MultiEdit"):
        if notes:
            return {"label": "Filmmappe schreiben", "detail": film_of_notes(data.get("file_path")), "kind": "write"}
        return {"label": "Noten schreiben", "detail": song_of(data.get("file_path")), "kind": "write"}
    if name == "Read":
        p = str(data.get("file_path", ""))
        if notes:
            return {"label": "Liest Filmmappe", "detail": film_of_notes(p), "kind": "read"}
        if p.endswith(".ly"):
            return {"label": "Liest Noten", "detail": song_of(p), "kind": "read"}
        return {"label": "Liest Anleitung" if p.endswith(".md") else "Liest Datei", "detail": Path(p).name, "kind": "read"}
    if name in ("Glob", "Grep"):
        return {"label": "Sucht", "detail": str(data.get("pattern", ""))[:40], "kind": "read"}
    if name.startswith(STUDIO_PREFIX):
        action = name[len(STUDIO_PREFIX):]
        song = str(data.get("song") or "").upper()
        label, kind = {
            "render_song": ("Master erstellen", "render"),
            "save_take": ("Take sichern", "save"),
            "check_setup": ("Systemcheck", "read"),
        }.get(action, ("Logbuch lesen", "read"))
        return {"label": label, "detail": song, "kind": kind}
    return {"label": name, "detail": "", "kind": "run"}


def tool_input(name: str, data: dict[str, Any]) -> str:
    """A short, readable version of the tool input (history and Technik view)."""
    def rel_path(p: Any) -> str:
        try:
            return str(Path(str(p)).resolve().relative_to(ROOT.resolve()))
        except (ValueError, OSError):
            return str(p)

    if name.startswith(STUDIO_PREFIX):
        args = ", ".join(f"{k}={v}" for k, v in data.items() if v not in (None, ""))
        text = f"{name[len(STUDIO_PREFIX):]}({args})"
    elif name == "Edit":
        text = f"{rel_path(data.get('file_path'))}: {data.get('old_string', '')!s} → {data.get('new_string', '')!s}"
    elif name == "MultiEdit":
        text = f"{rel_path(data.get('file_path'))}: {len(data.get('edits') or [])} Änderungen"
    elif name == "Write":
        text = f"{rel_path(data.get('file_path'))} ({len(str(data.get('content') or ''))} Zeichen)"
    elif name == "Read":
        text = rel_path(data.get("file_path"))
    else:
        text = " ".join(f"{k}={v}" for k, v in data.items() if isinstance(v, (str, int)))
    return " ".join(text.split())[:300]


# --- Studio-Werkzeuge (statt Shell) ---------------------------------------------------

def _schema(props: dict[str, dict[str, Any]], required: list[str]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


SONG = {"type": "string", "description": ("Songname ohne Endung, z. B. band (Datei songs/band.ly); "
                                          "im Film mit Film davor, z. B. nachtwald/01-vorspann")}
REVISION = {"type": "string", "description": "HEAD, HEAD~2 oder eine Commit-Nummer aus song_history"}
TOOL_SPECS = {
    "render_song": ("Macht aus songs/<song>.ly die fertige MP3 und das Noten-PDF (wie uv run render).",
                    _schema({"song": SONG, "lufs": {"type": "number", "description": "Lautheit, Standard -16"}},
                            ["song"])),
    "save_take": (("Sichert songs/<song>.ly im Verlauf der Werkstatt (nur diese Datei; bei einem Song "
                   "im Film auch dessen film.md). Der Verlauf bleibt auf diesem Computer."),
                  _schema({"song": SONG, "message": {"type": "string", "description": "<song>: was sich geändert hat"}},
                          ["song", "message"])),
    "song_history": ("Zeigt die gesicherten Versionen eines Songs (oder aller Songs ohne song).",
                     _schema({"song": SONG, "count": {"type": "integer", "description": "wie viele, 1–50"}}, [])),
    "song_diff": (("Zeigt, was sich an einem Song geändert hat: ohne revision die ungesicherten Änderungen, "
                   "mit revision den Unterschied zu dieser Version."),
                  _schema({"song": SONG, "revision": REVISION}, ["song"])),
    "old_song_version": ("Zeigt den Song, wie er in einer früheren Version war.",
                         _schema({"song": SONG, "revision": REVISION}, ["song", "revision"])),
    "check_setup": ("Prüft die Einrichtung (wie uv run check --no-download).", _schema({}, [])),
}


def studio_server() -> Any:
    """The studio tools as an in-process MCP server for the Agent SDK."""
    def make(action: str, description: str, schema: dict[str, Any]) -> Any:
        @tool(action, description, schema)
        async def run(args: dict[str, Any]) -> dict[str, Any]:
            ok, text = await asyncio.to_thread(actions.run, action, args or {})
            result: dict[str, Any] = {"content": [{"type": "text", "text": text or ("fertig" if ok else "Fehler")}]}
            if not ok:
                result["is_error"] = True
            return result
        return run

    return create_sdk_mcp_server(SERVER, tools=[make(a, d, sch) for a, (d, sch) in TOOL_SPECS.items()])


# --- Gespräch ------------------------------------------------------------------------


# Opus until a blind test shows whether Sonnet composes as well (Sonnet uses far less of the
# plan's limits or the API budget). STUDIO_MODEL=sonnet etc. overrides it.
DEFAULT_MODEL = "opus"


def model() -> str:
    return os.environ.get("STUDIO_MODEL") or DEFAULT_MODEL


class Chat:
    def __init__(self, studio: Any) -> None:
        self.studio = studio
        self.hub = studio.hub
        saved = read_json(HISTORY) or {}
        self.session_id: str | None = saved.get("session_id")
        self.history: list[dict[str, Any]] = saved.get("history", [])[-MAX_HISTORY:]
        self.client: ClaudeSDKClient | None = None
        self.task: asyncio.Task | None = None
        self.busy = False
        self.offline_reason: str | None = None
        self.last_cost: float | None = None
        self.limits: dict[str, Any] = limits.clean(saved.get("limits"))  # Claude-Abo: 5 h / week used
        self.model_name: str | None = saved.get("model_name")    # what the CLI really uses, e.g. claude-opus-5-5
        self.key_source: str | None = saved.get("key_source")    # "none" = Abo login, else an API key (shown)
        self.live_key: str | None = None   # the same, but reported by the CLI in this run (decides)
        self.stop_requested = False        # STOPP before the request went out (e.g. while reconnecting)
        self.probed_at = 0.0  # last fresh connection made only to get a new usage report
        if self._api_key():
            self.limits = {}  # an API key has no Abo windows; old ones must not lock the chat
        self.blocked_ids: dict[str, str] = {}  # tool_use_id -> reason, for calls our check refused

    def _api_key(self) -> bool:
        """The chat pays with an API key (it has precedence over the Abo login): no windows."""
        return bool(os.environ.get("ANTHROPIC_API_KEY")) or self.live_key not in (None, "none")

    def _pause(self) -> dict[str, Any] | None:
        return None if self._api_key() else limits.pause(self.limits, limits.reserve(), time.time())

    # -- state ------------------------------------------------------------------------
    def state(self) -> dict[str, Any]:
        return {
            "available": True,
            "busy": self.busy,
            "offline": self.offline_reason,
            "history": self.history[-80:],
            "model": model(),
            "model_name": self.model_name,
            "key_source": self.key_source,
            "api_key": self._api_key(),
            "limits": self.limits,
            "reserve": limits.reserve(),
            "paused": self._pause(),
        }

    def _publish_state(self) -> None:
        self.hub.publish({"type": "chat_state", "chat": self.state()})

    def _save(self) -> None:
        write_json(HISTORY, {"session_id": self.session_id, "history": self.history[-MAX_HISTORY:],
                             "limits": self.limits, "model_name": self.model_name, "key_source": self.key_source})

    def _add(self, entry: dict[str, Any]) -> dict[str, Any]:
        entry.setdefault("id", f"m{time.time_ns()}")
        entry.setdefault("ts", time.time())
        self.history.append(entry)
        self._save()
        return entry

    # -- SDK client ------------------------------------------------------------------------
    def _options(self, resume: str | None) -> ClaudeAgentOptions:
        status = ", ".join(f"{v['label']} {'ok' if v['ok'] else 'FEHLT'}" for v in self.studio.status.values()
                           if not v.get("optional"))
        ids = [song_id(p) for p in library.all_songs()]
        songs = ", ".join(i for i in ids if "/" not in i) or "keine"
        film_lines = "".join(
            f"\nFilm {f['name']} („{f['title']}“{', mit film.md' if f['notes'] else ''}): "
            + (", ".join(i.split("/", 1)[1] for i in ids if film_of(i) == f["name"]) or "noch keine Stücke")
            for f in films())
        append = (f"{STUDIO_HINWEIS}\n\nSystemstatus: {status or 'unbekannt'}.\n"
                  f"Einzelstücke: {songs}.{film_lines or chr(10) + 'Filme: noch keine.'}")

        async def gate_hook(data: Any, tool_use_id: str | None, context: Any) -> dict[str, Any]:
            reason = check_tool(data.get("tool_name", ""), data.get("tool_input", {}) or {})
            if reason is None:
                return {}
            if tool_use_id:
                self.blocked_ids[tool_use_id] = reason
            return {"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }}

        async def can_use_tool(name: str, data: dict[str, Any], context: Any):
            reason = check_tool(name, data)
            if reason is None:
                return PermissionResultAllow()
            return PermissionResultDeny(message=reason)

        return ClaudeAgentOptions(
            cwd=str(ROOT),
            tools=TOOLS,
            mcp_servers={SERVER: studio_server()},
            strict_mcp_config=True,  # only our tools, no MCP servers from settings files
            disallowed_tools=["Bash", "WebFetch", "WebSearch", "NotebookEdit", "Task", "Agent"],
            permission_mode="default",
            setting_sources=["project"],
            system_prompt={"type": "preset", "preset": "claude_code", "append": append},
            include_partial_messages=True,
            can_use_tool=can_use_tool,
            hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[gate_hook])]},
            resume=resume,
            model=model(),
            max_turns=40,
        )

    async def _connect(self) -> ClaudeSDKClient:
        if self.client:
            return self.client
        for resume in ([self.session_id, None] if self.session_id else [None]):
            client = ClaudeSDKClient(self._options(resume))
            try:
                await client.connect()
            except CLINotFoundError:
                self.offline_reason = OFFLINE
                raise
            except Exception:
                with contextlib.suppress(Exception):
                    await client.disconnect()
                if resume:
                    self.session_id = None  # old session gone: start fresh
                    continue
                raise
            self.client = client
            return client
        raise RuntimeError("keine Verbindung")

    async def _refresh(self) -> None:
        """A second connection to the same session, then switch: the CLI reports the Abo usage
        only after a session's first request. If that fails, the old connection simply stays
        (never a fresh session: Claude would forget the conversation)."""
        self.probed_at = time.time()
        new = ClaudeSDKClient(self._options(self.session_id))
        try:
            await new.connect()
        except Exception:  # noqa: BLE001 - keep working with the old connection
            with contextlib.suppress(Exception):
                await new.disconnect()
            return
        old, self.client = self.client, new
        if old:
            with contextlib.suppress(Exception):
                await old.disconnect()

    async def _drop_client(self) -> None:
        client, self.client = self.client, None
        if client:
            with contextlib.suppress(Exception):
                await client.disconnect()

    # -- one turn --------------------------------------------------------------------------
    async def _turn(self, prompt: str) -> None:
        self.busy = True
        self.stop_requested = False
        self._publish_state()
        chips: dict[str, dict[str, Any]] = {}
        streaming = False
        ok = True
        try:
            # the CLI reports the Abo usage only after a session's first request (and on changes):
            # a fresh connection to the same session brings a fresh number (at most every STALE)
            now = time.time()
            if (self.client and self.session_id and not self._api_key() and self.limits.get("windows")
                    and now - (self.limits.get("at") or 0) > limits.STALE and now - self.probed_at > limits.STALE):
                await self._refresh()
            client = await self._connect()
            if self.stop_requested:  # STOPP came while connecting: nothing was sent yet
                self.hub.publish({"type": "chat_done", "ok": False})
                return
            await client.query(prompt)
            async for msg in client.receive_response():
                if isinstance(msg, StreamEvent):
                    ev = msg.event
                    if ev.get("type") == "content_block_delta" and ev.get("delta", {}).get("type") == "text_delta":
                        streaming = True
                        self.hub.publish({"type": "chat_delta", "text": ev["delta"]["text"]})
                elif isinstance(msg, AssistantMessage):
                    if msg.parent_tool_use_id:
                        continue
                    if msg.error:
                        ok = False
                        text = FRIENDLY_ERRORS.get(msg.error, "Die Verbindung zu Claude hat nicht geklappt.")
                        if msg.error == "authentication_failed":
                            self.offline_reason = text
                        entry = self._add({"role": "error", "text": text})
                        self.hub.publish({"type": "chat_message", "entry": entry})
                        continue
                    for block in msg.content:
                        if isinstance(block, TextBlock) and block.text.strip():
                            entry = self._add({"role": "assistant", "text": block.text})
                            self.hub.publish({"type": "chat_message", "entry": entry, "replaces_stream": streaming})
                            streaming = False
                        elif isinstance(block, ToolUseBlock):
                            chip = {"role": "tool", "tool_id": block.id, "status": "run", "tool": block.name,
                                    "input": tool_input(block.name, block.input), **tool_chip(block.name, block.input)}
                            chips[block.id] = self._add(chip)
                            self.hub.publish({"type": "chat_tool", "entry": chips[block.id]})
                            streaming = False
                elif isinstance(msg, UserMessage) and isinstance(msg.content, list):
                    for block in msg.content:
                        if isinstance(block, ToolResultBlock) and block.tool_use_id in chips:
                            chip = chips[block.tool_use_id]
                            text = block.content if isinstance(block.content, str) else str(block.content or "")
                            chip["status"] = chip_status(block.tool_use_id, block.is_error, text, self.blocked_ids)
                            reason = self.blocked_ids.pop(block.tool_use_id, None)
                            if chip["status"] == "blocked":
                                chip["reason"] = (reason or text).replace(DENY_MARK, "").strip()[:400]
                            elif chip["status"] == "error":
                                chip["reason"] = text.strip()[-400:]
                            self._save()
                            self.hub.publish({"type": "chat_tool", "entry": chip})
                elif isinstance(msg, RateLimitEvent) and not self._api_key():
                    self.limits = limits.merge(self.limits, limits.from_event(msg.rate_limit_info.raw, time.time()))
                    self._save()
                    self._publish_state()
                elif isinstance(msg, SystemMessage):
                    data = msg.data or {}
                    if data.get("session_id"):
                        self.session_id = data["session_id"]
                    if msg.subtype == "init":
                        self.model_name = data.get("model") or self.model_name
                        self.live_key = data.get("apiKeySource") or self.live_key
                        self.key_source = self.live_key or self.key_source
                        if self._api_key():
                            self.limits = {}
                elif isinstance(msg, ResultMessage):
                    self.session_id = msg.session_id or self.session_id
                    self.last_cost = msg.total_cost_usd
                    if msg.is_error and ok and msg.subtype != "success":
                        ok = False
                    self.hub.publish({
                        "type": "chat_done",
                        "ok": ok and not msg.is_error,
                        "seconds": round(msg.duration_ms / 1000, 1),
                        "cost": msg.total_cost_usd,
                        "turns": msg.num_turns,
                    })
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - shown to the user as a friendly line
            ok = False
            await self._drop_client()
            text = self.offline_reason or "Die Verbindung zu Claude ist abgebrochen. Versuch es nochmal."
            entry = self._add({"role": "error", "text": text, "detail": f"{type(exc).__name__}: {exc}"[:400]})
            self.hub.publish({"type": "chat_message", "entry": entry})
            self.hub.publish({"type": "chat_done", "ok": False})
        finally:
            for chip in chips.values():
                if chip["status"] == "run":
                    chip["status"] = "ok" if ok else "error"
                    self.hub.publish({"type": "chat_tool", "entry": chip})
            self.busy = False
            self._save()
            self._publish_state()

    # -- messages from the browser ------------------------------------------------------------
    async def handle(self, msg: dict[str, Any]) -> None:
        kind = msg.get("type")
        if kind == "chat.send":
            text = str(msg.get("text", "")).strip()[:4000]
            if not text:
                return
            if self.busy:
                self.hub.publish({"type": "chat_error", "message": "Moment, Claude arbeitet noch. Du kannst STOPP drücken."})
                return
            context = msg.get("context") or {}
            entry = self._add({"role": "user", "text": text, "context": context.get("label")})
            self.hub.publish({"type": "chat_message", "entry": entry})
            if p := self._pause():
                entry = self._add({"role": "error", "text": limits.pause_text(p, time.time())})
                self.hub.publish({"type": "chat_message", "entry": entry})
                self._publish_state()
                return
            self.offline_reason = None  # try again; set again if it fails
            self.task = asyncio.create_task(self._turn(self._prompt(text, context)))
        elif kind == "chat.stop":
            if self.busy:
                self.stop_requested = True
                with contextlib.suppress(Exception):
                    if self.client:
                        await self.client.interrupt()
                entry = self._add({"role": "status", "text": "Gestoppt."})
                self.hub.publish({"type": "chat_message", "entry": entry})
        elif kind == "chat.reset":
            if self.task and not self.task.done():
                self.task.cancel()
            await self._drop_client()
            self.session_id = None
            self.history = []
            self.busy = False
            self.offline_reason = None
            self._save()
            self._publish_state()

    def _prompt(self, text: str, context: dict[str, Any]) -> str:
        song, film = context.get("song"), context.get("film")
        parts = []
        about = None  # the film this message is about: its film.md travels with it
        if isinstance(song, str) and library.ID_RE.match(song):
            info = film_info(film_of(song)) if film_of(song) else None
            if info:
                about = info["name"]
                notes = "Filmmappe steht unten" if info["notes"] else "noch ohne film.md"
                parts.append(f"Song „{song}“ (songs/{song}.ly) aus dem Film „{info['title']}“ ist im "
                             f"Studio offen ({notes}: songs/{info['name']}/film.md)")
            else:
                parts.append(f"Song „{song}“ (songs/{song}.ly) ist im Studio offen")
        elif isinstance(film, str) and FILM_RE.match(film):
            info = film_info(film)
            about = film
            notes = "Filmmappe steht unten" if info["notes"] else "noch ohne film.md"
            parts.append(f"Film „{info['title']}“ gewählt: neue Stücke kommen nach songs/{film}/ "
                         f"({notes}: songs/{film}/film.md)")
        if context.get("label"):
            parts.append(f"angeklickt: {context['label']}")
        if context.get("mix"):
            parts.append(f"Mischpult: {context['mix']}")
        head = f"[Studio: {'; '.join(parts)}]" if parts else "[Studio: kein Song offen]"
        brief = film_brief(about) if about else None
        return f"{head}\n{brief}\n\n{text}" if brief else f"{head}\n{text}"

    async def close(self) -> None:
        if self.task and not self.task.done():
            self.task.cancel()
        await self._drop_client()


def attach(studio: Any) -> None:
    """Hängt den Chat an das Studio (der Server ruft das beim Start auf)."""
    studio.chat = Chat(studio)
