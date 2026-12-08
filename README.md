# KI-Filmmusik-Generator

Kurze Filmmusik (ca. 10–60 Sekunden) für eigene Filme: Du beschreibst Claude die
Szene, Claude schreibt die Noten, und daraus entstehen **Notenblatt (PDF)** und
**fertige MP3** für den Video-Editor. Läuft auf **Windows, macOS und Linux**.

[![Das Studio „Klangbrücke“: links die Songliste, in der Mitte Partitur mit Abspielkopf und der passende Code, rechts der Chat mit Claude, unten Transport und Mischpult](docs/studio.jpg)](docs/studio.jpg)

*Das Studio „Klangbrücke“ im Browser: Ein Klick auf eine Note im Fagott zeigt die Codezeile,
Claude erklärt im Chat, warum die Stelle so frech klingt, und der Abspielkopf läuft beim
Anhören durch die Noten.*

```
songs/abenteuer.ly  ──LilyPond──▶  output/abenteuer.pdf   (Noten zum Anschauen)
                    └────────────▶  MIDI ──FluidSynth + SoundFont──▶ WAV
                                    ──ffmpeg (Lautstärke + Limiter)──▶ output/abenteuer.mp3
```

Die Quelle ist immer die `.ly`-Datei in `songs/`. Sie ist ein Textfile mit Noten
und Kommentaren. Alles in `output/` wird daraus erzeugt und nicht eingecheckt.

**Mehrere Stücke für einen Film?** Dann bekommt der Film einen eigenen Ordner, und die MP3s
landen gesammelt in einem Ordner für das Videoprogramm. Die optionale Filmmappe `film.md`
erzählt Claude, worum es im Film geht und wie alles klingen soll:

```
songs/nachtwald/film.md          (optional: Handlung, Klang für alle Stücke)
songs/nachtwald/01-vorspann.ly  ──▶  output/nachtwald/01-vorspann.mp3 + .pdf
songs/nachtwald/02-jagd.ly      ──▶  output/nachtwald/02-jagd.mp3 + .pdf
```

Sag Claude einfach „Ich mache einen neuen Film“ oder klick im Studio auf den Film-Balken über der
Songliste und dort auf „+ Neuer Film“. Das legt Ordner und Filmmappe sofort an; Titel, Handlung und
Stimmung kann man dort eintragen, muss aber nicht. Das Studio zeigt immer nur die Stücke des
gewählten Films; über denselben Balken wechselst du zwischen deinen Filmen. Im Studio bekommt Claude
die Filmmappe bei jeder Nachricht zu diesem Film mit.
Zum Reinhören ohne Einrichtung liegen fertige MP3s und PDFs der Beispielsongs in `examples/`,
jeweils mit dem Prompt, aus dem sie entstanden sind (`.txt`).

## Für Kinder: so geht's

1. Öffne den Ordner in **Claude** (Claude Desktop, Tab „Code“).
2. Schreib einfach „Hallo“. Claude prüft, ob alles bereit ist, und erklärt dir, was geht.
3. Beschreib deine Szene, zum Beispiel:
   *„Mach mir 20 Sekunden spannende Orchestermusik für eine Verfolgungsjagd.“*
4. Claude schreibt die Noten, macht daraus eine MP3 und spielt sie dir vor.
5. Die MP3 liegt im Ordner `output/`. Zieh sie in dein Videoprogramm.
6. Gefällt dir etwas nicht? Sag es: *„Schlagzeug lauter, und am Ende soll es ruhig werden.“*
   Oder öffne die `.ly`-Datei in `songs/` und probier selbst etwas aus. Die Kommentare
   (Zeilen mit `%`) erklären, was wo ist.

## Das Studio „Klangbrücke“

Eine Studio-Oberfläche im Browser, im Look eines Raumschiff-Computers: Partitur, Code, Spuren,
Mischpult und Player zeigen live, was gerade entsteht, und rechts kann man direkt mit Claude
schreiben. Starten per Doppelklick auf **`Studio starten`** (`.cmd` für Windows, `.command` für
macOS, `studio-starten.sh` für Linux) oder mit `uv run studio`.

- Klick auf eine Note in der Partitur zeigt die passende Zeile im Code (und umgekehrt).
- LIVE spielt die Noten sofort ab, ein Abspielkopf läuft durch die Partitur, mit Mischpult
  (leiser, stumm, solo, links/rechts). MP3 spielt die fertige Datei für den Film.
