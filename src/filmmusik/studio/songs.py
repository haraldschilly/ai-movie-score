"""Read song metadata from a `.ly` file with a few regexes.

Good enough for the files Claude writes (see AGENTS.md): one `global` with
`\\key`, `\\time`, `\\tempo`, and staves like
`\\new Staff \\with { instrumentName = "Horn" midiInstrument = "french horn" }`.
Exact timing (length, bars) comes from the MIDI file, see `midi.py`.
"""

from __future__ import annotations

import re
from pathlib import Path

# LilyPond's default note names are Dutch; shown in German (b = H, bes = B)
NOTE_DE = {
    "c": "C", "cis": "Cis", "ces": "Ces", "d": "D", "dis": "Dis", "des": "Des",
    "e": "E", "eis": "Eis", "es": "Es", "ees": "Es", "f": "F", "fis": "Fis", "fes": "Fes",
    "g": "G", "gis": "Gis", "ges": "Ges", "a": "A", "ais": "Ais", "as": "As", "aes": "As",
    "b": "H", "bis": "His", "bes": "B",
}

# midiInstrument -> group (used for colours in the mixer)
GROUPS = [
    ("streicher", ("string", "violin", "viola", "cello", "contrabass", "pizzicato", "tremolo", "harp")),
    ("holz", ("flute", "piccolo", "oboe", "clarinet", "bassoon", "recorder", "english horn")),
    ("blech", ("horn", "trumpet", "trombone", "tuba", "brass")),
    ("schlagwerk", ("timpani", "glockenspiel", "celesta", "xylophone", "marimba", "vibraphone",
                    "tubular", "bells", "drum")),
    ("tasten", ("piano", "grand", "organ", "harpsichord", "clav")),
    ("band", ("guitar", "bass")),
    ("elektro", ("pad", "lead", "synth", "choir", "voice", "fx")),
]

RE_HEADER_FIELD = r'{}\s*=\s*"([^"]*)"'
RE_KEY = re.compile(r"\\key\s+([a-z]+)\s*\\(major|minor|dorian|phrygian|lydian|mixolydian|aeolian|ionian|locrian)")
RE_TIME = re.compile(r"\\time\s+(\d+)\s*/\s*(\d+)")
RE_TEMPO = re.compile(r'\\tempo\s*(?:"([^"]*)")?\s*(?:(\d+)\.?\s*=\s*(\d+))?')
RE_STAFF = re.compile(r"\\new\s+(Staff|DrumStaff|RhythmicStaff|TabStaff|ChordNames)\b\s*(?:=\s*\"[^\"]*\"\s*)?(\\with\s*\{)?")
RE_COMMENT = re.compile(r"%\{.*?%\}|%[^\n]*", re.S)
RE_GROUP = re.compile(r"\\new\s+(PianoStaff|GrandStaff)\b\s*(?:=\s*\"[^\"]*\"\s*)?(\\with\s*\{)?")


def strip_comments(text: str) -> str:
    """Remove `% …` and `%{ … %}` comments, keep strings intact enough for our regexes."""
    return RE_COMMENT.sub(lambda m: " " * len(m.group(0)) if "\n" not in m.group(0) else "\n" * m.group(0).count("\n"), text)


def group_of(midi_instrument: str | None, drums: bool = False) -> str:
    if drums:
        return "schlagwerk"
    name = (midi_instrument or "").lower()
    for group, words in GROUPS:
        if any(w in name for w in words):
            return group
    return "sonstige"


def key_label(note: str, mode: str) -> str:
    de = NOTE_DE.get(note, note.capitalize())
    if mode == "minor":
        return f"{de.lower()}-Moll"
    if mode == "major":
        return f"{de}-Dur"
    return f"{de} {mode}"


def _with_block(text: str, start: int) -> str:
    """Return the content of a `{ … }` block whose `{` is at text[start-1]."""
    depth, i = 1, start
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    return text[start:i - 1]


