\version "2.24.0"

% =====================================================================
%  SCHNEEFALL – leiser Schnee in einer Winterlandschaft
%  Stimmung: still, glitzernd, ein bisschen verträumt
%  Tonart: D-Dur, Tempo: 88 Schläge pro Minute, 4/4-Takt
%  Länge: 9 Takte × 4 Schläge × 60 / 88 = ca. 25 Sekunden
% =====================================================================

\header {
  title = "Schneefall"
  subtitle = "Filmmusik, ca. 20 Sekunden"
  tagline = ##f
}

global = {
  \key d \major
  \time 4/4
  \tempo "Leise rieselnd" 4 = 88    % Zahl größer = schneller
}

% --- Akkorde (nur zum Lesen über den Noten, klingen nicht)
akkorde = \chordmode {
  d1:maj7 b:m7 g:maj7 a:sus4
  d1:maj7 b:m7 g:maj7 a:7 d
}

% --- Glockenspiel: einzelne Töne wie Schneeflocken, die hier und da glitzern
glocke = \fixed c'' {
  \global
  R1 |                               % erst fällt nur der Schnee, die Glocke wartet
  r2 a4\p r |
  r8 fis r4 r d' |
  r2 e4 r8 cis |
  fis4 r r8 a r4 |
  r4 d'8 r r2 |
  b4 r8 a r2 |
  r4 e8\< fis g4 a |                 % die Glocke steigt hoch ...
  d'1\mp |                           % ... und landet auf dem Heimat-Ton d
}

% --- Elektro-Tupfer: dünne, kurze Töne (Punkt = staccato = ganz kurz)
tupfer = \fixed c' {
  \global
  d8-.\pp a-. cis'-. a-. e'-. a-. cis'-. a-. |
  b,8-. fis-. a-. fis-. d'-. fis-. a-. fis-. |
  g,8-.\p d-. fis-. d-. b-. d-. fis-. d-. |
  a,8-. e-. a-. e-. d'-. e-. a-. e-. |     % sus4: klingt "schwebend", noch nicht fertig
  d8-. a-. cis'-. a-. e'-. a-. cis'-. a-. |
  b,8-. fis-. a-. fis-. d'-. fis-. a-. fis-. |
  g,8-.\pp d-. fis-. d-. b-. d-. fis-. d-. |
  a,8-.\< e-. g-. e-. cis'-. e-. g-. e-. |   % A7: will unbedingt zurück nach D
  d8-.\mp a-. d'-. fis'-. a'2 |              % Schluss: hinauf wie ein Glitzern
}

% --- Fläche: ganz leiser, warmer Klangteppich wie eine Schneedecke
flaeche = \fixed c {
  \global
  \clef bass
  <d fis a cis'>1\pp |
  <b, d fis a>1 |
  <g, b, d fis>1 |
  <a, d e a>1 |
  <d fis a cis'>1 |
  <b, d fis a>1 |
  <g, b, d fis>1 |
  <a, cis e g>1\< |
  <d fis a d'>1\mp |                 % Schluss-Akkord D-Dur: angekommen
}

% --- Schlagzeug: ganz leise Hi-Hat (hh), Sidestick (ss) und Triangel (tri)
% Das Wiegen kommt von der Bassdrum: "bd4. bd8" = die zweite kommt etwas zu früh
schlagzeug = \drummode {
  hh4\pp hh hh hh8 hh |                         % zwei Takte nur Hi-Hat, wie Flocken
  hh4 hh hh tri |
  << { hh4\p hh hh hh8 hh } \\ { bd4. bd8 ss2 } >> |
  \repeat unfold 4 {
    << { hh4 hh hh hh8 hh } \\ { bd4. bd8 ss2 } >> |
  }
  << { hh4\< hh hh8 hh hh16 hh hh hh } \\ { bd4. bd8 ss4 ss } >> |   % kleiner Anlauf
  << { cymc2\mp tri2 } \\ { bd2 r2 } >> |      % Schluss: Becken und Triangel
}

musik = <<
  \new ChordNames \akkorde
  \new Staff \with { instrumentName = "Glockenspiel" midiInstrument = "glockenspiel" } \glocke
  \new Staff \with { instrumentName = "Elektro" midiInstrument = "pad 1 (new age)" } \tupfer
  \new Staff \with { instrumentName = "Fläche" midiInstrument = "pad 2 (warm)" } \flaeche
  \new DrumStaff \with { instrumentName = "Schlagzeug" } \schlagzeug
>>

\score { \musik \layout { } }
\score { \unfoldRepeats \musik \midi { } }
