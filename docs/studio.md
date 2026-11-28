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
- `uv run check` zeigt in der Zeile `Studio:`, ob es läuft. Läuft es schon, öffnet ein zweiter
  Start nur den Browser.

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
| `server.py` | Starlette + uvicorn, Routen, WebSocket, `output/.studio/server.json`, Script `studio` |
| `hub.py` | verteilt Ereignisse an alle offenen Browser-Tabs (eine Queue pro WebSocket) |
| `watch.py` | Polling auf `songs/*.ly` und `output/*.mp3` (0,5 s), Vorschau nacheinander setzen |
| `engrave.py` | LilyPond-Vorschau (SVG mit `textedit://`-Links pro Note + MIDI), Fehler mit Zeile/Spalte |
| `midi.py` | kleiner MIDI-Parser: Tempo- und Taktkarte, Noten pro Spur in Sekunden |
| `songs.py` | liest Titel, Tonart, Takt, Tempo und Instrumente (deutsche Namen) aus der `.ly` |
| `library.py` | Songliste, Zusammenfassungen, Systemstatus |
| `master.py` | „Master erstellen“ als Unterprozess, Protokoll zeilenweise an die Oberfläche |
| `chat.py` | Claude Agent SDK mit Kindersicherung |
| `static/` | Oberfläche (`index.html`, `css/`, `js/`, `fonts/`, `vendor/`), siehe unten |

Die Vorschau (ein paar Sekunden) ist vom Mastern getrennt. Partitur und Mischpult sind also
sofort aktuell; die MP3 entsteht nur auf Wunsch. Alles Studio-Interne liegt in `output/.studio/`
(über `output/` schon ignoriert).

Speichern aus dem Code-Editor prüft die Änderungszeit: Hat Claude die Datei inzwischen geändert,
fragt das Studio „Neue Version laden“ oder „Meine behalten“. Ungespeicherte Entwürfe bleiben pro
Song erhalten.

### Oberfläche (`static/`)

Reine ES-Module ohne Build-Schritt: Änderungen an `js/` und `css/` sind nach einem Neuladen
im Browser sichtbar (der Server schickt `Cache-Control: no-cache`). Python-Änderungen brauchen
einen Neustart von `uv run studio`.

| Datei | Aufgabe |
|---|---|
| `index.html` | LCARS-Raster: Kopfreihe, Arme, Songliste, Bühne, Konsole, Mischpult, Kommunikation, Ticker |
| `css/lcars.css` | Design-Tokens (zwei Paletten), Elbows, Pills, Blöcke, Raster |
| `css/panels.css` | Partitur, Code, Spuren, Mischpult, Transport-Rad, Chat |
| `js/app.js` | Einstieg: verbindet sich mit dem Server und startet alle Panels |
| `js/core.js` | gemeinsamer Zustand, Ereignis-Bus (`on`/`emit`), HTTP-Helfer, WebSocket mit Reconnect |
| `js/ui.js` | DOM-Helfer `el()`, Zahlenformate, Tooltips, Instrumentfarben |
| `js/bridge.js` | Kopfreihe, LEDs, Titel, „Master erstellen“, Fehlerbanner, Schalter im linken Arm, Folgen-Modus |
| `js/songlist.js` | Songliste |
| `js/score.js` | Partitur-SVG, Klick auf Note → Code, Zoom, „Code daneben“ |
| `js/lyinfo.js` | Position in der `.ly` → Stimme, Instrument, Takt („Takt 6 · Flöte · Zeile 26“) |
| `js/editor.js` | CodeMirror mit LilyPond-Farben, Fehlerzeilen, Speichern mit Konfliktschutz, Entwürfe |
| `js/audio.js` | gemeinsamer AudioContext, Master-Bus, Pegelmessung |
| `js/player.js` | Wiedergabe LIVE (SpessaSynth) und MP3 (`<audio>`), Position in Takt/Schlag |
| `js/transport.js` | Transport-Rad und LCD, Tastatur |
| `js/mixer.js` | Mischpult pro Song, Pegel pro MIDI-Kanal, „An Claude“ |
| `js/tracks.js` | Spuren: Pianoroll pro Instrument, MP3-Wellenform, Abspielkopf |
| `js/analysis.js` | Spektrum in der Kopfreihe |
| `js/ticker.js` | Fußzeile: Songdaten, Render-Protokoll, gespielte Noten |
| `js/chat.js` | Chat: Verlauf, Streaming, Status-Chips, Bezugs-Chips, Schnell-Knöpfe |
| `js/sfx.js` | eigene Bedientöne per Oszillator |

### Schnittstelle zwischen Server und Browser

