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
| Links | Film-Balken (welcher Film gezeigt wird, Klick = Film wechseln), darunter die Songliste nur dieses Films (Nummer · Name · Sekunden). Rot = Fehler in den Noten, roter Punkt = ungespeichert (siehe „Filme“) |
| Mitte | Partitur (Klick auf eine Note → Codezeile, Abspielkopf beim Abspielen), Code-Editor, Spuren (Pianoroll + MP3-Wellenform); oben „Master erstellen“ und „MP3 herunterladen“ |
| Unten links | Transport-Rad: Play/Pause, Anfang, schneller/langsamer anhören, Schleife, Stopp, LIVE/MP3 |
| Unten Mitte | Mischpult: Pegel 1–6, Fader, Panorama, Stumm, Solo; „An Claude“ übernimmt die Mischung in die Noten. Mit „Technik“ an steht hier stattdessen das Protokoll |
| Rechts | Kommunikation mit Claude: Verlauf, Status-Chips, Schnell-Knöpfe, Bezug (angeklickte Note) |
| Fußzeile | Ticker: gespielte Noten (Takt · Instrument · Ton · Stärke) bzw. Render-Protokoll |

Linker Arm: **Folgen** (springt zum Song, an dem gerade gearbeitet wird; beim Start der zuletzt
geänderte Song, ohne Folgen der zuletzt gewählte), **Palette** (Abendrot / Brücke), **Töne**
(Klick-Piepser), **Technik**: ersetzt das Mischpult durch eine Ansicht mit vier Reitern: *Noten*
(LilyPond-Protokoll, Warnungen), *Master* (MP3, Protokoll des letzten Masters), *System*
(Programme und Pfade) und *Claude* (Modell, Dauer, Schritte und API-Preis der letzten Runde, jeder
gesperrte oder fehlgeschlagene Aufruf mit Eingabe und Grund). Fehlertexte und Kosten erscheinen dann
auch im Chat.

Rechter Arm: **Chat** klappt das Gespräch ein und aus (unter 1200 px Breite beim ersten Start
eingeklappt; neue Antworten lassen den Knopf blinken, „Claude fragen“ und „An Claude“ klappen es auf),
**Neu**, **Stopp**.

Fenstergröße: gedacht für Vollbild ab 1366 × 768, auch große Bildschirme (ab 2200 px Breite wachsen
Songliste, Chat und Schrift mit). Unter ca. 1500 px werden Spalten schmaler,
„Code daneben“ gibt es nur, wenn die Bühne breit genug ist (sonst Code über den Knopf oben),
unter 900 × 560 px bittet das Studio um ein größeres Fenster.

Tastatur: Leertaste = Play/Pause, Pos1 = Anfang, Strg+S = Speichern im Code, Enter = Senden.

## LIVE und MP3

