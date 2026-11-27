\version "2.24.0"

% =====================================================================
%  SCHWEBEN – 1 Minute ruhige Hintergrundmusik (Ambient, „Pad“-Klänge)
%  Für Szenen, in denen Musik da sein soll, ohne dass man sie merkt:
%  jemand denkt nach, schaut in die Ferne, Landschaft zieht vorbei …
%  Tonart: D-Dur (aber ganz weich, ohne „Tadaa“), Tempo: 64
%  Länge: 60 s × 64 / 60 / 4 = 16 Takte
%
%  Der Trick: Die Akkorde wechseln nur alle 2 Takte, und fast immer
%  bleiben ein paar Töne gleich (d und e). Dadurch merkt man den Wechsel
%  kaum – es fühlt sich an wie Schweben.
% =====================================================================

\header {
  title = "Schweben"
  subtitle = "Hintergrundmusik, ca. 60 Sekunden, ruhig"
  tagline = ##f
}

global = {
  \key d \major
  \time 4/4
  \tempo "Schwebend" 4 = 64     % Noch ruhiger? Zahl kleiner machen (z. B. 50)
}

% --- Fläche: lange, warme Synthesizer-Akkorde. Das ist der „Pad“-Sound.
%     Das ~ (Haltebogen) heißt: Ton weiterklingen lassen, nicht neu anschlagen.
flaeche = \fixed c' {
  <d fis a e'>1\pp~ | <d fis a e'>1 |     % D-Dur mit e dazu: klingt offen und hell
  <d fis b e'>1~    | <d fis b e'>1 |     % h-Moll: nur EIN Ton ändert sich (a → h)
  <d fis g b>1~     | <d fis g b>1 |      % G-Dur, warm
  <e a d'>1~        | <e a cis'>1 |       % A-Dur: erst „schwebend“ (d), dann löst es sich (cis)
  <d fis a e'>1\<~  | <d fis a e'>1 |     % wieder von vorn, jetzt etwas lauter
  <e g b d'>1\mp~   | <e g b d'>1 |       % e-Moll
  <d g b e'>1\>~    | <d g b e'>1 |
  <d fis a e'>1\pp~ | <d fis a e'>1 |     % Ende auf demselben Akkord wie am Anfang
}

% --- Chor: ganz hohe, leise „Aaah“-Töne, kommt ab Takt 5 dazu
chor = \fixed c'' {
  R1*4 |
  b1\pp~  | b1 |
  a1~     | a1 |
  a1\p~   | a1 |
  b1~     | b1 |
  g1~     | g1 |
  fis1\pp~ | fis1 |                          % fis: der „Grundton-Freund“, klingt nach Ankommen
}

% --- Celesta: einzelne Töne wie Wassertropfen. Viel Pause = viel Ruhe.
%     Probier aus: Pausen (r) durch Töne ersetzen, dann wird es lebendiger.
celesta = \fixed c'' {
  \ottava #1                                % klingt eine Oktave höher als hier geschrieben
  R1 |
  r2 fis4\pp a |
  e'2. r4 |
  R1 |
  r2 d'4 b |
  fis2. r4 |
  R1 |
  r2 cis'4 e' |
  a'2. r4 |
  R1 |
  r2 g4 b |
  d'2. r4 |
  r2 e'4 d' |
  b2. r4 |
  r2 a4 fis |
  e1 |                                      % hört auf dem e auf: offen, wie eine Frage
  \ottava #0
}

% --- Bass: ganz tiefe, lange Töne. Das Fundament, man spürt es mehr, als man es hört.
bass = \fixed c {
  \clef "bass_8"                            % die kleine 8: klingt eine Oktave tiefer als es aussieht
  d,1\pp~  | d,1 |
  b,,1~    | b,,1 |
  g,,1~    | g,,1 |
  a,,1~    | a,,1 |
  d,1~     | d,1 |
  e,1~     | e,1 |
  g,,1~    | g,,1 |
  d,1~     | d,1 |
}

musik = <<
  \new Staff \with { instrumentName = "Celesta" midiInstrument = "celesta" }       << \global \celesta >>
  \new Staff \with { instrumentName = "Chor"    midiInstrument = "choir aahs" }    << \global \chor >>
  \new Staff \with { instrumentName = "Fläche"  midiInstrument = "pad 2 (warm)" }  << \global \flaeche >>
  \new Staff \with { instrumentName = "Bass"    midiInstrument = "contrabass" }    << \global \bass >>
>>

% Notenblatt (PDF)
\score { \musik \layout { } }

% Klang (MIDI)
\score { \unfoldRepeats \musik \midi { } }