Alles nur auf `127.0.0.1`, ohne Anmeldung (wer am Computer sitzt, darf). Damit keine fremde
Webseite im selben Browser mitredet, lehnt der Server (`LocalOnly` in `server.py`) Anfragen mit
anderem `Host` als `127.0.0.1`/`localhost` (DNS-Rebinding) und mit fremdem `Origin` ab, auch beim
WebSocket (dort gilt kein CORS).

| Route | Inhalt |
|---|---|
| `GET /api/state` | Startzustand: Systemstatus, Songs, laufende Vorschau/Master, Chat |
| `GET /api/songs` | Songliste mit Zusammenfassung |
| `GET /api/songs/{name}` | Zusammenfassung + Quelltext |
| `PUT /api/songs/{name}` | Speichern `{source, mtime}`; `409` mit aktueller Fassung, wenn die Datei inzwischen geändert wurde |
| `GET /api/songs/{name}/notes` | `notes.json`: Tempo- und Taktkarte, Spuren mit Noten in Sekunden |
| `GET /api/songs/{name}/score.svg`, `…/score.midi` | Vorschau aus `output/.studio/<name>/` |
| `GET /api/songs/{name}/master.mp3` | `output/<name>.mp3` |
| `POST /api/songs/{name}/master` | „Master erstellen“ starten (`202`, oder `409` wenn schon läuft) |
| `GET /soundfont.sf2` | der SoundFont für LIVE (ein Tag im Browser-Cache) |
| `WS /ws` | Ereignisse (siehe unten) und Chat |

WebSocket, Server → Browser: `hello` (wie `/api/state`), `status`, `song_added`, `song_removed`,
`song_changed`, `engrave_started`, `song_updated` (Vorschau fertig oder Fehler mit Zeile/Spalte),
`master_started`, `master_log`, `master_done`, `master_updated`, `chat_state`, `chat_delta`,
`chat_message`, `chat_tool`, `chat_done`, `chat_error`, `pong`.
Browser → Server: `chat.send {text, context}`, `chat.stop`, `chat.reset`, `ping`.

## Chat und Kindersicherung

Der Chat nutzt das [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/python) mit dem
Claude-Code-Systemprompt und lädt `CLAUDE.md` → `AGENTS.md`, verhält sich also wie Claude Desktop.
Dazu kommt ein Studio-Hinweis (kein `--open`, kurze Antworten, Kontextzeile `[Studio: …]` mit
Song, angeklickter Note und Mischpult).

Erlaubt ist nur:

- Lesen und Suchen im Repo (Read, Glob, Grep; Pfade außerhalb werden abgelehnt),
- Schreiben von `songs/<name>.ly` (Write, Edit; klein, ohne Umlaute und Leerzeichen),
- `uv run render …`, `uv run check …`, `git add songs/…`, `git commit -m …`,
  `git log|status|diff|show …`, auch mit `&&` verkettet und mit `cd` in den Repo-Ordner.

Pipes, Umleitungen, `;`, `$(…)`, Backticks und Hintergrund-`&` werden außerhalb von
Anführungszeichen abgelehnt. Die Prüfung läuft zweimal: ein PreToolUse-Hook lehnt ab (greift auch,
wenn eine Einstellung etwas automatisch erlauben würde), `can_use_tool` erlaubt nur Geprüftes.
Rückfragen an das Kind gibt es nicht. Abgelehntes erscheint als roter Chip „nicht erlaubt“.
Web, Subagenten und Notebooks sind ganz abgeschaltet, ein Gespräch hat höchstens 40 Schritte.
Bei `uv run render` sind nur Song-Namen, `songs/<name>.ly`, Muster ohne Ordner, `--open` und
`--lufs` erlaubt (also kein `--soundfont`, auch nicht abgekürzt; `render` nimmt ohnehin keine
abgekürzten Optionen mehr an). Bei `uv run check` nur `--no-download`, bei `git commit` nur
`-m`/`-q`. Bei `git log|status|diff|show` gilt eine Positivliste harmloser Optionen; damit sind
`--no-index` (liest beliebige Dateien), `--output`, `--ext-diff` und `--textconv` ausgeschlossen.
Glob- und Grep-Muster dürfen nicht absolut sein und kein `..` enthalten, auch nicht in `{…,…}`.

