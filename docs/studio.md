# Klangbrücke – das Studio

Eine Studio-Oberfläche im Browser für die Filmmusik-Pipeline. Sie ist **Monitor** (zeigt live,
was gerade entsteht, egal ob Claude Desktop, der Studio-Chat oder das Kind selbst die `.ly`-Datei
ändert) und **Chatfenster** in einem. Der Look ist an die LCARS-Bildschirme aus Star Trek: TNG
angelehnt, aber nur im Stil: keine Logos, Namen oder Original-Sounds der Serie.

![Klangbrücke](studio.jpg)

## Starten

- Doppelklick auf **`Studio starten.cmd`** (Windows), **`Studio starten.command`** (macOS) oder
  **`studio-starten.sh`** (Linux). Der Browser öffnet sich von selbst.
- Oder im Terminal: `uv run studio` (Optionen: `--port 8765`, `--no-browser`).
- Das Studio läuft nur lokal auf `127.0.0.1`. Beenden: Fenster schließen bzw. Strg+C.
- `uv run check` zeigt in der Zeile `Studio:`, ob es läuft.

macOS: Kommt die `.command`-Datei aus einem ZIP-Download, fehlt manchmal das Ausführrecht.
Dann einmal im Terminal `chmod +x "Studio starten.command"` oder per Rechtsklick → Öffnen.

## Was man sieht

| Bereich | Inhalt |
|---|---|
| Kopfreihe | Ansichten PARTITUR / SPUREN / CODE, BPM, Takte, Sekunden, Systemstatus-LEDs, Klanganalyse (Spektrum) |
| Links | Songliste (Nummer · Name · Sekunden). Rot = Fehler in den Noten, roter Punkt = ungespeichert |
| Mitte | Partitur (Klick auf eine Note → Codezeile), Code-Editor, Spuren (Pianoroll + MP3-Wellenform) |
| Unten links | Transport-Rad: Play/Pause, Anfang, schneller/langsamer anhören, Schleife, Stopp, LIVE/MP3 |
| Unten Mitte | Mischpult: Pegel 1–6, Fader, Panorama, Stumm, Solo; „An Claude“ übernimmt die Mischung in die Noten |
| Rechts | Kommunikation mit Claude: Verlauf, Status-Chips, Schnell-Knöpfe, Bezug (angeklickte Note) |
| Fußzeile | Ticker: gespielte Noten (Takt · Instrument · Ton · Stärke) bzw. Render-Protokoll |

Linker Arm: **Folgen** (springt zum Song, an dem gerade gearbeitet wird), **Palette** (Abendrot /
Brücke), **Töne** (Klick-Piepser), **Technik** (Details für Erwachsene: Fehlertexte, Kosten).

Tastatur: Leertaste = Play/Pause, Pos1 = Anfang, Strg+S = Speichern im Code, Enter = Senden.

## LIVE und MP3

