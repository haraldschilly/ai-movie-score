# Alternative: Strudel (elektronisch, Loops)

[strudel.cc](https://strudel.cc) ist eine Live-Coding-Umgebung im Browser. Für Loops und
elektronische Musik ist es die beste der verglichenen Optionen (siehe [entscheidungen.md](entscheidungen.md)).
Es ist derzeit **nicht** im Repo umgesetzt.

## Pipeline

1. Das Kind beschreibt die Szene: „Verfolgungsjagd, 40 Sekunden, wird immer schneller“.
2. Claude schreibt Strudel-Code und kommentiert jeden Abschnitt,
   etwa `// Bass – hier tiefer machen für mehr Spannung`.
3. Das Kind fügt den Code in strudel.cc ein, hört rein und passt an (selbst oder über Claude).
4. Export als WAV über den „export“-Tab. Das Rendering läuft offline; laut Chat rendert es seit
   August 2026 in Chunks, was lange Tracks deutlich schneller macht (nicht selbst geprüft).
5. Mastering wie in [mastering.md](mastering.md).

## Vorteile

- Kinder sehen, warum die Musik so klingt, und lernen Rhythmus, Tonarten und Code.
- Deterministisch und versionierbar.
- Keine API-Kosten, kein Account, nur ein Browser – keine native Installation.
- GM-Soundfonts (`gm_strings`, `gm_piano` …) geben brauchbare Filmmusik-Flächen.

## Ausbaustufen

- **Minimal:** Claude-Projekt mit Instruktionen (Strudel-Cheatsheet, Kommentarstil, Länge in
  Cycles/Sekunden, nur eingebaute Sounds). Export und Mastering macht ein Erwachsener.
- **Komfortabel:** Render-Skript, das Strudel headless mit Playwright lädt, rendert und mastert.
  Dann reicht ein Prompt bis zur fertigen MP3. Das wäre z. B. ein zweiter Befehl neben
  `render` (`songs/<name>.strudel.js` → `output/<name>.mp3`).