**Songs sind Programme.** In einer `.ly`-Datei startet `#(…)` oder `$…` Scheme-Code, und der kann
Shell-Befehle ausführen. LilyPond hat seit 2.23.12 kein `-dsafe` mehr. Deshalb prüft
`src/filmmusik/lysafe.py` jede Datei, bevor LilyPond sie sieht, in `uv run render` und in der
Live-Vorschau. Sie ist eine Positivliste: nach `#` sind nur Scheme-*Werte* erlaubt (`##t`/`##f`,
`#1`, `#3/4`, `#"text"`, `#'sym`, `#'(a "b" #t)`; als nackter Name nur Richtungen wie `#UP` und
Farben wie `#red`, weil ein beliebiger Name eine Funktion sein kann, die ein Alias dann aufruft),
ohne Leerzeichen und so, dass sie genau dort enden, wo Guile sie enden lässt. Ein `%`-Kommentar
endet wie bei LilyPond auch an einem einzelnen `\r`. Alles andere wird abgelehnt (`#(`, `# (`, `##;`, `#|`, `#'[` …),
ebenso `$`, `\include`, `\verbatim-file`, `\epsfile`, `\postscript` und Ausgabeumleitungen
(`\bookOutputName`, `output-filename`, auch als `"output-filename"` geschrieben) sowie die bekannten
Wege, auf denen LilyPond Text roh ins PostScript oder SVG kopiert (`\with-url`, `output-attributes`,
`font-name`, `fonts`). Diese Liste ist vermutlich nicht vollständig; deshalb liefert der Server die
Vorschau-Dateien zusätzlich mit `Content-Security-Policy: sandbox` aus (direkt geöffnet läuft darin
kein Skript), und `score.js` übernimmt nur eine Positivliste. `tests/test_lysafe.py` setzt die
SVG-Angriffsproben mit echtem LilyPond und vergleicht mit dieser Positivliste. Zweite Verteidigungslinie: `render`
erzeugt das PDF mit Cairo (`-dbackend=cairo`) statt über Ghostscript, das LilyPond mit `-dNOSAFER`
startet (und ohne Point-and-Click-Links, die den Home-Pfad enthielten); das Studio übernimmt aus
dem Vorschau-SVG nur eine Positivliste von Elementen und Attributen (kein `<style>`, keine `on…`-,
`href`- oder `style`-Attribute, keine `url(…)`-Werte). `tests/test_lysafe.py`
lässt jede Angriffsprobe zusätzlich durch das echte LilyPond laufen: was dort Code ausführt oder
woanders hinschreibt, muss die Prüfung ablehnen. Die Vorschau zeigt den Grund wie einen LilyPond-Fehler mit
Zeile; Write/Edit im Chat lehnen solchen Inhalt schon vorher ab. Braucht ein Song wirklich
Scheme-Code, rendert ihn ein Erwachsener von Hand mit LilyPond.
Die Regeln stehen in `chat.py` (`check_tool`, `bash_allowed`), `lysafe.py` und `server.py`
(`LocalOnly`). Die Tests dazu: `tests/test_chat_policy.py`, `tests/test_lysafe.py`,
`tests/test_server_local_only.py`; `uv run pytest` lässt alles laufen. Wer eine Regel lockert,
ergänzt dort den erlaubten Fall **und** die nächstliegende gefährliche Variante.

Verlauf und Sitzung liegen in `output/.studio/chat.json`; „Neues Gespräch“ (rechter Arm) beginnt
ein frisches Gespräch, „Stopp“ unterbricht Claude. Die blaue Pill „+ Neuer Song“ über der Songliste
beginnt ebenfalls ein frisches Gespräch und füllt „Neuer Song: “ ins Eingabefeld; Nachrichten, die mit
„Neuer Song“ anfangen, schicken den offenen Song nicht als Bezug mit. Modell wählbar über die Umgebungsvariable `STUDIO_MODEL`.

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

## Entscheidungen

- **Starlette + uvicorn** statt Flask/FastAPI: klein, asynchron (WebSocket, Unterprozesse,
  Agent SDK in einer Schleife), keine Vorlagen-Engine nötig.
- **Polling statt watchfiles:** keine native Abhängigkeit, läuft auch in Cloud-Ordnern und auf
  Netzlaufwerken unter Windows. Bei einer Handvoll Dateien kostet es nichts.
- **Vorschau getrennt vom Mastern:** `lilypond --svg` braucht ein paar Sekunden, FluidSynth +
  ffmpeg deutlich länger. So reagiert das Studio sofort; die CLI `render` bleibt unverändert.
- **SVG statt PDF** für die Partitur: LilyPond schreibt pro Note einen `textedit://`-Link mit
  Zeile und Spalte, darauf baut die Verbindung Partitur ↔ Code.
- **SpessaSynth im Browser** statt Audio vom Server: Mischpult, Solo und Tempo wirken sofort,
  und es ist derselbe SoundFont wie beim Mastern. Pro MIDI-Kanal gibt es einen eigenen Ausgang,
  daraus kommen die echten Pegel.
- **Kein Build-Schritt für Kinder:** eigener Code als ES-Module, fremde Bibliotheken fertig
  gebaut in `static/vendor/`. Node braucht nur, wer die Bibliotheken aktualisiert.
- **Agent SDK statt eigener API-Schleife:** gleiche Werkzeuge und gleiches Verhalten wie Claude
  Desktop (AGENTS.md wird geladen), Sitzungen lassen sich fortsetzen, Werkzeuge lassen sich mit
  Hook und `can_use_tool` einzeln freigeben.
