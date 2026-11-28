\version "2.24.0"

% =====================================================================
%  BAND – 20 Sekunden fröhlicher Pop-Rock, z. B. für eine Fahrrad-Szene
%  Tonart: G-Dur, Tempo: 120 Schläge pro Minute, 10 Takte
%  (10 Takte × 4 Schläge = 40 Schläge; bei 120 pro Minute = 20 Sekunden)
% =====================================================================

\header {
  title = "Band"
  subtitle = "Filmmusik, ca. 20 Sekunden"
  tagline = ##f
}

global = {
  \key g \major
  \time 4/4
  \tempo "Fröhlich" 4 = 120
}

% --- Akkorde (nur zum Lesen über den Noten, klingen nicht)
akkorde = \chordmode {
  g1 d e:m c   g d e:m c   d g
}

% --- Klavier, rechte Hand: die Melodie
melodie = \relative c'' {
  \global
  R1*2                              % 2 Takte nur Band, dann kommt die Melodie
  b4\mf b8 a g4 e |
  e8 g a b c4 e, |
  d'4\f d8 c b4 g |                 % ab hier lauter (f = forte = laut)
  a4 fis8 g a4 d, |
  e8 fis g a b4 e |
  e8 d c b a4 g |
  fis4 a d c |
  g1 |                              % Schlusston: g, der "Heimat-Ton" von G-Dur
}

% --- Gitarre: schrummt die Akkorde mit Pausen dazwischen, das lässt Luft zum Atmen
% "q" = nochmal derselbe Akkord, ">" = betont (etwas lauter angeschlagen)
gitarre = \fixed c' {
  \global
  \clef "treble_8"
  <g, d g b>4->\mp q8 q r q q4 |        % Rhythmus: lang, kurz-kurz, Pause, kurz, lang
  <a, d fis a>4-> q8 q r q q4 |
  <g, b, e g>4-> q8 q r q q4 |
  <g, c e g>4-> q4 q8 q q4 |            % am Ende jeder Zeile ein bisschen anders
  <g, d g b>4->\mf q8 q r q q4 |        % mf statt f: die Melodie bleibt vorne
  <a, d fis a>4-> q8 q r q q4 |
  <g, b, e g>4-> q8 q r q q4 |
  <g, c e g>4-> q4 q8 q q4 |
  <a, d fis a>4-> q8 q q4-> q8 q |      % zwei Betonungen: gleich ist Schluss!
  <g, d g b d'>1 |                      % letzter Akkord darf ausklingen
}

% --- Bass: spielt den Grundton jedes Akkords
bass = \relative c {
  \global
  \clef bass
  g4\mf g8 g g4 d |
  d4 d8 d d4 a |
  e'4 e8 e e4 b |
  c4 c8 c c4 g |
  g'4\f g8 g g4 d |
  d4 d8 d d4 a |
  e'4 e8 e e4 b |
  c4 c8 c c4 c |
  d4 d8 d d4 d |
  g,1 |
}

% --- Schlagzeug: bd = Bassdrum, sn = Snare, hh = Hi-Hat, cymc = Becken
schlagzeug = \drummode {
  \repeat unfold 8 {
    << { hh8 hh hh hh hh hh hh hh } \\ { bd4 sn bd8 bd sn4 } >> |
  }
  << { hh8 hh hh hh hh hh hh hh } \\ { bd4 sn sn8 sn sn sn } >> |  % Fill: Snare-Wirbel
  << { cymc1 } \\ { bd1 } >> |                                  % Schluss: Becken!
}

% Mischung aus dem Studio: midiMaximumVolume ist der Lautstärke-Regler jeder Spur
% (1 = ganz offen). Gitarre deutlich leiser, alles andere fast gleich laut.
musik = <<
  \new ChordNames \with { midiMaximumVolume = #1.0 } \akkorde
  \new Staff \with { instrumentName = "Klavier" midiInstrument = "acoustic grand" midiMaximumVolume = #0.96 } \melodie
  \new Staff \with { instrumentName = "Gitarre" midiInstrument = "electric guitar (clean)" midiMaximumVolume = #0.65 } \gitarre
  \new Staff \with { instrumentName = "Bass" midiInstrument = "electric bass (finger)" midiMaximumVolume = #0.99 } \bass
  \new DrumStaff \with { instrumentName = "Schlagzeug" midiMaximumVolume = #0.95 } \schlagzeug
>>

\score { \musik \layout { } }
\score { \unfoldRepeats \musik \midi { } }
