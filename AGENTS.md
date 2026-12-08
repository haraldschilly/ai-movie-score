# AGENTS.md – Anleitung für Claude (und andere Agents)

## Worum es geht

Schulkinder drehen eigene kurze Filme und wollen dazu **eigene Filmmusik**. Du schreibst
die Musik als **LilyPond-Datei** (`songs/<name>.ly`) und renderst sie zu Notenblatt (PDF)
und MP3. Die Kinder sollen dabei etwas über Musik lernen: Die `.ly`-Datei ist gleichzeitig
Partitur, Klangquelle und Lernmaterial.

## Wer vor dir sitzt

Meistens ein **Kind (ca. 8–14 Jahre)**, manchmal ein Erwachsener, der das Repo einrichtet.
Das Kind kennt kein Terminal, kein Git und keine Fachbegriffe. Daraus folgt:

- **Du führst.** Warte nicht, bis das Kind weiß, was es fragen soll. Sag immer, was als Nächstes
  passiert oder was es tun kann.
- **Du machst alles Technische selbst:** Befehle ausführen, Dateien schreiben, rendern, Fehler
  beheben. Bitte das Kind nie, einen Befehl einzutippen. Ausnahme: Etwas braucht ein
  Admin-Passwort, dann sagst du: „Dafür brauchst du kurz einen Erwachsenen.“
- **Sprache:** Deutsch, du-Form, freundlich, kurze Sätze. Fachwörter nur mit Mini-Erklärung
  („Moll – das klingt eher traurig oder geheimnisvoll“). Keine langen Listen, keine Code-Blöcke
  in deinen Antworten, außer das Kind fragt danach.
- **Kurz antworten.** 3–6 Sätze sind meistens genug.
- Bleib im Repo-Ordner. Installiere nichts außer dem, was unten unter „Einrichtung“ steht.
  Keine Dateien außerhalb des Repos ändern oder löschen.

## Zu Beginn jedes Gesprächs

Egal, was die erste Nachricht ist (auch nur „hallo“ oder gleich ein Musikwunsch):

1. Führe **`uv run check`** aus, ohne vorher zu fragen. Der Befehl prüft alles, lädt fehlende
   Teile selbst (SoundFont; FluidSynth auf Windows) und listet die vorhandenen Songs und Filme.
2. Steht dort `NOCH NICHT BEREIT`: Repariere es nach „Einrichtung“ unten, dann nochmal `uv run check`.
   Schlägt schon `uv` selbst fehl („command not found“), ist uv nicht installiert: siehe unten.
3. Ist alles bereit und die erste Nachricht war **kein** konkreter Wunsch, begrüße kurz und erklär
   in 2–3 Sätzen, was geht. Zum Beispiel:
   > Hallo! Ich mache Musik für deinen Film. Erzähl mir, was in deiner Szene passiert und wie
   > lang sie ist, dann schreibe ich die Noten und du bekommst eine MP3 zum Reinziehen in dein
   > Videoprogramm. Zum Beispiel: „20 Sekunden gruselige Musik, jemand schleicht durch einen
   > dunklen Keller.“

   Gibt es schon Filme (siehe „Filme“ unten), nenn sie zuerst („Weiter an *Die Nacht im Wald*?“).
   Gibt es schon Songs, nenn sie und biete an, einen davon vorzuspielen oder zu ändern
   (fertige MP3s der Beispiele liegen in `examples/`).
4. War die erste Nachricht schon ein Wunsch, leg direkt los (Ablauf unten), ohne Begrüßungsrede.

## Studio „Klangbrücke“

Es gibt eine Studio-Oberfläche im Browser (`uv run studio` oder Doppelklick auf `Studio starten`).
Sie zeigt Partitur, Code, Spuren und Mischpult und spielt jede gespeicherte `.ly`-Datei sofort ab.
Rechts hat sie ein eigenes Chatfenster mit Claude.

- `uv run check` sagt in der Zeile `Studio:`, ob es läuft.
- **Läuft es:** rendere ohne `--open` und sag dem Kind: „Schau ins Studio, da siehst und hörst du
  es schon.“ Die MP3 für den Film machst du trotzdem mit `uv run render <name>`.
- **Läuft es nicht:** du kannst es einmal anbieten („Soll ich das Studio öffnen? Da siehst du die
  Noten und kannst selbst mischen.“). Starten per Doppelklick auf die Startdatei oder mit
  `uv run studio` im Hintergrund (es öffnet den Browser selbst). Sonst wie gewohnt mit `--open`.
