\version "2.24.0"

% =====================================================================
%  MESSER – ca. 22 Sekunden Horror-Musik, im Stil alter Hitchcock-Filme
%  Jemand schleicht sich an … dann die Messerstiche … dann Stille.
%  Tonart: keine richtige! (absichtlich schief), Tempo: 100, 9 Takte
%  (9 Takte × 4 Schläge = 36 Schläge; bei 100 pro Minute ≈ 22 Sekunden)
%
%  Das Geheimnis: Zwei Töne direkt nebeneinander (z. B. e und f) klingen
%  zusammen "reibend" und gefährlich. Ganz hoch gespielt klingt das wie ein
%  Schrei oder ein Messer.
% =====================================================================

\header {
  title = "Messer"
  subtitle = "Filmmusik, ca. 22 Sekunden, Horror"
  tagline = ##f
}

global = {
  \key c \major
  \time 4/4
  \tempo "Unheimlich" 4 = 100   % Noch hektischer? Zahl erhöhen (z. B. 130)
}

% --- Violinen: DIE MESSERSTICHE. Ganz hoch, ganz kurz, ganz laut.
%     Jeder Stich ist ein kurzer Ton (16tel) mit Pause danach.
%     "q" heißt: denselben Akkord nochmal.
violinen = \fixed c'' {
  \global
  R1*4                                            % Takte 1–4: noch Ruhe … oder?
  \ottava #1                                      % "8va": alles eine Oktave höher spielen als notiert
  <e' f'>16\ff-> r r8 q16-> r r8 q16-> r q16-> r r8 q16-> r |   % Stich! Stich! Stich!
  <fis' g'>16-> r r8 q16-> r r8 q16-> r q16-> r r8 q16-> r |   % noch höher = noch mehr Panik
  <gis' a'>16-> q q q q q q q q q q q <a' bes'>4-> |          % ganz schnell, dann der letzte Stich
  \ottava #0
  R1*2                                            % plötzlich Stille. Das ist das Gruseligste.
}

% --- Bratschen: zittern (Tremolo). Zwei Töne nebeneinander = Gänsehaut.
%     ":32" heißt: ganz schnell hin und her streichen.
bratschen = \fixed c' {
  \global
  R1*2
  <b, c>1:32\p\< |               % es wird lauter … jemand kommt näher
  <c des>1:32 |                  % jeder Takt einen Halbton höher = Spannung steigt
  <cis d>1:32\ff |
  <d es>1:32 |
  <es e>1:32 |
  R1*2
}

% --- Celli: tief unten brummt es die ganze Zeit
celli = \fixed c {
  \global
  \clef bass
  c,1:32\pp |                    % ganz leise und tief: man spürt es mehr, als man es hört
  c,1:32 |
  c,1:32\< |
  des,1:32 |
  <c, des,>1:32\ff |             % zwei tiefe Töne nebeneinander = Grollen
  <c, des,>1:32 |
  <c, des,>1:32 |
  \set Staff.midiInstrument = "cello"   % ab hier ohne Zittern: eine traurige Linie
  c4\mp b, bes, a, |             % es geht Schritt für Schritt nach unten … vorbei.
  as,1\pp\fermata |
}

% --- Pauken: am Anfang ein Herzschlag, dann schlagen sie mit den Messerstichen
pauken = \fixed c {
  \global
  \clef bass
  c8\p c r4 c8 c r4 |            % bum-bum … bum-bum: ein Herz
  c8 c r4 c8 c r4 |
  c8\mp c r4 c8 c r4 |
  c8\< c c c c c c c |           % das Herz rast!
  c16\ff r r8 c16 r r8 c16 r c16 r r8 c16 r |     % genau gleichzeitig mit den Geigen
  fis16 r r8 fis16 r r8 fis16 r fis16 r r8 fis16 r |  % fis und c: der "Teufelston", klingt böse
  c16 c c c c c c c c c c c c4-> |
  R1 |
  c4\pp r r2 |                   % ein letzter, leiser Schlag
}

musik = <<
  \new Staff \with { instrumentName = "Violinen"  midiInstrument = "violin" }           \violinen
  \new Staff \with { instrumentName = "Bratschen" midiInstrument = "tremolo strings" }  \bratschen
  \new Staff \with { instrumentName = "Celli"     midiInstrument = "tremolo strings" }  \celli
  \new Staff \with { instrumentName = "Pauken"    midiInstrument = "timpani" }          \pauken
>>

% Notenblatt (PDF)
\score { \musik \layout { } }

% Klang (MIDI)
\score { \unfoldRepeats \musik \midi { } }
