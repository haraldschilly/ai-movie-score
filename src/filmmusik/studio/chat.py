"""Kommunikation: Chat mit Claude direkt im Studio (Claude Agent SDK).

Claude arbeitet hier genauso wie in Claude Desktop (lädt CLAUDE.md → AGENTS.md),
aber mit einer Kindersicherung:

- Werkzeuge: nur Read, Glob, Grep, Write, Edit, Bash.
- Lesen nur im Repo, Schreiben nur `songs/<name>.ly`.
- Bash nur `uv run render …`, `uv run check …`, `git add songs/…`,
  `git commit -m …`, `git log|status|diff|show …` (mit `&&` verkettbar, keine
  Pipes, Umleitungen oder Ersetzungen).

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
from pathlib import Path
from collections.abc import Container
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    CLINotFoundError,
    HookMatcher,
    PermissionResultAllow,
    PermissionResultDeny,
    ResultMessage,
    StreamEvent,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

from .. import lysafe
from ..tools import ROOT, SONGS
from . import library
from .engrave import STUDIO, read_json, write_json

HISTORY = STUDIO / "chat.json"
MAX_HISTORY = 200
TOOLS = ["Read", "Glob", "Grep", "Write", "Edit", "Bash"]

STUDIO_HINWEIS = """
# Du sprichst über das Klangbrücke-Studio

Das Kind sitzt vor dem Studio (Browser-Oberfläche) und schreibt dir im Chatfenster.
Das Studio zeigt alles live: Sobald du eine `songs/<name>.ly` speicherst, setzt es die
Noten neu, zeigt Partitur, Spuren und Mischpult und spielt die Vorschau ab. Deshalb:

- **Jede Nachricht auf Deutsch**, auch kurze Zwischenbemerkungen („Ich ändere jetzt das Tempo.“).
- `uv run check` hat das Studio schon erledigt (Systemstatus unten). Nur bei Problemen erneut.
- Songs liest du mit Read und änderst sie mit Edit (oder Write für einen neuen Song). Kein
  Python, sed, cat oder andere Programme.
- Danach: `uv run render <name>` **ohne** `--open` und ohne Zusätze wie `2>&1` oder `| tail`,
  dann committen. Beispiel für „schneller“: Edit an der Zeile `\\tempo … 4 = 96`, dann
  `uv run render <name> && git add songs/<name>.ly && git commit -m "<name>: schneller"`.
- Die fertige MP3 holt sich das Kind im Studio mit dem Knopf „MP3 herunterladen“ oben bei der
  Partitur. Sag das statt eines Ordnerpfads (den nennst du nur, wenn das Kind danach fragt).
  Statt „öffne den Ordner“ sag z. B. „Schau ins Studio, da siehst und hörst du es schon.“
- Jede Nachricht beginnt mit einer Zeile [Studio: …]. Sie sagt dir, welcher Song gerade offen
  ist und worauf das Kind geklickt hat (Takt, Instrument, Zeile). Nutze das.
- Erlaubt sind nur: Dateien im Repo lesen, `songs/*.ly` schreiben, und diese Befehle:
  `uv run render …`, `uv run check …`, `git add songs/…`, `git commit -m "…"`,
  `git log|status|diff|show …` (mit `&&` verkettbar). Wird etwas abgelehnt, steht im Grund,
  was stattdessen geht; probier es nicht auf anderem Weg.
