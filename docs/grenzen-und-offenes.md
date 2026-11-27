# Grenzen und offene Punkte

## Grenzen

- **Kein realistisches Orchester, kein Gesang.** GM-SoundFonts klingen „okay“. Besser wird es mit
  *GeneralUser GS* (Standard im Repo) und noch mehr mit **VSCO 2 CE** über **sfizz** (SFZ statt SF2).
- **Geräusche** (Tür, Hund, Explosion) gehen mit Musik-Tools schlecht. Besser hybrid: Musik von hier,
  Effekte aus ElevenLabs SFX oder Freesound.
- **Lizenzen:** Werden Filme veröffentlicht, die Lizenz des SoundFonts / der Sample-Packs prüfen.
  GeneralUser GS (License v2.0) ist frei und weiterverbreitbar; Freesound-Sounds haben je eigene CC-Lizenzen.

## Offen / ungetestet

- **SoundFont-Download:** Beim Proof of Concept war der Download von GeneralUser GS blockiert,
  die Testdateien klingen mit FluidR3_GM. Prüfen, ob die URL in `render.py` funktioniert;
  sonst die `.sf2` von Hand nach `soundfonts/` legen.
- **FluidSynth auf Mac und Windows** nicht getestet.
- **LaTeX-Einbindung** über `lyluatex` nicht getestet (kein TeX installiert).

## Ideen

- sfizz + VSCO 2 CE als zweites Klang-Backend (`--engine sfizz`), für Orchester deutlich realistischer.
- Strudel-Backend für Elektronik, siehe [strudel.md](strudel.md).
- MIDI in MuseScore öffnen, um die Noten weiter zu bearbeiten.
- Hilfsbefehl für SFX: Geräusch-Dateien unter die MP3 mischen (ffmpeg `amix`), mit Zeitmarken.