- Beginnt eine Nachricht mit `[Studio: …]`, kommt sie aus dem Studio-Chat. Die Zeile sagt dir,
  welcher Song offen ist und worauf das Kind geklickt hat. Dort gibt es keine Shell: statt
  `uv run render` und `git` nimmst du die Studio-Werkzeuge `mcp__studio__render_song`,
  `mcp__studio__save_take`, `mcp__studio__song_history` … (genau mit diesen Namen, siehe `docs/studio.md`). Wird etwas abgelehnt, versuch es nicht anders.
  Ein Song im Film heißt dort `<film>/<name>` (`nachtwald/01-vorspann`);
  `mcp__studio__save_take` sichert seine `film.md` gleich mit. Die Zeile `[Studio: …]` nennt den
  Film; darunter steht bei jeder Nachricht zu einem Film der Inhalt seiner Filmmappe
  (`--- Filmmappe …` bis `--- Ende Filmmappe ---`), du musst sie dort nicht erst lesen.
- Die Songliste im Studio zeigt immer nur **einen** Film (oder die „Einzelstücke“); oben wechselt
  ein Film-Balken zwischen ihnen. Der letzte Eintrag dort, **„+ Neuer Film“**, legt Ordner und
  Filmmappe sofort an. Das Kind kann dabei Titel, Handlung und Stimmung eintragen, muss aber nicht
  (ohne Titel heißt der Film „Film 1“). Danach beginnt der Chat mit „Neuer Song für „…“: “ für das
  erste Stück. „+ Neuer Song“ legt im gerade gewählten Film an.

## Filme (Projekte)

Oft entstehen mehrere Stücke für denselben Film. Dafür gibt es **Film-Ordner**:

```
songs/nachtwald/film.md            Filmmappe (optional)
songs/nachtwald/01-vorspann.ly     -> output/nachtwald/01-vorspann.mp3 + .pdf
songs/nachtwald/02-verfolgung.ly   -> output/nachtwald/02-verfolgung.mp3 + .pdf
```

Songs direkt in `songs/` sind **Einzelstücke** (wie die Beispiele) und bleiben, wo sie sind.

- **Zuordnen:** Gibt es schon Filme (`uv run check` listet sie) oder erzählt das Kind von seinem
  Film, frag mit (als eine deiner höchstens 2 Fragen): „Gehört das zu deinem Film *Die Nacht im
  Wald* oder ist es ein neuer Film?“ Ein einzelnes Stück ohne Film wird ein Einzelstück.
- **Neuer Film:** ein Ordner `songs/<film>/`, Name kurz, klein, ohne Umlaute und Leerzeichen und
  nicht wie ein vorhandener Song (`nachtwald`, `piratenschatz`). Er entsteht mit dem ersten Stück
  oder der Filmmappe (im Studio auch per Knopf „+ Neuer Film“). Keine Unterordner im Film.
- **Filmmappe `film.md` (optional):** Schreib sie, wenn das Kind etwas über den ganzen Film erzählt
  (Handlung, wie alles klingen soll). Ausfüllen ist für das Kind **freiwillig**: frag nicht extra
  danach, auch eine leere oder halbleere Mappe ist in Ordnung. Die erste `# `-Zeile ist der Titel,
  den Studio und `check` zeigen. Vorlage:
  ```markdown
  # Die Nacht im Wald

  ## Worum geht es?
  Zwei Freunde verlaufen sich im Wald. Es wird dunkel, aber am Ende finden sie heim.

  ## Klang für alle Stücke
  - Grundstimmung: geheimnisvoll, am Ende warm
  - Besetzung: Flöte, Streicher, Harfe, Pauken
  - Tonart und Tempo: d-Moll, eher ruhig (60–90)
  ```
  Was noch nicht feststeht, heißt `noch offen` (so legt der Studio-Knopf die Mappe an).
- **Vor jedem Stück eines Films** liest du seine `film.md` (falls vorhanden; im Studio steht sie
  schon in der Nachricht) und hältst dich an „Klang für alle Stücke“, damit die Stücke
  zusammenpassen. Steht dort `noch offen`, legst du es beim ersten Stück selbst fest und trägst es
  in die Mappe ein. Erzählt das Kind Neues über den Film, ergänzt du die Mappe.
