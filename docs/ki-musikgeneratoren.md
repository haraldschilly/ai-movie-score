# KI-Musikgeneratoren: Suno und ElevenLabs Music

Stand: Ende November 2026, aus einer kurzen Web-Recherche. Preise, Lizenzen und AGB ändern sich
oft, also vor dem Einsatz nachprüfen.

## Unterschied

- **Suno** ist auf **Songs** ausgelegt: Gesang, Songtext, Strophe und Refrain, viele Genres. Es gibt
  einen Instrumental-Modus, aber die Stärke ist „fertiger Song mit Stimme“. Eine offizielle, frei
  zugängliche API gibt es nicht, nur ein Partnerprogramm. Gegen Suno laufen Klagen der großen Labels
  wegen der Trainingsdaten.
- **ElevenLabs Music** (Eleven Music, seit August 2025) ist **allgemeiner**: Instrumentals, Jingles,
  Hintergrundmusik, auch Songs mit Gesang, mit Kontrolle über einzelne Abschnitte. Es gibt eine
  **Music-API** und Lizenzdeals mit Merlin und Kobalt. Für Filmmusik ist es daher das näherliegende
  der beiden. Einschränkung: Laut einer Vergleichsseite sind **Film/TV** von der
  Selbstbedienungs-Lizenz ausgenommen. Für öffentliche Filme also die aktuellen AGB prüfen.
- Dazu passt **ElevenLabs SFX** für Geräusche (Tür, Hund, Explosion), siehe
  [grenzen-und-offenes.md](grenzen-und-offenes.md).

## Warum trotzdem LilyPond als Hauptweg

| | LilyPond-Pipeline (dieses Repo) | Suno / ElevenLabs Music |
|---|---|---|
| Klang | GM-SoundFont, „okay“ | **realistisch**, auch mit Gesang |
| Kinder lernen etwas über Musik | **ja**: Noten, Kommentare, selbst ändern | kaum: Prompt rein, Audio raus |
| Gezielt ändern („nur die Pauken lauter“) | **exakt** | nur neu generieren, Ergebnis variiert |
| Reproduzierbar, versionierbar | **ja** | nein |
| Notenblatt | **ja** | nein |
| Kosten, Account | keine | Abo bzw. API-Guthaben, Account (Altersgrenze in den AGB prüfen, wohl Erwachsenen-Account nötig) |
| Offline | **ja** | nein |

## Mögliche Kombination

- Für einen Film, der „echt“ klingen soll: Idee und Struktur mit diesem Repo entwickeln (Tempo,
  Länge, Stimmungswechsel), dann einen Erwachsenen mit ElevenLabs Music eine Version erzeugen lassen.
- Ein optionales Kommando, das über die ElevenLabs-API Musik aus einer Szenenbeschreibung
  erzeugt, wäre machbar. Es bräuchte aber einen API-Key, der nicht in die Hände der Kinder gehört.
  Darum ist es vorerst nicht eingebaut.

Quellen: [ElevenLabs: ElevenLabs vs Suno](https://elevenlabs.io/blog/elevenlabs-vs-suno),
[Licenseorg: AI Music Licensing 2026](https://licenseorg.com/blog/ai-music-licensing-suno-elevenlabs),
[Creative AI News: ElevenLabs Music v2 vs Suno](https://www.creativeainews.com/blog/elevenlabs-music-v2-vs-suno-2026/)
