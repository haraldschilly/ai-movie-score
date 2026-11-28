\version "2.24.0"

% =====================================================================
%  SCHNEEFALL – leiser Schnee in einer Winterlandschaft
%  Stimmung: still, glitzernd, ein bisschen verträumt
%  Tonart: D-Dur, Tempo: 88 Schläge pro Minute, 4/4-Takt
%  Länge: 8 Takte × 4 Schläge × 60 / 88 = ca. 22 Sekunden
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
  d1:maj7 b:m7 g:maj7 d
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
  r4 fis2.\pp |                      % letzte Flocke: ein langer Ton zum Ausklingen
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
  d8-. a-. cis'-. e'-. fis'2 |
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
  <d fis a e'>1 |                    % das e oben macht den Schluss ein bisschen glitzernd
}

% --- Schlagzeug: ganz leise Hi-Hat (hh), Sidestick (ss) und Triangel (tri)
% Swing: "\tuplet 3/2 { hh4 hh8 }" = langer Ton, kurzer Ton – das wiegt hin und her
schlagzeug = \drummode {
  hh4\pp \tuplet 3/2 { hh4 hh8 } hh4 \tuplet 3/2 { hh4 hh8 } |   % zwei Takte nur Hi-Hat
  hh4 \tuplet 3/2 { hh4 hh8 } hh4 \tuplet 3/2 { r4 tri8 } |
  << { hh4\p \tuplet 3/2 { hh4 hh8 } hh4 \tuplet 3/2 { hh4 hh8 } } \\ { bd2 ss2 } >> |
  \repeat unfold 4 {
    << { hh4 \tuplet 3/2 { hh4 hh8 } hh4 \tuplet 3/2 { hh4 hh8 } } \\ { bd2 ss2 } >> |
  }
  << { tri2\pp r2 } \\ { bd2 r2 } >> |          % Schluss: nur noch die Triangel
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