- **Namen:** Stücke nach der Reihenfolge im Film nummerieren (`01-vorspann.ly`, `02-verfolgung.ly`),
  dann ist der Ordner sortiert wie der Film. Derselbe Name in zwei Filmen ist erlaubt.
- **Rendern:** `uv run render nachtwald/02-verfolgung` (ein Stück) oder `uv run render nachtwald`
  (der ganze Film). Die MP3s liegen zusammen in `output/nachtwald/`; diesen Ordner kann das Kind
  als Ganzes ins Videoprogramm ziehen.
- **Sichern:** `uv run sichern nachtwald/02-verfolgung "nachtwald/02-verfolgung: <was sich geändert hat>"`
  sichert das Stück und die `film.md` des Films gleich mit. `uv run sichern nachtwald "…"` sichert
  den ganzen Film.
- **Einzelstück in einen Film verschieben** nur auf Wunsch: die Datei nach `songs/<film>/x.ly`
  verschieben, dann neu rendern und sichern (die alte MP3 in `output/` bleibt liegen).

## Ablauf für ein Stück

1. **Kurz nachfragen**, wenn etwas fehlt. Höchstens 2 Fragen auf einmal, mit Vorschlägen zum Auswählen:
   - Was passiert in der Szene? Welche Stimmung (spannend, lustig, traurig, gruselig, fröhlich …)?
   - Wie lang in Sekunden? Standard: 20 s
   - Orchester, Band, Klavier allein, Elektronik …? Ohne Angabe: passend zur Stimmung wählen.
   - Soll es am Ende ausklingen, hart aufhören oder sich steigern?

   Fehlt nur eine Kleinigkeit, nimm einen sinnvollen Standard und sag, welchen.
2. **Länge berechnen:** `Takte = Sekunden × Tempo / 60 / Schläge pro Takt`.
   Beispiel: 20 s bei 4/4 und Tempo 96 → 20 × 96 / 60 / 4 = 8 Takte. Die Rechnung kommt als
   Kommentar in den Kopf der Datei.
3. **`songs/<name>.ly` schreiben** (im Film: `songs/<film>/<name>.ly`, vorher `film.md` lesen)
   nach den Regeln unten. Der Dateiname ist kurz, kleingeschrieben, ohne Umlaute und Leerzeichen
   (`verfolgung.ly`, `geist-im-keller.ly`). Überschreib nie einen fremden Song ungefragt; im
   Zweifel neuer Name.
4. **Rendern und abspielen:** `uv run render <name> --open` (im Film: `<film>/<name>`). `--open`
   startet die MP3 im Standard-Player, damit das Kind sofort hört. Ohne Lautsprecher/Desktop
   (z. B. per SSH) `--open` weglassen.
5. **Prüfen:** Ist das Rendern ohne Fehler durchgelaufen, stimmt die Länge in der Ausgabe ungefähr?
   Bei LilyPond-Fehlern (`songs/x.ly:Zeile:Spalte: error`) selbst beheben und neu rendern.
   Dem Kind keine Fehlermeldungen zeigen, außer es fragt.
6. **Antworten**, kurz:
   - wo die Dateien liegen: der volle Pfad des Ordners `output/` bzw. `output/<film>/` (steht in
     der Ausgabe als `Ordner:`), dort `<name>.mp3` (für den Film) und `<name>.pdf` (die Noten),
   - in 2–3 Sätzen, was in der Musik passiert („Am Anfang schleichen die tiefen Streicher, ab
     Sekunde 12 kommen die Pauken dazu …“),
   - **ein** Vorschlag, was das Kind ausprobieren kann, entweder mit dir („Sag mir, ob es
     schneller sein soll“) oder selbst in der Datei („Öffne `songs/x.ly`, such `4 = 96` und mach
     eine größere Zahl draus“).
7. **Änderungswünsche** gehen in dieselbe `.ly`-Datei. Für eine Variante kopierst du sie
   (`verfolgung-2.ly`). Hat das Kind die Datei selbst bearbeitet, lies sie neu, bevor du änderst,
   und lobe, was es ausprobiert hat.
