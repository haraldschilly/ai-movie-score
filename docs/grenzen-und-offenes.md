# Grenzen und offene Punkte

## Grenzen

- **Kein realistisches Orchester, kein Gesang.** GM-SoundFonts klingen „okay“. Besser wird es mit
  *GeneralUser GS* (Standard im Repo) und noch mehr mit **VSCO 2 CE** über **sfizz** (SFZ statt SF2).
- **Geräusche** (Tür, Hund, Explosion) gehen mit Musik-Tools schlecht. Besser hybrid: Musik von hier,
  Effekte aus ElevenLabs SFX oder Freesound.
- **Lizenzen:** Werden Filme veröffentlicht, die Lizenz des SoundFonts / der Sample-Packs prüfen.
  GeneralUser GS (License v2.0) ist frei und weiterverbreitbar; Freesound-Sounds haben je eigene CC-Lizenzen.

## Offen / ungetestet

- **SoundFont-Download** von GeneralUser GS funktioniert (getestet 2026-11-27, Linux).
- **Windows:** FluidSynth wird automatisch aus dem offiziellen Release geladen (Download und Entpacken
  getestet, Ausführen auf echtem Windows noch nicht). Das Release braucht vermutlich die
  Visual-C++-Runtime, die auf den meisten Windows-Rechnern schon da ist.
- **macOS:** FluidSynth über Homebrew, nicht getestet.
- **LaTeX-Einbindung** über `lyluatex` nicht getestet (kein TeX installiert).
- **Studio „Klangbrücke“:** nur unter Linux in Chrome getestet. Startdateien für Windows
  (`.cmd`) und macOS (`.command`), Firefox/Safari und andere Bildschirmgrößen sind offen.
  Details und bekannte Grenzen: [studio.md](studio.md#stand-und-tests-november-2026).

## Ideen

- sfizz + VSCO 2 CE als zweites Klang-Backend (`--engine sfizz`), für Orchester deutlich realistischer.
- Strudel-Backend für Elektronik, siehe [strudel.md](strudel.md).
- MIDI in MuseScore öffnen, um die Noten weiter zu bearbeiten.
- Studio: Bild zum Ton (Video laden, Marker setzen), Takes aus Git vergleichen (A/B),
  Abspielkopf in der Partitur, Klassenzimmer-Modus.
- Hilfsbefehl für SFX: Geräusch-Dateien unter die MP3 mischen (ffmpeg `amix`), mit Zeitmarken.