- „MP3 herunterladen“ holt die fertige Musik für das Videoprogramm.
- Claude-Chat mit Kindersicherung: Claude darf dort nur Songs schreiben und rendern.

Mehr dazu: [docs/studio.md](docs/studio.md).

### Claude-Chat: Anmeldung und Kosten

Der Chat im Studio braucht Claude (über das Claude Agent SDK, das im Hintergrund Claude Code
startet). Partitur, Code, Mischpult und Player funktionieren auch ohne.

- **Mit Claude-Abo (Pro/Max):** Ist Claude Code auf dem Computer angemeldet, nutzt der Chat diesen
  Login. Es kostet nichts extra, zählt aber gegen die Nutzungsgrenzen des Abos.
- **Kontingent und Reserve:** Unter „Gespräch“ zeigt das Studio klein das Modell und wie viel
  vom 5-Stunden- und vom Wochenlimit des Abos schon verbraucht ist (gilt für das ganze Konto,
  also auch für Claude Code und claude.ai). Ab **75 %** eines der beiden macht der Chat Pause, bis
  das Fenster neu beginnt, damit für die Erwachsenen etwas übrig bleibt. Die Reserve stellt man
  mit `STUDIO_RESERVE` ein: `STUDIO_RESERVE=40 uv run studio` pausiert schon ab 60 %,
  `STUDIO_RESERVE=0` nur an der echten Grenze von Anthropic.
- **Mit API-Key:** Ist die Umgebungsvariable `ANTHROPIC_API_KEY` gesetzt, hat sie **Vorrang vor
  dem Abo**, und jede Nachricht kostet API-Guthaben. Wer das nicht will, startet das Studio ohne
  diese Variable.
- **Modell:** Standard ist **Opus**. Sonnet braucht deutlich weniger und reicht für Änderungen
  sicher; ob es neue Songs genauso gut schreibt, ist noch nicht getestet. Ausprobieren mit
  `STUDIO_MODEL=sonnet uv run studio`.
- **Was eine Nachricht kostet:** Mit dem Schalter „Technik“ zeigt der Chat nach jeder Antwort
  den Betrag, den das SDK meldet. Das ist der API-Preis derselben Anfrage, beim Abo nur ein
  Richtwert. Eine kleine Änderung (z. B. „schneller“) braucht mehrere Schritte und lag im Test
  mit Opus bei etwa 0,85 $, mit Sonnet deutlich darunter.
- **Weitergeben:** Für den eigenen Gebrauch reicht der eigene Login. Wer das Studio für andere
  einrichtet (Schule, Verein), prüft die Bedingungen von Anthropic für Produkte mit dem Agent
  SDK; dort ist in der Regel ein eigener API-Key vorgesehen.

## Für Erwachsene: Einrichtung

Einmal pro Computer, ca. 10 Minuten. Das meiste erledigt Claude beim ersten „Hallo“ selbst.