- **LIVE** spielt die Vorschau-MIDI im Browser mit [SpessaSynth](https://github.com/spessasus/spessasynth_lib)
  und demselben GeneralUser-GS-SoundFont wie das echte Rendern. Nur hier wirkt das Mischpult.
  Ändert sich der Song beim Abspielen, läuft die Musik an derselben Stelle mit den neuen Noten weiter.
- **MP3** spielt `output/<name>.mp3` (im Film `output/<film>/<name>.mp3`), genau das, was in den Film kommt. Ist die MP3 älter als die
  `.ly`-Datei, heißt der Knopf „Master neu erstellen“; „Master erstellen“ ruft dasselbe `render` wie
  die CLI auf. **MP3 herunterladen** speichert die Datei mit dem Songtitel als Namen. Weicht das
  Mischpult von der Grundstellung ab, fragt das Studio vorher, ob Claude die Mischung erst in die
  Noten schreiben soll (das Mischpult selbst kommt nicht in die MP3).
- **Abspielkopf:** Beim Abspielen läuft eine Linie durch die Partitur, klingende Noten leuchten, die
  Ansicht scrollt mit. Dafür schreibt die Vorschau zu jedem Notenkopf seine Zeit ins SVG
  (`lilypond/studio-settings.ly`, nur für die Vorschau, `-dinclude-settings`); `notes.json` liefert
  die Tempokarte, um daraus Sekunden zu machen. Songs mit `\repeat volta`, `segno` oder `percent`
  (in der Partitur einmal, im Klang zweimal) zeigen keinen Abspielkopf, weil die Zeiten dort nicht passen.
- Tempo ± ändert nur das Anhören. Für die Noten: Chat („Mach es schneller“) oder `\tempo` im Code.

## Architektur

```
 Claude Desktop ─┐                      ┌─ Browser (LCARS-UI, ES-Module ohne Build-Schritt)
 Studio-Chat ────┼─► songs/[film/]*.ly ◄┤    Partitur (SVG) · Code (CodeMirror) · Spuren
 Kind (Editor) ──┘        │             │    Mischpult (SpessaSynth + SF2) · Chat
                          ▼             │          ▲ WebSocket /ws  (Ereignisse, Chat-Stream)
                 watch.py (Polling)     │          │ HTTP /api/…
                          ▼             │          │
          engrave.py: lilypond --svg → output/.studio/<key>/ (score.svg, score.midi, notes.json)
          master.py:  python -m filmmusik.render <id> → output/<id>.mp3 + .pdf (wie die CLI)
```

| Datei (`src/filmmusik/studio/`) | Aufgabe |
|---|---|
| `server.py` | Starlette + uvicorn, Routen, WebSocket, `output/.studio/server.json`, Script `studio` |
| `hub.py` | verteilt Ereignisse an alle offenen Browser-Tabs (eine Queue pro WebSocket) |
| `watch.py` | Polling auf Songs, Filme (`film.md`) und `output/<id>.mp3` (0,5 s), Vorschau nacheinander setzen |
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
| `GET /api/films` | Filme: `{name, title, notes, summary}` (Titel und erster Absatz aus `film.md`) |
| `POST /api/films` | „+ Neuer Film“: `{title, about, moods}`, alles freiwillig → `201 {film, films}`; legt `songs/<film>/film.md` an (`tools.create_film`), `400 {error}` nur wenn nichts angelegt werden kann |
| `GET /api/songs/{name}` | Zusammenfassung + Quelltext |
| `PUT /api/songs/{name}` | Speichern `{source, mtime}`; `409` mit aktueller Fassung, wenn die Datei inzwischen geändert wurde |
| `GET /api/songs/{name}/notes` | `notes.json`: Tempo- und Taktkarte, Spuren mit Noten in Sekunden |
| `GET /api/songs/{name}/score.svg`, `…/score.midi` | Vorschau aus `output/.studio/<key>/` |
| `GET /api/songs/{name}/master.mp3` | `output/<id>.mp3`; mit `?download=1` als Download mit dem Songtitel als Dateiname |
| `GET /api/songs/{name}/engrave` | `engrave.json` der letzten Vorschau mit LilyPond-Protokoll (Technik) |
| `GET /score-fonts/{datei}` | die Textschrift der Partitur (C059) aus der LilyPond-Installation, nur diese vier Dateien |
| `POST /api/songs/{name}/master` | „Master erstellen“ starten (`202`, oder `409` wenn schon läuft) |
| `GET /soundfont.sf2` | der SoundFont für LIVE (ein Tag im Browser-Cache) |
| `WS /ws` | Ereignisse (siehe unten) und Chat |

`{name}` ist ein Song in URL-Form: `band` oder für einen Song im Film `nachtwald~01-vorspann`
(`SongConvertor` in `server.py` macht daraus die ID `nachtwald/01-vorspann`; ein Schrägstrich in der
URL ginge nicht, weil der Server `%2F` vor dem Routing entschlüsselt). Im Browser heißen Songs überall
mit ihrer ID; nur `songUrl()` in `core.js` setzt das `~` ein.

WebSocket, Server → Browser: `hello` (wie `/api/state`, mit `films`), `status`, `films_changed`, `song_added`, `song_removed`,
`song_changed`, `engrave_started`, `song_updated` (Vorschau fertig oder Fehler mit Zeile/Spalte),
`master_started`, `master_log`, `master_done`, `master_updated`, `chat_state`, `chat_delta`,
`chat_message`, `chat_tool`, `chat_done`, `chat_error`, `pong`.
Browser → Server: `chat.send {text, context}`, `chat.stop`, `chat.reset`, `ping`.

## Chat und Kindersicherung

Der Chat nutzt das [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/python) mit dem
Claude-Code-Systemprompt und lädt `CLAUDE.md` → `AGENTS.md`, verhält sich also wie Claude Desktop.
Dazu kommt ein Studio-Hinweis (kein `--open`, kurze Antworten, Kontextzeile `[Studio: …]` mit
Song, angeklickter Note und Mischpult).

**Keine Shell.** Claude bekommt im Studio kein Bash. Erlaubt sind nur:

- Lesen und Suchen im Repo (Read, Glob, Grep; Pfade außerhalb werden abgelehnt),
- Schreiben von `songs/<name>.ly` und `songs/<film>/<name>.ly` (Write, Edit; klein, ohne Umlaute
  und Leerzeichen; ein Film darf nicht heißen wie ein Einzelstück und umgekehrt) und der Filmmappe
  `songs/<film>/film.md` (nur Text, höchstens 20 kB). Geprüft wird der aufgelöste Pfad: Ein
  verlinkter Filmordner zählt nicht,
- die **Studio-Werkzeuge** aus `actions.py`, als Werkzeuge eines eigenen MCP-Servers im selben
  Prozess (`create_sdk_mcp_server`, Name `studio`). Claude ruft sie mit vollem Namen auf
  (`mcp__studio__render_song` …); Studio-Hinweis und `AGENTS.md` nennen sie so, ein Test prüft das:

| Werkzeug | macht | Parameter |
|---|---|---|
| `render_song` | `uv run render <song>` (MP3 + PDF) | `song`, optional `lufs` (−30 … −6) |
| `save_take` | in der Werkstatt `git add` + `git commit` nur dieser Datei (bei einem Song im Film dazu seine `film.md`) | `song`, `message` |
| `song_history` | `git log` der Werkstatt, für einen Song oder alle | optional `song`, `count` (1–50) |
| `song_diff` | `git diff` eines Songs, ungesichert oder gegen eine Version | `song`, optional `revision` |
| `old_song_version` | `git show <revision>:<song>.ly` | `song`, `revision` |
| `check_setup` | `uv run check --no-download` | – |

Jedes Werkzeug startet genau ein Programm mit einer Argumentliste, die `actions.py` selbst baut
(`subprocess.run([...])`, kein `bash -c`). Es gibt also keinen Befehlstext mehr, den man wie bash
lesen müsste: Pipes, `;`, `#`, `$(…)`, Platzhalter oder Zeilenumbrüche in einer Commit-Nachricht
sind einfach Text. Geprüft werden nur die Parameter: `song` muss ein vorhandener Song in `songs/`
sein (im Film als `<film>/<name>`), `revision` ist `HEAD`, `HEAD~2`, `HEAD^` oder eine Commit-Nummer (nie etwas, das git als Option
liest), `save_take` committet mit `-- <song>.ly` nur diese Datei (im Film plus
`<film>/film.md`), auch wenn anderes vorgemerkt ist.

**Werkstatt.** Die vier Verlaufs-Werkzeuge arbeiten nicht im Code-Repo, sondern in der Werkstatt
(`werkstatt.py`): ein eigenes Git mit dem Ordner `.werkstatt/` und `songs/` als Arbeitsordner
(`git --git-dir=../.werkstatt --work-tree=.`, aufgerufen in `songs/`). Sie hat kein GitHub dahinter.
Das Code-Repo ignoriert eigene Songs (`.gitignore`: `songs/*`; die Beispiele und `songs/test/` sind
schon eingecheckt und bleiben es). So landen Songs nie mehr auf einem Feature-Branch oder in einem
PR, und die Kinder behalten trotzdem „die Version von gestern“.
- Sie entsteht beim ersten Sichern oder Nachschauen, mit allen Songs, wie sie gerade sind
  („Werkstatt eröffnet …“). Der Song, der dabei gesichert wird, bekommt seinen eigenen Commit mit
  seiner Nachricht. Sie braucht nur das Programm Git, kein geklontes Repo: Auch ein ZIP-Download
  hat einen Verlauf.
- Sie nimmt nur `.ly` und `film.md` auf (`.werkstatt/info/exclude`). Die `.gitignore` des Code-Repos
  liegt außerhalb ihres Arbeitsordners und gilt für sie nicht.
- Commit-Signaturen sind dort aus (`commit.gpgsign=false`), ohne Git-Namen unterschreibt
  „Klangbrücke-Studio“. Den Ordner `.werkstatt/` liest der Chat nicht (wie `.git`).
- Im Terminal: `uv run sichern <song|film> "<nachricht>"`, `uv run verlauf [<song> [<version>]]`.
- Git überschreibt ignorierte Dateien ohne Rückfrage, etwa beim Wechsel auf einen alten Branch, auf
  dem ein Song gleichen Namens eingecheckt war. Was in der Werkstatt gesichert ist, bleibt dort.
- Eigene Songs, die vor der Werkstatt schon im Code-Repo eingecheckt waren, bleiben dort, bis ein
  Erwachsener sie mit `git rm --cached` herausnimmt. Ihr alter Verlauf steht nur im Code-Repo.
Vorher gab es eine Positivliste für Shell-Befehle; die musste bash nachahmen, und jede Abweichung
war eine Lücke (zuletzt `#` als Kommentar, siehe #11). Deshalb ist die Shell ganz weg.

Die Prüfung läuft zweimal: ein PreToolUse-Hook lehnt ab (greift auch, wenn eine Einstellung etwas
automatisch erlauben würde), `can_use_tool` erlaubt nur Geprüftes. `strict_mcp_config` sorgt dafür,
dass nur der Studio-Server geladen wird, keine MCP-Server aus Einstellungsdateien.
Rückfragen an das Kind gibt es nicht. Abgelehntes erscheint als gedämpfter Chip „gesperrt“ (für das
Kind kein Fehler: Claude nimmt dann den erlaubten Weg). Der Grund nennt Claude genau diesen Weg
(z. B. bei Bash die Liste der Studio-Werkzeuge). Eingabe und Grund stehen im Verlauf und in der
Technik-Ansicht. Bei Write/Edit prüft `lysafe` die ganze Datei, wie sie danach aussähe, nicht nur den
eingefügten Ausschnitt (`Sekunden"` allein sähe aus wie ein Text ohne Anfang); steht der zu
ersetzende Text nicht wörtlich in der Datei, wird das Edit abgelehnt.
Web, Subagenten und Notebooks sind ganz abgeschaltet, ein Gespräch hat höchstens 40 Schritte.
Glob- und Grep-Muster dürfen nicht absolut sein und kein `..` enthalten, auch nicht in `{…,…}`.

**Sandbox (nur Linux).** Ist `bubblewrap` installiert, startet `render` und die Vorschau LilyPond
über `sandbox.py` in `bwrap`: kein Netz, keine Prozesse oder IPC nach außen, leere Umgebung (keine
API-Keys, Meldungen immer englisch). Eingebunden wird nur, was LilyPond braucht (eine Positivliste):
`/usr` und `/etc` nur lesbar, LilyPonds eigene Installation, bei der Vorschau `studio-settings.ly`,
und als einziges beschreibbar der Arbeitsordner dieses Laufs. Home-Ordner, `/srv`, `/var`, `/opt`,
`/run` und das Repo mit `.git` gibt es darin gar nicht. LilyPond bekommt die geprüften Bytes als
Kopie in diesem Ordner (keine Lücke zwischen Prüfen und Lesen, auch ohne Sandbox). Zurück kommen nur
die erwarteten Dateien (`<name>.pdf`, `.midi`, `.cropped.svg`), und nur als normale Datei:
`sandbox.take()` öffnet ohne Links zu folgen und mit Größengrenze, ein untergeschobener Symlink
(z. B. auf `~/.ssh/…`), eine FIFO oder eine Riesendatei gilt als fehlgeschlagener Lauf.
Ubuntu erlaubt Benutzer-Namensräume nur dem installierten `/usr/bin/bwrap` (AppArmor-Profil); ein
selbst entpacktes `bwrap` reicht dort nicht. Fehlt bubblewrap oder startet es nicht, läuft LilyPond
ohne Sandbox weiter, `uv run check` und Technik → System zeigen das; ein fehlgeschlagener Test wird
nicht gemerkt, der nächste Lauf versucht es wieder. Windows und macOS: keine Sandbox (keine
Feature-Parität, siehe README). `tests/test_sandbox.py` prüft die Wände mit echten Prozessen, einem
Song mit `#(system …)` und untergeschobenen Links; die CI installiert dafür bubblewrap.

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
Die Regeln stehen in `chat.py` (`check_tool`), `actions.py` (`problem`), `lysafe.py` und `server.py`
(`LocalOnly`). Die Tests dazu: `tests/test_chat_policy.py`, `tests/test_studio_actions.py`, `tests/test_lysafe.py`,
`tests/test_server_local_only.py`; `uv run pytest` lässt alles laufen. Wer eine Regel lockert,
ergänzt dort den erlaubten Fall **und** die nächstliegende gefährliche Variante.

Verlauf und Sitzung liegen in `output/.studio/chat.json`; „Neues Gespräch“ (rechter Arm) beginnt
ein frisches Gespräch, „Stopp“ unterbricht Claude. Die blaue Pill „+ Neuer Song“ über der Songliste
beginnt ebenfalls ein frisches Gespräch und füllt „Neuer Song: “ ins Eingabefeld, in einem Film
„Neuer Song für „…“: “ mit dem Film als Bezug; Nachrichten, die mit „Neuer Song“ oder „Neuer Film“
anfangen, schicken den offenen Song nicht als Bezug mit. „+ Neuer Film“ (letzter Eintrag der
Filmliste) legt einen Film direkt an (siehe „Filme“) und beginnt dann ein frisches Gespräch für
sein erstes Stück. Modell: standardmäßig Opus
(`DEFAULT_MODEL` in `chat.py`), ein anderes über die Umgebungsvariable `STUDIO_MODEL`
(z. B. `STUDIO_MODEL=sonnet uv run studio`).

**Kontingent:** Mit Claude-Abo meldet das SDK nach einer Anfrage ein `RateLimitEvent`; im Rohfeld
`unifiedWindows` steht der Verbrauch des 5-Stunden- und des Wochenfensters (0–1) mit dem Zeitpunkt,
an dem es neu beginnt. Das Studio zeigt beides unter dem Kopf „Gespräch“ (Tooltip: Rücksetzzeiten,
Stand) und ausführlich unter Technik → Claude. Ist ein Fenster zu `100 − STUDIO_RESERVE` Prozent
verbraucht (Standard 25 → ab 75 %), nimmt der Chat keine neuen Nachrichten an, bis das Fenster neu
beginnt; eine laufende Antwort wird nicht abgebrochen. Das Event kommt nur nach der ersten Anfrage
einer Sitzung und bei Änderungen: Ist der Stand älter als 10 Minuten, verbindet sich der Chat vor
der nächsten Runde neu (gleiche Sitzung). Der Stand liegt mit in `chat.json`, damit die Pause auch
einen Neustart übersteht. Mit API-Key gibt es keine Fenster, dann steht dort nur „API-Key“.
Code: `studio/limits.py`, Tests: `tests/test_chat_limits.py`.

**Anmeldung:** Das SDK nutzt den vorhandenen Claude-Code-Login dieses Computers oder
`ANTHROPIC_API_KEY`; ist der Key gesetzt, hat er Vorrang und jede Anfrage kostet API-Guthaben
(siehe README, „Claude-Chat: Anmeldung und Kosten“). Für den privaten Gebrauch reicht der Login. Wer das Studio an Schulen oder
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

Nachgetestet (28. November 2026, Linux, Chrome): 2560 × 1440, 1920 × 1080, 1366 × 768, 1280 × 800, 1024 × 700
(Chat ein- und ausgeklappt), Hinweis unter 900 px; Abspielkopf in `schelm` und `romantik` (Tempo-
und Tonartwechsel); Code-Ansicht springt beim Umschalten zur Auswahl und bleibt nach einer
Änderung von außen stehen; MP3-Download (`Band.mp3`); Rückfrage beim Master mit verstelltem
Mischpult; Chat „Schneller“ an einem Test-Song: 4 Werkzeuge, keine Sperre, alles auf Deutsch,
Hinweis auf „MP3 herunterladen“.

**Nicht getestet:** Windows und macOS (Startdateien, Ports, Unterprozesse), Firefox und Safari,
Touch-Bedienung. Fenstergrößen 1920 × 1080, 1366 × 768, 1280 × 800 und 1024 × 700 sind im
Browser durchgesehen (siehe unten).

## Filme

Ein Film ist ein Ordner `songs/<film>/` mit Stücken und optionaler Filmmappe `film.md` (siehe
AGENTS.md, „Filme“). Die Songliste zeigt immer **nur einen Film** (`static/js/songlist.js`, Zustand
in `core.js`: `project()`, `setProject()`). Die Einzelstücke (Songs direkt in `songs/`, auch die
Beispiele) zählen dabei als eigener Eintrag „Einzelstücke“.

- **Film-Balken** über „+ Neuer Song“: Titel des gewählten Films (erste `# `-Zeile der `film.md`,
  sonst der Ordnername) und Zahl seiner Stücke; die Zahl im linken Arm ist dieselbe. Ein Klick macht
  aus der Songliste die **Filmliste**: alle Filme, dann etwas abgesetzt „Einzelstücke“, zuletzt
  „+ Neuer Film“, jeweils mit Zahl der Stücke und dem Anfang der Handlung als Tooltip; der gewählte
  Film ist hell und trägt links einen Punkt. Solange die Liste offen ist, tritt „+ Neuer Song“ zur
  Seite, und die Liste hängt wie eine LCARS-Klammer in Balkenfarbe am Balken (`.film-menu`). Ein
  Klick auf einen Film wechselt dorthin, Esc oder ein zweiter Klick auf den Balken schließt die
  Liste. Mit der Tastatur geöffnet, steht der Fokus gleich auf dem gewählten Film.
- **Gemerkt im Browser** (`localStorage`): der gewählte Film (`project`) und pro Film der zuletzt
  offene Song (`lastIn`). Beim Wechsel öffnet das Studio diesen Song, sonst den zuletzt geänderten.
  Beim Start bleibt es im gemerkten Film (mit „Folgen“ dort beim zuletzt geänderten Song).
- **Der offene Song gehört immer zum gewählten Film.** Springt „Folgen“ zu einem Song in einem
  anderen Film (Claude arbeitet dort), wechselt der Film mit, und der Balken blinkt kurz.
- **Leerer Film** (z. B. frisch angelegt): kein offener Song. Die Liste zeigt eine gestrichelte
  Platzhalter-Zeile „01 · Erstes Stück“, die Bühne statt Partitur und Code eine Hinweiskarte mit
  eigenem Knopf „+ Neuer Song“ (`body.no-song`, `#stage-empty`), Mischpult und Ticker sind leer, die Schnellknöpfe („Schneller“ …) gesperrt. Eine Nachricht an Claude trägt dann den Film als
  Bezug (`context.film`), der Chip über dem Eingabefeld zeigt „Film · …“.
- **„+ Neuer Song“** beginnt in einem Film ein frisches Gespräch „Neuer Song für „…“: “ und schickt
  den Film als Bezug mit; die Kontextzeile sagt Claude dann, in welchen Ordner das Stück gehört. In
  den Einzelstücken entsteht wie bisher ein Einzelstück. Ist ein Song aus einem Film offen, nennt die
  Kontextzeile den Film, und der Kopf über der Partitur zeigt „Film: …“.

**„+ Neuer Film“** (`static/js/newfilm.js`) öffnet einen kleinen Dialog: Titel, „Worum geht es?“
und Stimmungsknöpfe (mehrere gehen). Alles ist freiwillig, und das steht oben im Dialog: Ein Klick
auf „Anlegen“ mit leeren Feldern macht „Film 1“ (Ordner `film-1`), dann „Film 2“ usw. Der Server
(`POST /api/films` → `tools.create_film`) bildet den Ordnernamen aus dem Titel (`film_slug`: klein,
Umlaute ausgeschrieben, sonst nur `a-z0-9-`; belegt oder gleich einem Einzelstück → `-2`, `-3` …),
macht aus allem eine Zeile Text (Titel höchstens 60, Handlung 600 Zeichen) und schreibt die
`film.md` nach der Vorlage in AGENTS.md. Was fehlt, steht dort als `noch offen`, eine fehlende
Handlung als freundlicher Satz, dass man sie ergänzen kann, aber nicht muss. Danach zeigt die
Songliste den neuen, noch leeren Film, und der Chat beginnt wie bei „+ Neuer Song“ das erste Stück. Der Knopf braucht nur die
Verbindung zum Server, nicht Claude.

**Die Filmmappe geht immer mit:** Betrifft eine Nachricht einen Film (offener Song aus dem Film,
„+ Neuer Song“ in einem Film oder ein Film ohne Stücke), setzt `chat.py` (`film_brief`) den Inhalt der `film.md` unter die Zeile `[Studio: …]`,
zwischen `--- Filmmappe songs/<film>/film.md … ---` und `--- Ende Filmmappe ---`, gekürzt ab
6000 Zeichen (`FILM_BRIEF_MAX`). Der Chatverlauf zeigt nur, was das Kind geschrieben hat. Laut
Studio-Hinweis legt Claude, was `noch offen` ist, beim ersten Stück fest und trägt es in die Mappe
ein, und es fragt nicht extra danach.

Intern heißt jeder Song mit seiner ID (`band`, `nachtwald/01-vorspann`). Vorschau, Lock und
Arbeitsordner benutzen die flache Form mit `~` (`output/.studio/nachtwald~01-vorspann/`), damit
zwei Filme mit einem `01-vorspann` sich nie in die Quere kommen. Tests: `tests/test_films.py`
(CLI) und `tests/test_studio_films.py` (Studio).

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
  `lysafe.py` ist eine Prüfung, keine Sandbox. Unter Linux läuft LilyPond zusätzlich in bubblewrap
  (`src/filmmusik/sandbox.py`); unter Windows und macOS gibt es keine Sandbox.

## Bewusst nicht in v1

Bild zum Ton (Video-Sync, Marker), Takes/A-B-Vergleich aus Git,
Mehrbenutzer-/Klassenzimmer-Modus, Szenen-Formular.
