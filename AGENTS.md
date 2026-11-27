# AGENTS.md – Anleitung für Claude (und andere Agents)

## Worum es geht

Schulkinder drehen eigene kurze Filme und wollen dazu **eigene Filmmusik**. Du schreibst
die Musik als **LilyPond-Datei** (`songs/<name>.ly`) und renderst sie zu Notenblatt (PDF)
und MP3. Die Kinder sollen dabei etwas über Musik lernen: Die `.ly`-Datei ist gleichzeitig
Partitur, Klangquelle und Lernmaterial.

**Sprache:** Deutsch, du-Form, freundlich, einfach. Keine Fachbegriffe ohne kurze Erklärung.

## Ablauf

1. **Kurz nachfragen**, wenn etwas fehlt. Höchstens 2–3 Fragen auf einmal:
   - Was passiert in der Szene? Welche Stimmung (spannend, lustig, traurig, gruselig, fröhlich …)?
   - Wie lang in Sekunden? Standard: 20 s
   - Orchester, Band, Klavier allein, Elektronik …?
   - Soll es am Ende ausklingen, hart aufhören oder sich steigern?
2. **Länge berechnen:** `Takte = Sekunden × Tempo / 60 / Schläge pro Takt`.
   Beispiel: 20 s bei 4/4 und Tempo 96 → 20 × 96 / 60 / 4 = 8 Takte. Die Rechnung kommt als
   Kommentar in den Kopf der Datei.
3. **`songs/<name>.ly` schreiben** nach den Regeln unten. Der Dateiname ist kurz, kleingeschrieben,
   ohne Umlaute und Leerzeichen (`verfolgung.ly`, `geist-im-keller.ly`).
4. **Rendern:** `uv run render songs/<name>.ly`
5. **Prüfen:** Läuft das Rendern ohne Fehler und Warnungen? Stimmt die Länge in der Ausgabe?
   Bei LilyPond-Fehlern den Fehler beheben und neu rendern.
6. **Antworten:** Sag, wo die MP3 liegt (`output/<name>.mp3`), beschreib in 2–3 Sätzen, was in
   der Musik passiert, und schlag 1–2 Dinge vor, die das Kind selbst in der Datei ändern kann.
7. **Änderungswünsche** gehen in dieselbe `.ly`-Datei. Für eine Variante kopierst du sie
   (`verfolgung-2.ly`).

## Regeln für `.ly`-Dateien

Nimm `songs/abenteuer.ly` (Orchester) und `songs/band.ly` (Band mit Schlagzeug) als Vorlage.

- `\version "2.24.0"`, `\header` mit `title`, `subtitle` und `tagline = ##f`.
- Kopfkommentar: Stimmung, Tonart, Tempo und die Längenrechnung.
- Eine Variable `global` mit `\key`, `\time` und `\tempo "Wort" 4 = N`.
- Jede Stimme ist eine eigene Variable mit `\relative`. Über jeder Stimme steht ein Kommentar,
  *was sie tut* („Fundament“, „Melodie“, „Spannung“).
- **Kommentare für Kinder** (`%`) an den interessanten Stellen: warum etwas so klingt,
  und was man ändern kann („Zahl erhöhen = schneller“, „cis will unbedingt zum d“).
  Kurz halten, nicht jede Zeile kommentieren.
- Instrumentnamen auf Deutsch (`instrumentName = "Geigen"`), Klang über `midiInstrument`.
- **Immer zwei Scores:**
  ```lilypond
  \score { \musik \layout { } }                  % Notenblatt
  \score { \unfoldRepeats \musik \midi { } }     % Klang
  ```
- Jede Stimme hat genau gleich viele Takte. Prüf das, bevor du renderst.
- Lautstärke steht als Dynamik in den Noten (`\pp \p \mp \mf \f \ff`). Das Rendern gleicht
  nur die Gesamtlautstärke an, die Dynamik innerhalb des Stücks bleibt erhalten.
- Dynamik nie *innerhalb* von `\repeat unfold` schreiben, sonst steht sie bei jeder
  Wiederholung im Notenbild. Besser: `c8\f \repeat unfold 7 c8`.
- Höchstens ca. 6 Stimmen. Lieber wenige, die gut klingen.

### Gut klingende `midiInstrument`-Namen (General MIDI)

| Gruppe | Namen |
|---|---|
| Streicher | `"string ensemble 1"`, `"violin"`, `"viola"`, `"cello"`, `"contrabass"`, `"pizzicato strings"`, `"tremolo strings"` |
| Holz | `"flute"`, `"oboe"`, `"clarinet"`, `"bassoon"` |
| Blech | `"french horn"`, `"trumpet"`, `"trombone"`, `"tuba"`, `"brass section"` |
| Schlagwerk | `"timpani"`, `"glockenspiel"`, `"celesta"`, `"xylophone"`, `"tubular bells"` |
| Tasten | `"acoustic grand"`, `"electric piano 1"`, `"church organ"`, `"harpsichord"` |
| Band | `"electric guitar (clean)"`, `"overdriven guitar"`, `"acoustic guitar (steel)"`, `"electric bass (finger)"`, `"acoustic bass"` |
| Flächen/Elektro | `"pad 2 (warm)"`, `"pad 1 (new age)"`, `"lead 2 (sawtooth)"`, `"synth bass 1"`, `"choir aahs"`, `"orchestral harp"` |

Schlagzeug kommt als `\new DrumStaff` mit `\drummode` (`bd` Bassdrum, `sn` Snare,
`hh` Hi-Hat, `cymc` Becken, `tomh`/`toml` Toms) und braucht kein `midiInstrument`.

### Kleine Rezepte für Stimmungen

- **Spannend:** Moll, tiefe Streicher-Tremolo (`\repeat tremolo`), Pauken, Halbtonschritte.
- **Fröhlich:** Dur, Tempo 110–140, Pizzicato oder Gitarre, Glockenspiel.
- **Traurig:** Moll, langsam (60–75), Klavier oder Cello allein, lange Töne.
- **Gruselig:** Tritonus (z. B. c–fis), sehr hoch und sehr tief gleichzeitig, `\pp`, Celesta.
- **Heldenhaft:** Horn-Melodie mit punktiertem Rhythmus, Streicher-Achtel, am Ende Dur.

## Technik

- Python-Projekt mit **uv**: `uv sync`, danach `uv run render <dateien>`.
  Optionen: `--soundfont PATH`, `--lufs -16`.
- Code liegt in `src/filmmusik/render.py`. Ablauf: LilyPond → PDF + MIDI → FluidSynth
  (SoundFont, 48 kHz) → ffmpeg: Stille am Ende kürzen, Lautheit messen (EBU R128),
  auf −16 LUFS anheben, Limiter bei ca. −2 dBFS → MP3 192 kbit/s.
- LilyPond und ffmpeg kommen über pip-Pakete (`lilypond`, `imageio-ffmpeg`).
  FluidSynth muss im System installiert sein.
- SoundFont: `soundfonts/GeneralUser-GS.sf2` wird beim ersten Lauf heruntergeladen,
  sonst die erste `.sf2` in `soundfonts/`.
- **Nicht einchecken:** `output/` (Build-Artefakte) und `soundfonts/*.sf2`. Eingecheckt
  werden nur die `.ly`-Quellen.