- **Nur der Stil von LCARS:** eigener Name, eigene Töne, keine Logos; die Referenzbilder liegen
  nicht im Repo.

## Mitgelieferte Fremdsoftware

| Was | Wo | Lizenz |
|---|---|---|
| SpessaSynth (`spessasynth_lib` 4.4.10, `spessasynth_core` 4.4.12) | `static/vendor/spessasynth*.js` | Apache-2.0, `LICENSE-spessasynth_*.txt` |
| CodeMirror 6 | `static/vendor/codemirror.js` | MIT, `LICENSE-codemirror.txt` |
| Schrift Antonio | `static/fonts/` | SIL OFL 1.1, `LICENSE-Antonio.txt` |
| Starlette, uvicorn | Python-Abhängigkeit | BSD-3-Clause |
| Claude Agent SDK | Python-Abhängigkeit | MIT (Nutzung des Dienstes nach den Bedingungen von Anthropic) |
| GeneralUser GS (SoundFont) | lädt `check` nach `soundfonts/` | GeneralUser GS License v2.0, nicht im Repo |

Versionen stehen in `static/vendor/VERSIONS.txt`; `web-vendor/build.mjs` kopiert die
Lizenztexte bei jedem Neubau mit.

## Stand und Tests (November 2026)

Getestet unter **Linux in Chrome**, Fenster ca. 1570 × 780 Pixel:

- Partitur ↔ Code in allen Beispielsongs, auch `R1*4`, Tempo- und Tonartwechsel (`romantik`)
- Speichern → neue Vorschau; LilyPond-Fehler als Banner mit Zeile, roter Zeile und Sprung in den Code
- Konflikt: Datei von außen geändert, während im Editor ungespeichert → Dialog; ohne Entwurf lädt
  der Editor still neu
- LIVE: Takt/Schlag stimmt, Pegel pro Instrument, Stumm/Solo hörbar, Tempo während des Abspielens
  geändert → spielt ohne Stopp mit den neuen Noten weiter
- „Master erstellen“ → Protokoll im Ticker, neue MP3, Wellenform, MP3-Modus mit Summenpegel
- Chat: Frage mit Lese-Chip, neuer Song geschrieben + gerendert (Studio springt hin), `ls ~`
  abgelehnt, „Neu“ und „Stopp“; die Befehlsprüfung zusätzlich mit 32 Fällen direkt
- `uv run check` (Zeile „Studio“ läuft/aus), sauberes Beenden mit Strg+C und SIGTERM
- `uv run render` unverändert (keine Änderung an `render.py`/`tools.py`)

**Nicht getestet:** Windows und macOS (Startdateien, Ports, Unterprozesse), Firefox und Safari,
andere Bildschirmgrößen (gebaut für 1366 × 768 bis 1920 × 1080), Touch-Bedienung.

## Bekannte Grenzen

- Das Mischpult wirkt nur in LIVE. Damit es in die MP3 kommt: „An Claude“ (Claude schreibt die
  Mischung als Dynamik/Instrument in die Noten).
- Tempo ± am Rad ändert nur das Anhören, nicht die Noten.
- Ändert sich ein Song beim Abspielen, geht es an derselben **Sekunde** weiter, nicht im selben
  Takt (nach einer Tempoänderung kann das ein paar Schläge daneben sein).
- Instrumentnamen kommen aus `instrumentName`; fehlt er, heißt die Spur „Stimme N“
  (bei `PianoStaff` „Klavier rechts/links“).
- Pro Repo läuft ein Studio. Ein zweiter Start (`uv run studio`, Doppelklick) findet das laufende
  über `output/.studio/server.json`, öffnet nur den Browser dazu und beendet sich. Den nächsten
  freien Port nimmt es nur, wenn 8765 von etwas anderem belegt ist. Starten zwei fast gleichzeitig,
  stören sich die Vorschauen trotzdem nicht: Jeder Lauf setzt in einem eigenen Zwischenordner.
- Es läuft immer nur ein Chat-Gespräch; zwei Browser-Tabs sehen dasselbe Gespräch.
- Die Kindersicherung ist eine Positivliste für Werkzeuge. Inhaltlich prüft sie nur, dass ein Song
  keinen Code ausführt (`lysafe.py`); was musikalisch drinsteht, regeln AGENTS.md und Claude selbst.
  `lysafe.py` ist eine Prüfung, keine Sandbox (Sandbox und Prüf-/Lese-Lücke: siehe Issues).

## Bewusst nicht in v1

Bild zum Ton (Video-Sync, Marker), Takes/A-B-Vergleich aus Git, Abspielkopf in der Partitur,
Mehrbenutzer-/Klassenzimmer-Modus, Szenen-Formular.