- **LIVE** spielt die Vorschau-MIDI im Browser mit [SpessaSynth](https://github.com/spessasus/spessasynth_lib)
  und demselben GeneralUser-GS-SoundFont wie das echte Rendern. Nur hier wirkt das Mischpult.
  Ändert sich der Song beim Abspielen, läuft die Musik an derselben Stelle mit den neuen Noten weiter.
- **MP3** spielt `output/<name>.mp3`, genau das, was in den Film kommt. Ist die MP3 älter als die
  `.ly`-Datei, steht „Master veraltet“ da; „Master erstellen“ ruft dasselbe `render` wie die CLI auf.
- Tempo ± ändert nur das Anhören. Für die Noten: Chat („Mach es schneller“) oder `\tempo` im Code.

## Architektur

```
 Claude Desktop ─┐                      ┌─ Browser (LCARS-UI, ES-Module ohne Build-Schritt)
 Studio-Chat ────┼─► songs/*.ly ◄───────┤    Partitur (SVG) · Code (CodeMirror) · Spuren
 Kind (Editor) ──┘        │             │    Mischpult (SpessaSynth + SF2) · Chat
                          ▼             │          ▲ WebSocket /ws  (Ereignisse, Chat-Stream)
                 watch.py (Polling)     │          │ HTTP /api/…
                          ▼             │          │
          engrave.py: lilypond --svg → output/.studio/<name>/ (score.svg, score.midi, notes.json)
          master.py:  python -m filmmusik.render <name> → output/<name>.mp3 + .pdf (unverändert)
```

| Datei (`src/filmmusik/studio/`) | Aufgabe |
|---|---|
| `server.py` | Starlette + uvicorn, Routen, WebSocket, `output/.studio/server.json` |
| `watch.py` | Polling auf `songs/*.ly` und `output/*.mp3` (0,5 s), Vorschau nacheinander setzen |
| `engrave.py` | LilyPond-Vorschau (SVG mit `textedit://`-Links pro Note + MIDI), Fehler mit Zeile/Spalte |
| `midi.py` | kleiner MIDI-Parser: Tempo- und Taktkarte, Noten pro Spur in Sekunden |
| `songs.py` | liest Titel, Tonart, Takt, Tempo und Instrumente (deutsche Namen) aus der `.ly` |
| `library.py` | Songliste, Zusammenfassungen, Systemstatus |
| `master.py` | „Master erstellen“ als Unterprozess, Protokoll zeilenweise an die Oberfläche |
| `chat.py` | Claude Agent SDK mit Kindersicherung |
| `static/` | Oberfläche (`index.html`, `css/`, `js/`, `fonts/`, `vendor/`) |

Die Vorschau (ein paar Sekunden) ist vom Mastern getrennt. Partitur und Mischpult sind also
sofort aktuell; die MP3 entsteht nur auf Wunsch. Alles Studio-Interne liegt in `output/.studio/`
(über `output/` schon ignoriert).

Speichern aus dem Code-Editor prüft die Änderungszeit: Hat Claude die Datei inzwischen geändert,
fragt das Studio „Neue Version laden“ oder „Meine behalten“. Ungespeicherte Entwürfe bleiben pro
Song erhalten.

## Chat und Kindersicherung

Der Chat nutzt das [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/python) mit dem
Claude-Code-Systemprompt und lädt `CLAUDE.md` → `AGENTS.md`, verhält sich also wie Claude Desktop.
Dazu kommt ein Studio-Hinweis (kein `--open`, kurze Antworten, Kontextzeile `[Studio: …]` mit
Song, angeklickter Note und Mischpult).

Erlaubt ist nur:

- Lesen und Suchen im Repo,
- Schreiben von `songs/<name>.ly` (klein, ohne Umlaute und Leerzeichen),
- `uv run render …`, `uv run check …`, `git add songs/…`, `git commit -m …`,
  `git log|status|diff|show …`, auch mit `&&` verkettet und mit `cd` in den Repo-Ordner.

Pipes, Umleitungen, `;`, `$(…)`, Backticks und Hintergrund-`&` werden außerhalb von
Anführungszeichen abgelehnt. Die Prüfung läuft zweimal: ein PreToolUse-Hook lehnt ab (greift auch,
wenn eine Einstellung etwas automatisch erlauben würde), `can_use_tool` erlaubt nur Geprüftes.
Rückfragen an das Kind gibt es nicht. Abgelehntes erscheint als roter Chip „nicht erlaubt“.

Verlauf und Sitzung liegen in `output/.studio/chat.json`; „Neu“ beginnt ein frisches Gespräch,
„Stopp“ unterbricht Claude. Modell wählbar über die Umgebungsvariable `STUDIO_MODEL`.

**Anmeldung:** Das SDK nutzt den vorhandenen Claude-Code-Login dieses Computers oder
`ANTHROPIC_API_KEY`. Für den privaten Gebrauch reicht der Login. Wer das Studio an Schulen oder
andere weitergibt, prüft die Bedingungen von Anthropic für Produkte mit dem Agent SDK (dort wird
in der Regel ein eigener API-Key verlangt). Ohne Anmeldung zeigt der Chat einen Hinweis, der
Monitor funktioniert trotzdem (zusammen mit Claude Desktop).

## Design

- Zwei Paletten nach den Referenzbildern: **Abendrot** (Pfirsich, Orange, Lavendel, Violett) und
  **Brücke** (Orange, Blau, Gelb, Creme). Tokens in `static/css/lcars.css`.
- Schrift: [Antonio](https://fonts.google.com/specimen/Antonio) (SIL OFL), lokal mitgeliefert.
- Elemente aus den Bildern bekommen eine echte Funktion: Elbows rahmen Songliste und
  Kommunikation, Zahlenblöcke zeigen BPM/Takte/Sekunden, die 1–6-Skalen sind Pegel und Fader,
  die Ringe Panorama, das Segment-Steuerkreuz ist der Transport, die gerahmte Box die Zeit, die
  Zahlenkolonnen ein echter Noten-Ticker, die violetten Kurven das Spektrum.
- Kinderfreundlich: große Klickflächen, alles auf Deutsch, Tooltips erklären Fachwörter,
  Fehler werden freundlich formuliert („Zeile 26: Da stimmt etwas nicht“), eigene kurze
  Bedientöne per Oszillator.

## Für Maintainer: Vendor-Bundles neu bauen

SpessaSynth, CodeMirror und die Schrift liegen fertig gebaut in `static/vendor/` und
`static/fonts/` (mit Lizenzen), damit Kinder kein Node brauchen. Neu bauen:

```bash
cd web-vendor
npm install
node build.mjs
```

## Bewusst nicht in v1

Bild zum Ton (Video-Sync, Marker), Takes/A-B-Vergleich aus Git, Abspielkopf in der Partitur,
Mehrbenutzer-/Klassenzimmer-Modus, Szenen-Formular.
