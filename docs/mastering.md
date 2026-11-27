# Mastering

Ziel: Die MP3 lässt sich direkt in einen Video-Editor ziehen und ist dort angenehm laut.

## Zielwerte

- **−16 LUFS** integrierte Lautheit. Passt gut für Musik unter Video; im Editor wird sie ohnehin
  noch heruntergeregelt.
- **Spitzen bei ca. −2 dBFS** (Limiter), damit nichts übersteuert.
- **48 kHz**, weil Video-Editoren damit nativ arbeiten.
- MP3 mit 192 kbit/s.

## Warum nicht einfach `loudnorm` in einem Durchgang

Der erste Ansatz war:

```bash
ffmpeg -i in.wav -af "highpass=f=30,loudnorm=I=-16:TP=-1.5:LRA=11" -ar 48000 -b:a 192k out.mp3
```

`loudnorm` hat einen True-Peak-Limiter eingebaut, trifft aber im Single-Pass-Modus bei **kurzen
Clips** (≈ 20 s) das Ziel nicht genau, weil es dynamisch nachregelt.

## Was `render.py` macht

Einfacher zu erklären und genauer:

1. Stille am Ende abschneiden (FluidSynth lässt Nachhall laufen).
2. **Messen:** Lautheit nach EBU R128 bestimmen.
3. **Anheben:** konstanter Gain auf −16 LUFS. Die Dynamik im Stück (`\pp` … `\ff`) bleibt erhalten.
4. **Limitieren:** Limiter bei ca. −2 dBFS fängt die Spitzen ab.

Gemessenes Ergebnis beim Proof of Concept (`abenteuer.ly`): 20,7 s, −16,2 LUFS, Spitzen −2,2 dBFS.

Optionen: `uv run render --lufs -14 songs/x.ly` für eine andere Ziellautheit.