1. **Claude Desktop** installieren und anmelden (https://claude.ai/download).
2. **Repo holen:** `git clone https://github.com/haraldschilly/ai-movie-score.git`,
   oder auf GitHub „Code → Download ZIP“ und entpacken. Den Verlauf der eigenen Songs gibt es
   in beiden Fällen, wenn Git installiert ist.
3. Den Ordner in Claude Desktop im Tab „Code“ öffnen und „Hallo“ schreiben. Claude
   - installiert bei Bedarf **uv** (fragt vorher),
   - lädt LilyPond und ffmpeg (`uv sync`), den SoundFont und unter **Windows** auch FluidSynth,
   - sagt Bescheid, wenn etwas einen Erwachsenen braucht.
4. Nur auf **macOS** und **Linux** muss FluidSynth mit Admin-Rechten installiert werden:
   - macOS: Homebrew (https://brew.sh), dann `brew install fluid-synth`
   - Linux: `sudo apt install fluidsynth`
5. Nur **Linux**, empfohlen: `sudo apt install bubblewrap`. Dann läuft LilyPond in einer Sandbox
   (siehe unten). `uv run check` zeigt in der Zeile „Sandbox“, ob sie aktiv ist.

> [!WARNING]
> **Windows und macOS: keine Sandbox.** Eine `.ly`-Datei ist ein kleines Programm: LilyPond kann
> darin Code ausführen. Vor jedem Rendern prüft das Projekt jeden Song und lehnt alles ab, was Code
> starten oder Dateien woanders schreiben könnte (`lysafe.py`). Unter **Linux** läuft LilyPond
> zusätzlich in einer Sandbox (bubblewrap): ohne Netz, ohne Zugriff auf den Home-Ordner, schreiben
> darf es nur in den Ausgabeordner. Unter **Windows und macOS gibt es diese zweite Schutzschicht
> nicht**, dort schützt nur die Song-Prüfung. Songs aus fremden Quellen (Internet, Freunde) deshalb
> erst ansehen oder auf einem Linux-Rechner rendern.

Selbst prüfen oder ohne Claude rendern (in einem Terminal im Repo-Ordner):

```bash
uv run check                 # ist alles da? lädt fehlende Teile
uv run render                # alle Songs
uv run render band --open    # songs/band.ly rendern und abspielen
uv run render nachtwald      # alle Stücke des Films songs/nachtwald/
uv run studio                # Studio-Oberfläche im Browser
uv run sichern band "band: schneller"   # eine Version im Verlauf ablegen
uv run verlauf band          # die gesicherten Versionen von songs/band.ly
```

Eigene Songs bleiben auf dem eigenen Computer. Git ignoriert sie im Repo (`.gitignore`), eingecheckt
sind nur die Beispiele. Ihren Verlauf hat die **Werkstatt** (`.werkstatt/`), ein eigenes kleines
Git nur für `songs/`, das nie zu GitHub geht. Claude und das Studio sichern dort nach jedem
gelungenen Stück.

uv von Hand installieren: Windows (PowerShell)
`powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`,
macOS/Linux `curl -LsSf https://astral.sh/uv/install.sh | sh`.

## Beispiele

- `songs/abenteuer.ly`: Orchester (Flöte, Horn, Streicher, Pauken), d-Moll, heldenhaft
- `songs/band.ly`: Band (Klavier, Gitarre, Bass, Schlagzeug), G-Dur, fröhlich
- `songs/romantik.ly`: 30 s kitschige Liebesmusik, Geigen und Harfe, mit Halbton-Rückung
- `songs/messer.ly`: 22 s Horror im Hitchcock-Stil, schrille Geigenstiche, Tremolo, Pauken
- `songs/fruehstueck.ly`: 30 s ruhiger Morgen, Flöte, Gitarre, Pizzicato „Obst schneiden“

## Noten in LaTeX

Die `.ly`-Dateien lassen sich mit dem Paket
[`lyluatex`](https://ctan.org/pkg/lyluatex) direkt einbinden (mit `lualatex` kompilieren).
Achtung: Dabei ruft LaTeX LilyPond ohne die Sicherheitsprüfung von `render` auf (`lysafe.py`);
nur für Songs verwenden, denen du vertraust (z. B. selbst geschriebene oder geprüfte):

```latex
\usepackage{lyluatex}
...
\lilypondfile{songs/abenteuer.ly}
```

Alternativ das erzeugte PDF mit `\includegraphics` einbinden.

## Hintergrund

Warum das Repo so aufgebaut ist (Werkzeugvergleich, Mastering, Strudel und KI-Musikgeneratoren
als Alternativen, offene Punkte): siehe [docs/](docs/README.md).

## Lizenz

- **Code** (alles außer den Musikstücken): [Apache License 2.0](LICENSE).
- **Musikstücke**: die Songs in `songs/` (`.ly`) und die fertigen Beispiele in `examples/`
  (MP3, PDF, Prompts) stehen unter [CC BY 4.0](LICENSE-CC-BY-4.0.txt). Ihr dürft sie frei
  verwenden, auch in euren Filmen, wenn ihr die Quelle nennt, zum Beispiel:
  „Musik: KI-Filmmusik-Generator (github.com/haraldschilly/ai-movie-score), CC BY 4.0“.
- Mitgelieferte Fremdteile behalten ihre eigene Lizenz (die jeweilige `LICENSE`-Datei liegt daneben).
  Der SoundFont *GeneralUser GS* ist nicht im Repo; er wird beim Einrichten geladen und hat eine
  eigene Lizenz, die das Verwenden der damit gerenderten Musik erlaubt.