- Antworte kurz (3–6 Sätze), ohne Überschriften, Tabellen oder Code-Blöcke. **Fett** ist ok.
""".strip()

FRIENDLY_ERRORS = {
    "authentication_failed": "Claude ist hier noch nicht angemeldet. Dafür brauchst du kurz einen "
    "Erwachsenen: einmal „claude“ im Terminal starten und anmelden.",
    "billing_error": "Das Claude-Konto hat gerade kein Guthaben. Frag bitte einen Erwachsenen.",
    "rate_limit": "Claude braucht eine kurze Pause. Versuch es in ein paar Minuten nochmal.",
}
OFFLINE = "Die Kommunikation ist gerade nicht verfügbar. Das Studio funktioniert trotzdem."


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


def _song_file(path: str | None) -> Path | None:
    p = _inside(path, SONGS)
    if p and p.parent == SONGS.resolve() and p.suffix == ".ly" and library.NAME_RE.match(p.stem):
        return p
    return None


_SAFE_ARG = re.compile(r"^[A-Za-z0-9_./*=:-]+$")
# a song for `uv run render`: name, songs/<name>.ly, or a glob without directories (besides songs/)
_SONG_GLOB = re.compile(r"^(songs/)?[A-Za-z0-9_*?-]*\*[A-Za-z0-9_*?-]*\.ly$")
_NUMBER = re.compile(r"^-?\d+(\.\d+)?$")
# options for git log/status/diff/show: an allowlist (git accepts abbreviated long options,
# and options like --no-index or --output reach outside the repo)
_GIT_READ_FLAG = re.compile(
    r"^(--|-p|-s|-b|--patch|--no-patch|--oneline|--stat|--shortstat|--name-only|--name-status|"
    r"--short|--branch|--graph|--all|--decorate|--no-color|--cached|--staged|--word-diff|"
    r"--reverse|--follow|-\d+|-n\d*|-U\d+|--max-count=\d+|"
    r"--(?:since|until|after|before|author|grep|format|pretty)=[^\s]*)$"
)


def _git_arg_ok(a: str) -> bool:
    """A revision (HEAD, main, abc123, HEAD:songs/x.ly) or a path inside the repo.

    git diff switches to --no-index on its own when a path lies outside the work tree,
    so `git diff /etc/hostname /dev/null` would print any file.
    """
    if not _SAFE_ARG.match(a):
        return False
    if ":" in a:  # <rev>:<path> reads from git's own objects
        return not a.startswith(("/", ".")) and ".." not in a.split(":", 1)[1].split("/")
    return _inside(a, ROOT) is not None


def _render_args_ok(args: list[str]) -> bool:
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--open":
            pass
        elif a == "--lufs" and i + 1 < len(args) and _NUMBER.match(args[i + 1]):
            i += 1
        elif a.startswith("--lufs=") and _NUMBER.match(a[7:]):
            pass
        elif a.startswith("-"):
            return False  # also --soundfont and abbreviations like --so
        elif not (library.NAME_RE.match(a) or _song_file(a) or _SONG_GLOB.match(a)):
            return False
        i += 1
    return True


def _pattern_ok(pattern: Any) -> bool:
    """Glob patterns must stay relative and inside the search folder."""
    if pattern is None:
        return True
    s = str(pattern).replace("\\", "/")
    for part in re.split(r"[{},]", s):  # braces: {/etc/*,x} must not sneak an absolute path in
        part = part.strip()
        if part.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", part) or ".." in part.split("/"):
            return False
    return True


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


def _shell_safe(cmd: str) -> bool:
    """No pipes, redirects, substitutions or extra commands; `&&` is fine.

    Quote-aware: inside '…' everything is literal, inside "…" only $ ` \\ are
    dangerous, so a commit message like "Tempo 96 -> 120" stays allowed.
    """
    quote = None
    i = 0
    while i < len(cmd):
        c = cmd[i]
        if c in "\n\r" and quote is None:  # inside quotes a newline is just text
            return False
        if quote == "'":
            if c == "'":
                quote = None
        elif quote == '"':
            if c == '"':
                quote = None
            elif c in "$`\\":
                return False
        elif c in "'\"":
            quote = c
        elif c == "&":
            if cmd[i : i + 2] != "&&":
                return False
            i += 1
        elif c in ";|<>`$\\(){}~#":  # # starts a bash comment: what follows would go unchecked
            return False
        i += 1
    return quote is None


_GLOB = set("*?[")


def _words(cmd: str) -> list[list[tuple[str, bool]]]:
    """Split a command that passed _shell_safe into commands (at &&) of (word, unquoted glob?).

    Our own splitter instead of shlex: shlex has other ideas about comments and quotes than
    bash, and every difference is a way around the check. After _shell_safe only plain words,
    '…', "…" (without $ ` \\), whitespace and && are left, which this reads exactly like bash."""
    parts: list[list[tuple[str, bool]]] = [[]]
    word: str | None = None
    glob = False
    quote = None

    def end() -> None:
        nonlocal word, glob
        if word is not None:
            parts[-1].append((word, glob))
        word, glob = None, False

    i = 0
    while i < len(cmd):
        c = cmd[i]
        if quote:
            if c == quote:
                quote = None
            else:
                word += c
        elif c in "'\"":
            quote = c
            word = word or ""
        elif c in " \t":
            end()
        elif c == "&":  # _shell_safe let only && through
            end()
            parts.append([])
            i += 1
        else:
            word = (word or "") + c
            glob = glob or c in _GLOB
        i += 1
    end()
    return parts


ALLOWED_COMMANDS = ("uv run render …, uv run check, git add songs/<name>.ly, git commit -m \"…\", "
                    "git log/status/diff/show (mit && verkettbar)")
# programs Claude tends to reach for; the reason then says what to use instead
_FILE_TOOLS = {"python", "python3", "sed", "awk", "cat", "head", "tail", "echo", "printf", "ls", "find",
               "grep", "rg", "perl", "tee", "cp", "mv", "rm", "touch", "mkdir"}


