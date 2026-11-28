\version "2.24.0"

% =====================================================================
%  FÜNFER – lässiger Jazz im Fünfertakt, Schlagzeug und Klavier
%  Inspiriert vom „Cool Jazz“ der 1950er (eigene Melodie, eigener Groove)
%  Tonart: d-Moll (dorisch), Tempo: 168 Schläge pro Minute, 12 Takte
%  (12 Takte × 5 Schläge = 60 Schläge; bei 168 pro Minute = ca. 21 Sekunden)
% =====================================================================

\header {
  title = "Fünfer"
  subtitle = "Filmmusik, ca. 21 Sekunden"
  tagline = ##f
}

global = {
  \key d \minor
  \time 5/4      % 5 Schläge pro Takt! Man zählt: EINS zwei drei VIER fünf (3 + 2)
  \tempo "Lässig, mit Swing" 4 = 168
}

% --- Akkorde (nur zum Lesen über den Noten, klingen nicht)
akkorde = \chordmode {
  \repeat unfold 11 { d2.:m7 g2:7 }   % 3 Schläge Dm7, 2 Schläge G7
  d4*5:m7
}

% --- Klavier, rechte Hand: die Melodie
melodie = \relative c'' {
  \global
  R4*5 | R4*5 |                     % 2 Takte nur Groove, dann kommt die Melodie
  a4\mf d8 e f4 e d |
  c4. a8 b2 r4 |                    % das h macht es „dorisch“: Moll, aber ein bisschen hell
  a4 d8 e f4 g a |
  c2. b4 a |
  d,4\f f8 g a4 g f |               % ab hier lauter (f = forte)
  e8 c d e f g a b c d |            % Lauf: die Tonleiter rennt nach oben …
  e8 d c b a g f e d c |            % … und purzelt wieder runter
  \tuplet 3/2 { d8 e f } a8 f d2 r4 |  % kleiner Schnörkel, dann Luft holen
  f4\mp e8 d c4 a b |
  d1 ~ d4 |                         % Schluss auf d, dem „Heimat-Ton“
}

% --- Klavier, linke Hand: der Fünfer-Vamp (immer dasselbe Muster)
% Tiefer Ton auf 1 und 4 = man hört die Gruppen 3 + 2
begleitung = \fixed c {
  \global
  \clef bass
  d4\mp <a c' f'>4 r8 <a c' f'>8 g,4 <f b e'>4 |
  \repeat unfold 6 { d4 <a c' f'>4 r8 <a c' f'>8 g,4 <f b e'>4 | }
  % Takt 8–10: mehr Bewegung, die Akkorde hüpfen doppelt so oft
  \repeat unfold 3 { d4 <a c' f'>8 <a c' f'>8 r8 <a c' f'>8 g,4 <f b e'>8 <f b e'>8 | }
  d4 <a c' f'>4 r8 <a c' f'>8 g,4 <f b e'>4 |
  <d, a c' f'>1 ~ <d, a c' f'>4 |
}

% --- Schlagzeug: cymr = Ride-Becken, bd = Bassdrum, sn = Snare, tomh/toml = Toms
% Die Dreiergruppen (\tuplet 3/2) machen den „Swing“: lang-kurz statt gleich-gleich
schlagzeug = \drummode {
  \repeat unfold 10 {
    << { cymr4 \tuplet 3/2 { cymr4 cymr8 } cymr4 \tuplet 3/2 { cymr4 cymr8 } cymr4 }
       \\ { bd4 r4 sn8 bd8 r4 sn4 } >> |
  }
  % Takt 11: kleines Solo auf Snare und Toms
  << { cymr4 \tuplet 3/2 { cymr4 cymr8 } cymr4 r2 }
     \\ { bd4 r4 sn8 bd8 \tuplet 3/2 { sn8 sn sn } \tuplet 3/2 { tomh8 toml toml } } >> |
  << { cymc2. r2 } \\ { bd2. r2 } >> |   % Schluss: Becken!
}

% Mischung aus dem Studio: midiMaximumVolume ist der Lautstärke-Regler jeder Spur
% (1 = ganz offen). Schlagzeug am lautesten, die Melodie etwas zurück.
musik = <<
  \new ChordNames \with { midiMaximumVolume = #0.90 } \akkorde
  \new PianoStaff \with { instrumentName = "Klavier" } <<
    \new Staff \with { midiInstrument = "acoustic grand" midiMaximumVolume = #0.79 } \melodie
    \new Staff \with { midiInstrument = "acoustic grand" midiMaximumVolume = #0.87 } \begleitung
  >>
  \new DrumStaff \with { instrumentName = "Schlagzeug" midiMaximumVolume = #1.0 } \schlagzeug
>>

\score { \musik \layout { } }
\score { \unfoldRepeats \musik \midi { } }
