\version "2.24.0"

% =====================================================================
%  ABENTEUER – 20 Sekunden Orchester-Musik für eine Heldenszene
%  Tonart: d-Moll, Tempo: 96 Schläge pro Minute, 8 Takte
%  (8 Takte × 4 Schläge = 32 Schläge; bei 96 pro Minute ≈ 20 Sekunden)
% =====================================================================

\header {
  title = "Abenteuer"
  subtitle = "Filmmusik, ca. 20 Sekunden"
  tagline = ##f
}

global = {
  \key d \minor
  \time 4/4
  \tempo "Mutig" 4 = 96   % Schneller machen? Zahl erhöhen (z. B. 120)
}

% --- Flöte: spielt erst ab Takt 5 mit, ganz hoch -> klingt "strahlend"
floete = \relative c''' {
  \global
  R1*4                              % 4 Takte Pause
  a4.\f f8 a4 d |                   % gleiche Melodie wie das Horn, aber höher
  d2 bes4 a |
  g4 bes a cis |                    % cis = Leitton, will unbedingt zum d
  d1\ff |
}

% --- Horn: spielt die Haupt-Melodie (das "Thema" des Helden)
horn = \relative c' {
  \global
  d4.\mf a8 d4 f |                  % punktierter Rhythmus = klingt mutig
  f2 d4 bes |
  c4. f8 a4 g |
  g2. e4 |
  a,4.\f f8 a4 d |                  % ab hier eine Oktave tiefer, die Flöte übernimmt oben
  d2 bes4 a |
  g4 bes a cis |
  d1\ff |
}

% --- Violinen: laufende Achtel = Bewegung, Spannung
violinen = \relative c' {
  \global
  d8\mf f a f d f a f |             % d-Moll Akkord, Ton für Ton
  d8 f bes f d f bes f |            % B-Dur
  c8 f a f c f a f |                % F-Dur
  c8 e g e c e g e |                % C-Dur
  d'8\f f a f d f a f |             % wie Takt 1, eine Oktave höher
  d8 f bes f d f bes f |
  d8 g bes g cis, e a e |           % g-Moll, dann A-Dur (Spannung!)
  <d fis a d>1\ff |                 % Schluss: D-DUR statt d-Moll = Happy End
}

% --- Celli und Kontrabässe: das Fundament
celli = \relative c {
  \global
  \clef bass
  d2\mf a |
  bes2 f |
  f2 c' |
  c2 g |
  d'2\f a |
  bes2 f' |
  g,2 a |
  d1\ff |
}

% --- Pauken: nur zwei Töne (d und a), für Wucht
pauken = \relative c {
  \global
  \clef bass
  d4\mf r8 d a4 r |
  d4 r r2 |
  R1 |
  a4 a8 a a4 a |
  d4\f r8 d a4 r |
  d4 r r2 |
  r2 a8 a a a |
  \repeat tremolo 32 d32\ff |       % Wirbel: ganz schnell immer wieder d
}

musik = <<
  \new Staff \with { instrumentName = "Flöte"   midiInstrument = "flute" }             \floete
  \new Staff \with { instrumentName = "Horn"    midiInstrument = "french horn" }       \horn
  \new Staff \with { instrumentName = "Violinen" midiInstrument = "string ensemble 1" } \violinen
  \new Staff \with { instrumentName = "Celli"   midiInstrument = "string ensemble 1" } \celli
  \new Staff \with { instrumentName = "Pauken"  midiInstrument = "timpani" }           \pauken
>>

% Notenblatt (PDF)
\score { \musik \layout { } }

% Klang (MIDI) – Wiederholungen werden ausgeschrieben
\score { \unfoldRepeats \musik \midi { } }