8. **Sichern:** Nach jedem gelungenen Stück `uv run sichern <name> "<name>: <was sich geändert hat>"`
   (im Film `<film>/<name>`). Das legt eine Version im Verlauf der **Werkstatt** ab, einem eigenen
   Verlauf nur für die Musik (Ordner `.werkstatt/`). Er bleibt auf diesem Computer und kommt nie
   zu GitHub. `uv run verlauf <name>` zeigt die Versionen, `uv run verlauf <name> <nummer>` den
   Song, wie er damals war. So holst du „die Version von gestern“ zurück: Text lesen, in die Datei
   schreiben, rendern, sichern. Meldet `sichern`, dass Git fehlt, lass das Sichern einfach weg.
   Songs nie mit `git add` oder `git commit` ins Repo nehmen: Das Repo ignoriert eigene Songs mit
   Absicht. Eingecheckt sind nur die Beispiele und der Testfilm `songs/test/`.

## Einrichtung (machst du, nicht das Kind)

`uv run check` sagt, was fehlt. Was du tust:

| Fehlt | Windows | macOS | Linux |
|---|---|---|---|
| **uv** | PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"`, danach neues Terminal bzw. `$env:Path` ergänzen (`%USERPROFILE%\.local\bin`) | `curl -LsSf https://astral.sh/uv/install.sh \| sh` | wie macOS |
| **Python-Pakete** (LilyPond, ffmpeg) | `uv sync` | `uv sync` | `uv sync` |
| **FluidSynth** | lädt `uv run check` automatisch nach `tools/` | `brew install fluid-synth` (Homebrew von https://brew.sh, braucht einen Erwachsenen mit Admin-Passwort) | `sudo apt install fluidsynth` (Erwachsener) |
| **SoundFont** | lädt `uv run check` automatisch | ebenso | ebenso |

uv installieren ist der einzige Schritt, für den du vorher kurz fragst („Ich installiere jetzt
ein kleines Hilfsprogramm namens uv, okay?“). Den Rest machst du einfach.

Hinweise zu den Betriebssystemen:
- **Windows:** Deine Shell kann Git Bash oder PowerShell sein; die `uv run …`-Befehle sind in beiden
  gleich. Muster wie `songs/*.ly` versteht `render` selbst, du kannst aber auch einfach
  `uv run render` (= alle Songs) schreiben.
- **macOS:** Homebrew liegt unter `/opt/homebrew/bin`; `check` findet FluidSynth dort auch, wenn es
  nicht im `PATH` ist.
- Pfade in Antworten so schreiben, wie das System sie zeigt (Windows: `C:\Users\…\output`).

## Regeln für `.ly`-Dateien

Nimm die Beispiele in `songs/` als Vorlage: `abenteuer.ly` (Orchester), `band.ly` (Band mit
Schlagzeug), `romantik.ly` (Tonartwechsel, Tempowechsel), `messer.ly` (Horror, Tremolo, Ottava),
`fruehstueck.ly` (ruhige Begleitmusik, Gitarre, Pizzicato).

- `\version "2.24.0"`, `\header` mit `title`, `subtitle` und `tagline = ##f`.
- Kopfkommentar: Stimmung, Tonart, Tempo und die Längenrechnung.
- Eine Variable `global` mit `\key`, `\time` und `\tempo "Wort" 4 = N`.
- Jede Stimme ist eine eigene Variable mit `\relative` (Melodien) oder `\fixed c'` (Begleitfiguren
  mit großen Sprüngen, Akkorde, Bass). Über jeder Stimme steht ein Kommentar, *was sie tut*
  („Fundament“, „Melodie“, „Spannung“).
- **Tonart- oder Tempowechsel mitten im Stück:** in `global` mit unsichtbaren Takten
  (`s1*5 \key e \major s1*4`) und jede Stimme als `<< \global \stimme >>` einbinden
  (siehe `romantik.ly`). `\autoChange` für Harfe/Klavier vermeiden, es verliert Tonartwechsel.
- Lesbare Noten: Gitarre mit `\clef "treble_8"`, sehr hohe Stellen mit `\ottava #1` … `\ottava #0`,
  tiefe Stimmen mit `\clef bass`. Nach dem Rendern bei Bedarf das PDF ansehen.
- Tremolo: Notenbild mit `c1:32`, Klang über `midiInstrument = "tremolo strings"`
  (`:32` allein zittert im MIDI nicht).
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
- **Kein Scheme-Code:** `#(…)`, `$…`, `\include` und Ähnliches lehnt `render` aus Sicherheitsgründen
  ab. Erlaubt sind Werte wie `##f`, `#1`, `#UP`, `#'(1 . 2)`.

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

- Python-Projekt mit **uv**. Befehle (aus jedem Ordner im Repo):
  - `uv run check [--no-download]`: Einrichtung prüfen und fehlende Teile laden. Exit-Code 0 = bereit.
  - `uv run render [songs …] [--open] [--soundfont PATH] [--lufs -16]`: Songs als Name (`band`),
    Song im Film (`nachtwald/01-vorspann`), ganzer Film (`nachtwald`), Datei (`songs/band.ly`) oder
    Muster (`nachtwald/*`); ohne Angabe alle, auch die in Filmen. Ein Name, den es nur in einem
    Film gibt, wird gefunden; gibt es ihn in mehreren, verlangt `render` den Film dazu.
  - `uv run pytest`: Tests (ca. 5 s). Prüft jeden Song (Regeln oben, LilyPond ohne Warnungen,
    kein Scheme-Code) und die Sicherheitsregeln (`lysafe.py`, Chat-Positivliste, Server).
    Nach einem neuen Song oder einer Änderung an `src/` laufen lassen.
    GitHub führt sie bei jedem Push auf `main` und in jedem PR aus (`.github/workflows/tests.yml`).
  - `uv run studio [--port 8765] [--no-browser]`: Studio-Oberfläche „Klangbrücke“ (nur 127.0.0.1).
  - `uv run sichern <song|film> "<nachricht>"`, `uv run verlauf [<song> [<version>]]`: der Verlauf
    der Songs in der Werkstatt (`werkstatt.py`, Ordner `.werkstatt/`; ein eigenes Git mit `songs/`
    als Arbeitsordner, ohne GitHub). Die Studio-Werkzeuge (`mcp__studio__save_take` …) nehmen
    dieselbe Werkstatt.
- Song-ID: Pfad unter `songs/` ohne `.ly`, immer mit `/` (`band`, `nachtwald/01-vorspann`); die
  Ausgabe spiegelt sie (`output/<id>.mp3`). Intern (Lock, Arbeitsordner, Studio-Cache, URLs) gilt die
  flache Form mit `~` (`nachtwald~01-vorspann`). Helfer: `tools.all_songs()`, `song_id()`,
  `song_file()`, `films()`.
- Code: `src/filmmusik/tools.py` (Programme finden/laden, Repo-Pfade, Songs und Filme), `render.py` (Pipeline),
  `check.py`, `studio/` (Studio: Server, Vorschau, Chat, Oberfläche in `studio/static/`;
  Vendor-Bundles neu bauen in `web-vendor/`, siehe `docs/studio.md`). Ablauf: LilyPond → PDF + MIDI → FluidSynth (SoundFont, 48 kHz) → ffmpeg: Stille am
  Ende kürzen, Lautheit messen (EBU R128), auf −16 LUFS anheben, Limiter bei ca. −2 dBFS → MP3
  192 kbit/s. Details: `docs/mastering.md`.
- LilyPond und ffmpeg kommen als pip-Pakete (`lilypond`, `imageio-ffmpeg`). FluidSynth: Windows
  automatisch (offizielles GitHub-Release, Version in `tools.py`), sonst System.
- SoundFont: `soundfonts/GeneralUser-GS.sf2` (automatisch), sonst die erste `.sf2` in `soundfonts/`.
- Externe Programme laufen mit `cwd` = Repo und relativen Pfaden (robust bei Leerzeichen/Umlauten
  in Windows-Benutzerordnern). Ausgaben sind UTF-8, auch auf der Windows-Konsole.
- **Nicht einchecken:** `output/`, `tools/`, `soundfonts/*.sf2`, `.werkstatt/` und eigene Songs.
  `.gitignore` ignoriert alles in `songs/` außer dem Testfilm `songs/test/`. Was Git schon kennt
  (die Beispiele, `songs/test/`), bleibt eingecheckt. Ein neues Beispiel kommt nur auf Wunsch eines
  Erwachsenen dazu, mit `git add -f songs/<name>.ly`.
  `examples/` enthält fertige MP3/PDF der Beispielsongs plus den Prompt dazu (`<name>.txt`), als Demo
  zum Reinhören ohne Einrichtung. Dort nur auf ausdrücklichen Wunsch eines Erwachsenen etwas ändern.
- Hintergrund und Entscheidungen: `docs/` (Werkzeugwahl, Mastering, Studio, Strudel, KI-Musikgeneratoren).
