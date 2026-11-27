# ai-film-scores – Filmmusik mit Claude

Kurze Filmmusik (ca. 10–60 Sekunden) für eigene Filme: Du beschreibst Claude die
Szene, Claude schreibt die Noten, und daraus entstehen **Notenblatt (PDF)** und
**fertige MP3** für den Video-Editor.

```
songs/abenteuer.ly  ──LilyPond──▶  output/abenteuer.pdf   (Noten zum Anschauen)
                    └────────────▶  MIDI ──FluidSynth + SoundFont──▶ WAV
                                    ──ffmpeg (Lautstärke + Limiter)──▶ output/abenteuer.mp3
```

Die Quelle ist immer die `.ly`-Datei in `songs/`. Sie ist ein Textfile mit Noten
und Kommentaren. Alles in `output/` wird daraus erzeugt und nicht eingecheckt.

## So geht's

1. Repo in **Claude Desktop** (Code-Tab) oder Claude Code öffnen.
2. Szene beschreiben, zum Beispiel:
   *„Mach mir 20 Sekunden spannende Orchestermusik für eine Verfolgungsjagd.“*
3. Claude fragt kurz nach, schreibt `songs/verfolgung.ly` und rendert sie.
4. `output/verfolgung.mp3` in den Video-Editor ziehen.
5. Ändern lassen: *„Schlagzeug lauter, und am Ende soll es ruhig werden.“*
   Oder selbst in der `.ly`-Datei herumprobieren, die Kommentare erklären, was wo ist.

Von Hand rendern:

```bash
uv run render songs/abenteuer.ly
uv run render songs/*.ly          # alle auf einmal
```

## Einmalige Einrichtung

1. **uv** installieren: https://docs.astral.sh/uv/getting-started/installation/
2. **FluidSynth** installieren:
   - macOS: `brew install fluid-synth`
   - Windows: das aktuelle Release von https://github.com/FluidSynth/fluidsynth/releases
     entpacken und den `bin`-Ordner zum `PATH` hinzufügen
   - Linux: `sudo apt install fluidsynth`
3. Im Repo: `uv sync`

LilyPond und ffmpeg kommen automatisch über `uv` mit, für Mac, Windows und Linux.
Der SoundFont (*GeneralUser GS*, frei, ca. 30 MB) wird beim ersten Rendern nach
`soundfonts/` geladen. Du kannst auch jede andere `.sf2`-Datei dort hineinlegen.

## Beispiele

- `songs/abenteuer.ly`: Orchester (Flöte, Horn, Streicher, Pauken), d-Moll, heldenhaft
- `songs/band.ly`: Band (Klavier, Gitarre, Bass, Schlagzeug), G-Dur, fröhlich

## Noten in LaTeX

Die `.ly`-Dateien lassen sich mit dem Paket
[`lyluatex`](https://ctan.org/pkg/lyluatex) direkt einbinden (mit `lualatex` kompilieren):

```latex
\usepackage{lyluatex}
...
\lilypondfile{songs/abenteuer.ly}
```

Alternativ das erzeugte PDF mit `\includegraphics` einbinden.

## Hintergrund

Warum das Repo so aufgebaut ist (Werkzeugvergleich, Mastering, Strudel als Alternative,
offene Punkte): siehe [docs/](docs/README.md).
