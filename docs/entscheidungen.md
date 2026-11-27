# Werkzeugwahl

## Ziel

Schulkinder drehen kurze Filme und brauchen dazu eigene Musik (10–60 s). Claude schreibt die
Musik als Text, die Kinder sehen und ändern, *warum* sie so klingt. Ergebnis ist eine MP3 für
den Video-Editor, möglichst mit einem einzigen Befehl.

Anforderungen:
- Code bzw. Notation für Kinder lesbar und kommentierbar
- deterministisch und versionierbar („die Version von gestern, nur trauriger“)
- automatisch bis zur MP3, offline, schneller als Echtzeit
- keine API-Kosten, kein Account für die Kinder
- läuft auf Mac, Windows und Linux

## Verglichene Ansätze

**Live-Coding**
- **Strudel** (Browser, strudel.cc): sehr gut für Loops und Elektronik, Export-Tab rendert offline
  zu WAV. Automatisierung braucht aber einen headless Browser (Playwright). Siehe [strudel.md](strudel.md).
- **Sonic Pi**: für Schulen gemacht, sehr lesbar, gute Kinder-Tutorials. Aber schwer headless zu
  automatisieren, Aufnahme nur in Echtzeit per Record-Button.
- **SuperCollider**: mächtig, kann non-realtime rendern (NRT), für Kinder zu sperrig.
- **Csound / ChucK**: eher Klangsynthese als „eine Band spielt“.

**Notation → MIDI → Sampler**
- Musik als Python (`music21`, `pretty_midi`), ABC-Notation oder LilyPond, daraus MIDI.
- Rendern mit **FluidSynth** + SoundFont (*GeneralUser GS*, *MuseScore General*) oder **sfizz**
  + SFZ-Libraries (z. B. **VSCO 2 CE**, direkt als SFZ verfügbar).
- Offline, schneller als Echtzeit, ohne Browser.

| | Strudel | Sonic Pi | MIDI + SoundFont |
|---|---|---|---|
| Orchester/Band realistisch | mittel | mittel | **am besten** |
| Code für Kinder lesbar | gut | **sehr gut** | gut |
| Automatisch zur MP3 | aufwendig (headless Browser) | schwierig | **einfach** |
| Loops/Elektronik | **am besten** | gut | ok |

## Entscheidung: LilyPond als Quelle

Eine `.ly`-Datei liefert beides: **Notenblatt** (PDF, in LaTeX einbindbar über `lyluatex`) und
**MIDI**. Damit ist sie Partitur, Klangquelle und Lernmaterial zugleich. Gegenüber Python/music21
gewinnt man das saubere Notenbild ohne Umweg.

Pipeline: LilyPond → PDF + MIDI → FluidSynth (SoundFont, 48 kHz) → ffmpeg-Mastering → MP3.

Plattformen:
- LilyPond kommt per pip-Paket `lilypond`, ffmpeg per `imageio-ffmpeg`, beides über `uv`.
- Einziger nativer Schritt: **FluidSynth**. Auf Windows lädt `uv run check` das offizielle
  GitHub-Release automatisch nach `tools/`; auf dem Mac Homebrew, auf Linux `apt`.
- Verworfen: `tinysoundfont` (pip, ohne native Installation). Es hat keine Wheels für Python ≥ 3.13
  und zieht `pyaudio` mit, das kompiliert werden müsste.

Strudel bleibt eine Option, wenn ein Stück elektronisch oder loop-lastig werden soll.
