\version "2.24.0"

% =====================================================================
%  FRÜHSTÜCK – 30 Sekunden ruhige, fröhliche Morgenmusik
%  Jemand schaut aus dem Fenster, schneidet Obst, macht Müsli und Kaffee.
%  Tonart: D-Dur, Tempo: 96 Schläge pro Minute, 12 Takte
%  (12 Takte × 4 Schläge = 48 Schläge; bei 96 pro Minute = 30 Sekunden)
%
%  Ablauf:  Takt 1–2   Aufwachen, Blick aus dem Fenster (nur Gitarre + Glockenspiel)
%           Takt 3–6   die Flöte singt wie ein Vogel am Morgen
%           Takt 7–10  Obst schneiden: die Streicher zupfen wie ein Messer auf dem Brett
%           Takt 11–12 fertig, hinsetzen, genießen
% =====================================================================

\header {
  title = "Frühstück"
  subtitle = "Filmmusik, 30 Sekunden"
  tagline = ##f
}

global = {
  \key d \major
  \time 4/4
  \tempo "Gemütlich" 4 = 96   % Mehr Hektik am Morgen? Zahl erhöhen (z. B. 120)
}

% --- Flöte: die Melodie, wie ein Vogel draußen vor dem Fenster
floete = \relative c'' {
  \global
  R1*2                         % erst noch verschlafen …
  a4\mp d8 e fis4 a |          % die Melodie steigt nach oben wie die Sonne
  b4 a8 g d4 g |
  fis4 e8 d cis4 e |
  d2 r |                       % Pause: hier macht die Kaffeemaschine "pling"
  fis8\mf fis fis e d4 fis |   % ab hier schneller: Obst schneiden!
  g8 g g fis e4 b |
  e8 fis g a b4 g |
  a4 g8 fis e4 cis |
  d4 b a cis |
  d1\p |                       % d ist der "Zuhause-Ton" von D-Dur: fertig, alles gut
}

% --- Gitarre: spielt die Töne der Akkorde einzeln nacheinander ("Zupfen")
gitarre = \fixed c {
  \clef "treble_8"                  % Gitarrenschlüssel: klingt eine Oktave tiefer als geschrieben
  d8\p a d' fis' a' fis' d' a |     % D-Dur: der Morgen ist hell
  g,8 d g b d' b g d |              % G-Dur
  d8 a d' fis' a' fis' d' a |
  g,8 d g b d' b g d |
  a,8 e a cis' e' cis' a e |        % A-Dur: will zurück zu D
  d8 a d' fis' a' fis' d' a |
  b,8\mp fis b d' fis' d' b fis |   % h-Moll: ein kleiner nachdenklicher Moment
  g,8 d g b d' b g d |
  e,8 b, e g b g e b, |             % e-Moll
  a,8 e a cis' e' cis' a e |
  g,8 d g b a, e a cis' |           % G-Dur, dann A-Dur
  d8 a d' fis' <d a d' fis'>2 |     % zum Schluss alle Töne zusammen
}

% --- Streicher gezupft (Pizzicato): klingt wie ein Messer auf dem Schneidebrett
%     "r8" ist eine kurze Pause, dann kommt der Zupfer zwischen den Schlägen.
pizzicato = \fixed c' {
  \global
  R1*6
  r8\mf <d fis> r q r q r q |       % tack … tack … tack: Apfel schneiden
  r8 <d g> r q r q r q |            % Banane
  r8 <e g> r q r q r q |            % Erdbeere
  r8 <e a> r q r <cis e> r q |      % Müsli in die Schüssel
  <d g>4 r <cis e> r |
  <d fis>4 r r2 |
}

% --- Kontrabass: tiefe Töne, ganz entspannt, zwei pro Takt
bass = \fixed c {
  \global
  \clef bass
  d,2\p a, |
  g,2 d |
  d,2 a, |
  g,2 d |
  a,2 e |
  d2 a, |
  b,2 fis |
  g,2 d |
  e,2 b, |
  a,2 e |
  g,2 a, |
  d,1 |
}

% --- Glockenspiel: Sonnenstrahlen und die fertige Kaffeemaschine
glocken = \fixed c'' {
  \global
  d4\p fis a2 |                % Sonne geht auf: ding, ding, diiing
  R1*4
  r2 a4 d' |                   % "pling pling": der Kaffee ist fertig
  R1*5
  r2 d'2 |                     % ein letztes Glitzern
}

musik = <<
  \new Staff \with { instrumentName = "Flöte"        midiInstrument = "flute" }                  \floete
  \new Staff \with { instrumentName = "Glockenspiel" midiInstrument = "glockenspiel" }           \glocken
  \new Staff \with { instrumentName = "Gitarre"      midiInstrument = "acoustic guitar (nylon)" } { \global \gitarre }
  \new Staff \with { instrumentName = "Pizzicato"    midiInstrument = "pizzicato strings" }      \pizzicato
  \new Staff \with { instrumentName = "Kontrabass"   midiInstrument = "acoustic bass" }          \bass
>>

% Notenblatt (PDF)
\score { \musik \layout { } }

% Klang (MIDI)
\score { \unfoldRepeats \musik \midi { } }