def _groups(region: str) -> list[dict]:
    """`\\new PianoStaff \\with { instrumentName = "Klavier" } << … >>`: name and extent,
    so the staves inside can be called "Klavier rechts" / "Klavier links"."""
    out = []
    for m in RE_GROUP.finditer(region):
        block = _with_block(region, m.end()) if m.group(2) else ""
        after = m.end() + len(block) + (1 if m.group(2) else 0)
        start = region.find("<<", after)
        if start < 0:
            continue
        depth, i = 0, start
        while i < len(region):
            if region.startswith("<<", i):
                depth, i = depth + 1, i + 2
            elif region.startswith(">>", i):
                depth, i = depth - 1, i + 2
                if depth == 0:
                    break
            else:
                i += 1
        name = re.search(RE_HEADER_FIELD.format("instrumentName"), block)
        instr = re.search(RE_HEADER_FIELD.format("midiInstrument"), block)
        out.append({"start": start, "end": i, "piano": m.group(1) == "PianoStaff",
                    "name": name.group(1) if name else ("Klavier" if m.group(1) == "PianoStaff" else None),
                    "instr": instr.group(1) if instr else None, "count": 0})
    return out


def staves(text: str) -> list[dict]:
    """Staves in order of appearance. Uses the part before the first `\\score`
    (the `musik = << … >>` variable); falls back to the first score block."""
    first_score = text.find("\\score")
    region = text if first_score < 0 else text[:first_score]
    if not RE_STAFF.search(region) and first_score >= 0:
        second = text.find("\\score", first_score + 6)
        region = text[first_score:second if second > 0 else len(text)]
    out = []
    groups = _groups(region)
    for m in RE_STAFF.finditer(region):
        kind = m.group(1)
        block = _with_block(region, m.end()) if m.group(2) else ""
        name = re.search(RE_HEADER_FIELD.format("instrumentName"), block)
        instr = re.search(RE_HEADER_FIELD.format("midiInstrument"), block)
        drums = kind == "DrumStaff"
        chords = kind == "ChordNames"  # chord symbols also sound in the MIDI
        default = "Schlagzeug" if drums else "Akkorde" if chords else f"Stimme {len(out) + 1}"
        group = next((g for g in groups if g["start"] < m.start() < g["end"]), None)
        if group and group["name"] and not name:
            group["count"] += 1
            if group["piano"] and group["count"] <= 2:
                default = f"{group['name']} {'rechts' if group['count'] == 1 else 'links'}"
            else:
                default = f"{group['name']} {group['count']}"
        midi = instr.group(1) if instr else (group["instr"] if group else None)
        out.append({
            "name": name.group(1) if name else default,
            "midi_instrument": midi or ("drums" if drums else "acoustic grand"),
            "drums": drums,
            "group": "tasten" if chords and not midi else group_of(midi, drums),
        })
    return out


def parse(path: Path) -> dict:
    """Metadata for the studio header and mixer. Never raises on odd input."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    text = strip_comments(raw)
    header = re.search(r"\\header\s*\{", text)
    hblock = _with_block(text, header.end()) if header else ""

    def field(name: str) -> str | None:
        m = re.search(RE_HEADER_FIELD.format(name), hblock)
        return m.group(1) if m else None

    keys = [key_label(n, m) for n, m in RE_KEY.findall(text)]
    times = [f"{a}/{b}" for a, b in RE_TIME.findall(text)]
    tempos = [
        {"text": t or None, "unit": int(u) if u else None, "bpm": int(b) if b else None}
        for t, u, b in RE_TEMPO.findall(text)
    ]
    first_bpm = next((t["bpm"] for t in tempos if t["bpm"]), None)
    return {
        "name": path.stem,
        "title": field("title") or path.stem.capitalize(),
        "subtitle": field("subtitle"),
        "keys": keys,
        "key": keys[0] if keys else None,
        "times": times,
        "time": times[0] if times else "4/4",
        "tempos": tempos,
        "bpm": first_bpm,
        "tempo_text": next((t["text"] for t in tempos if t["text"]), None),
        "staves": staves(text),
    }