def _part_problem(argv: list[str]) -> str | None:
    """None if this one command (between &&) is allowed, else why not, for Claude."""
    if argv[:1] == ["cd"]:
        return None if len(argv) == 2 and _inside(argv[1], ROOT) else "cd nur in einen Ordner im Repo."
    if argv[:3] == ["uv", "run", "render"]:
        return None if _render_args_ok(argv[3:]) else (
            "uv run render nimmt hier nur Songs (band, songs/band.ly, songs/*.ly), --open und --lufs ZAHL.")
    if argv[:3] == ["uv", "run", "check"]:
        return None if all(a == "--no-download" for a in argv[3:]) else "uv run check nur ohne Optionen."
    if argv[:2] == ["git", "add"]:
        files = [a for a in argv[2:] if a != "--"]
        ok = bool(files) and all(
            _song_file(a) or (a.endswith(".ly") and "*" in a and _inside(a.replace("*", "x"), SONGS)) for a in files
        )
        return None if ok else "git add nur für Songs: git add songs/<name>.ly"
    if argv[:2] == ["git", "commit"]:
        rest = argv[2:]
        ok_flags = {"-m", "-q", "--quiet"}
        i = 0
        has_msg = False
        while i < len(rest):
            if rest[i] == "-m" and i + 1 < len(rest):
                has_msg = True
                i += 2
                continue
            if rest[i] not in ok_flags:
                return f"git commit nur mit -m \"Nachricht\" (nicht {rest[i][:20]})."
            i += 1
        return None if has_msg else "git commit braucht -m \"Nachricht\"."
    if argv[:2] in (["git", "log"], ["git", "status"], ["git", "diff"], ["git", "show"]):
        ok = all(_GIT_READ_FLAG.match(a) if a.startswith("-") else _git_arg_ok(a) for a in argv[2:])
        return None if ok else (f"git {argv[1]} nur mit Dateien und Versionen im Repo und einfachen Optionen "
                                "(--oneline, --stat, -n 5 …).")
    prog = Path(argv[0]).name
    if prog in _FILE_TOOLS or (argv[:2] == ["uv", "run"] and len(argv) > 2 and argv[2] in _FILE_TOOLS):
        return (f"„{prog}“ geht im Studio nicht. Songs liest du mit Read und änderst sie mit Edit "
                f"(neue mit Write). Erlaubte Befehle: {ALLOWED_COMMANDS}.")
    return f"„{' '.join(argv[:3])[:40]}“ ist im Studio nicht erlaubt. Erlaubt: {ALLOWED_COMMANDS}."


def bash_problem(command: str) -> str | None:
    """None if the command may run, else the reason (specific, so Claude knows the allowed way)."""
    command = command.strip()
    if not command:
        return "Leerer Befehl."
    for seg in re.split(r"&&|;|\n", command):  # python3 - <<EOF …: say what to use instead
        words = seg.split()
        if words and Path(words[0]).name in _FILE_TOOLS:
            return _part_problem(words)
    if not _shell_safe(command):
        return ("Im Studio gehen keine Pipes (|), Umleitungen (>, 2>&1), ;, # oder $(…). Befehle nur mit && "
                f"verketten. Erlaubt: {ALLOWED_COMMANDS}.")
    for words in _words(command):
        if not words:
            return "Zwischen && fehlt ein Befehl."
        argv = [w for w, _ in words]
        problem = _part_problem(argv)
        if problem:
            return problem
        # bash would expand * ? [ to file names; only song patterns may do that
        if any(g for _, g in words) and argv[:3] != ["uv", "run", "render"] and argv[:2] != ["git", "add"]:
            return "Platzhalter wie * gehen nur bei uv run render und git add (in Texten: in Anführungszeichen)."
    return None


def bash_allowed(command: str) -> bool:
    return bash_problem(command) is None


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
        return None if _inside(data.get("file_path"), ROOT) else "Im Studio darfst du nur Dateien im Repo lesen."
    if name in ("Glob", "Grep"):
        path = data.get("path")
        globs = [data.get("pattern")] if name == "Glob" else [data.get("glob")]
        ok = (path is None or _inside(path, ROOT)) and all(_pattern_ok(g) for g in globs)
        return None if ok else "Im Studio darfst du nur im Repo suchen."
    if name in ("Write", "Edit", "MultiEdit"):
        if not _song_file(data.get("file_path")):
            return "Im Studio darfst du nur Songs schreiben: songs/<name>.ly (klein, ohne Umlaute und Leerzeichen)."
        return _ly_content_problem(name, data)
    if name == "Bash":
        problem = bash_problem(str(data.get("command", "")))
        return None if problem is None else f"Dieser Befehl ist im Studio nicht erlaubt. {problem}"
    return f"Das Werkzeug {name} ist im Studio nicht verfügbar."


# --- Status-Chips für die Oberfläche ---------------------------------------------------

def tool_chip(name: str, data: dict[str, Any]) -> dict[str, str]:
    def song_of(path: str | None) -> str:
        return Path(path).stem.upper() if path else ""

    if name in ("Write", "Edit", "MultiEdit"):
        return {"label": "Noten schreiben", "detail": song_of(data.get("file_path")), "kind": "write"}
    if name == "Read":
        p = str(data.get("file_path", ""))
        if p.endswith(".ly"):
            return {"label": "Liest Noten", "detail": song_of(p), "kind": "read"}
        return {"label": "Liest Anleitung" if p.endswith(".md") else "Liest Datei", "detail": Path(p).name, "kind": "read"}
    if name in ("Glob", "Grep"):
        return {"label": "Sucht", "detail": str(data.get("pattern", ""))[:40], "kind": "read"}
    if name == "Bash":
        cmd = str(data.get("command", ""))
        labels, kind, detail = [], "read", ""
        for part in re.split(r"&&", cmd):
            part = part.strip()
            if part.startswith("uv run render"):
                m = re.search(r"uv run render\s+(?:songs/)?([A-Za-z0-9_-]+)", part)
                detail = detail or (m.group(1).upper() if m else "")
                labels.append("Master erstellen")
                kind = "render"
            elif part.startswith("git commit"):
                labels.append("Take sichern")
                kind = "render" if kind == "render" else "save"
            elif part.startswith("uv run check"):
                labels.append("Systemcheck")
            elif part.startswith("git add") or part.startswith("cd "):
                continue
            elif part.startswith("git"):
                labels.append("Logbuch lesen")
            else:
                labels.append("Befehl")
                detail = detail or part[:40]
                kind = "run"
        labels = list(dict.fromkeys(labels)) or ["Befehl"]
        return {"label": " + ".join(labels), "detail": detail, "kind": kind}
    return {"label": name, "detail": "", "kind": "run"}


def tool_input(name: str, data: dict[str, Any]) -> str:
    """A short, readable version of the tool input (history and Technik view)."""
    def rel_path(p: Any) -> str:
        try:
            return str(Path(str(p)).resolve().relative_to(ROOT.resolve()))
        except (ValueError, OSError):
            return str(p)

    if name == "Bash":
        text = str(data.get("command", ""))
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
        self.blocked_ids: dict[str, str] = {}  # tool_use_id -> reason, for calls our check refused

    # -- state ------------------------------------------------------------------------
    def state(self) -> dict[str, Any]:
        return {
            "available": True,
            "busy": self.busy,
            "offline": self.offline_reason,
            "history": self.history[-80:],
            "model": model(),
        }

    def _publish_state(self) -> None:
        self.hub.publish({"type": "chat_state", "chat": self.state()})

    def _save(self) -> None:
        write_json(HISTORY, {"session_id": self.session_id, "history": self.history[-MAX_HISTORY:]})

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
        songs = ", ".join(p.stem for p in library.all_songs()) or "keine"
        append = f"{STUDIO_HINWEIS}\n\nSystemstatus: {status or 'unbekannt'}.\nSongs: {songs}."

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
            disallowed_tools=["WebFetch", "WebSearch", "NotebookEdit", "Task", "Agent"],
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

    async def _drop_client(self) -> None:
        client, self.client = self.client, None
        if client:
            with contextlib.suppress(Exception):
                await client.disconnect()

    # -- one turn --------------------------------------------------------------------------
    async def _turn(self, prompt: str) -> None:
        self.busy = True
        self._publish_state()
        chips: dict[str, dict[str, Any]] = {}
        streaming = False
        ok = True
        try:
            client = await self._connect()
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
                elif isinstance(msg, SystemMessage):
                    sid = (msg.data or {}).get("session_id")
                    if sid:
                        self.session_id = sid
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
            self.offline_reason = None  # try again; set again if it fails
            self.task = asyncio.create_task(self._turn(self._prompt(text, context)))
        elif kind == "chat.stop":
            if self.client and self.busy:
                with contextlib.suppress(Exception):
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
        song = context.get("song")
        parts = []
        if song and library.NAME_RE.match(song):
            parts.append(f"Song „{song}“ (songs/{song}.ly) ist im Studio offen")
        if context.get("label"):
            parts.append(f"angeklickt: {context['label']}")
        if context.get("mix"):
            parts.append(f"Mischpult: {context['mix']}")
        head = f"[Studio: {'; '.join(parts)}]" if parts else "[Studio: kein Song offen]"
        return f"{head}\n{text}"

    async def close(self) -> None:
        if self.task and not self.task.done():
            self.task.cancel()
        await self._drop_client()


def attach(studio: Any) -> None:
    """Hängt den Chat an das Studio (der Server ruft das beim Start auf)."""
    studio.chat = Chat(studio)
