\version "2.24.0"

% =====================================================================
%  DER SCHELM – 20 Sekunden mysteriös, verspielt, ein bisschen gefährlich
%  Ein frecher Kobold schleicht herum, heckt etwas aus und haut ab.
%  Tonart: d-Moll (klingt geheimnisvoll), Tempo: 120, 10 Takte
%  (10 Takte × 4 Schläge = 40 Schläge; bei 120 pro Minute = 20 Sekunden)
%
%  Ablauf:  Takt 1–2   Zupf-Bass schleicht auf Zehenspitzen, Celesta funkelt,
%                      tiefe Streicher zittern im Dunkeln
%           Takt 3–6   das Fagott kichert die Schelmen-Melodie
%           Takt 7–8   Gefahr! Klarinette kriecht in Halbtönen hoch, Pauke droht
%           Takt 9–10  zurück zum Schleichen … "ta-DAM" … aber das Brummen bleibt
% =====================================================================

\header {
  title = "Der Schelm"
  subtitle = "Filmmusik, 20 Sekunden"
  tagline = ##f
}

global = {
  \key d \minor
  \time 4/4
  \tempo "Schleichend, frech" 4 = 120   % Zahl kleiner = vorsichtiger schleichen
}

% --- Fagott: die Schelmen-Melodie. Die Punkte (-.) heißen "staccato":
%     ganz kurz spielen, wie auf Zehenspitzen.
fagott = \relative c {
  \global
  \clef bass
  R1*2
  d8-.\mp e-. f-. d-. a'4-. gis8( a) |   % gis–a: ein kleiner frecher Schlenker
  bes8-. a-. g-. f-. e4-. r |
  g8-. f-. e-. d-. cis4-. d8( e) |
  f4-. e8 r a,4-. r |
  R1*2                                   % psst, jetzt wird's gefährlich …
  d8-.\p e-. f-. d-. gis,4( a) |
  r4 r8 a8-.\mf d,4-. r |                % "ta-DAM": alle zusammen, Schluss!
}

% --- Klarinette: kommt erst, wenn es gefährlich wird
klarinette = \relative c'' {
  \global
  R1*6
  r8 a-.\mf bes-. a-. r a-. bes-. b-. |  % Halbtonschritte = es wird spannend
  c8-. cis-. d-. es-. e4-> r |           % immer höher … erwischt!
  R1*2
}

% --- Celesta: geheimnisvolles Funkeln, wie Zauberstaub
celesta = \fixed c'' {
  \global
  d4\pp r gis r |              % d und gis: der "Teufelston" (Tritonus), klingt unheimlich
  r2 a'4 r |
  R1*2
  r2 r4 cis'4 |
  r2 gis'4 r |                 % ganz hoch: wie ein kaltes Glitzern im Dunkeln
  R1*2
  r2 gis4 a |
  r2 r4 gis'4 |                % nach dem Schluss noch ein Teufelston … ist er wirklich weg?
}

% --- Tiefe Streicher: zittern die ganze Zeit ganz leise im Dunkeln.
%     ":32" heißt Tremolo: der Ton wird ganz schnell wiederholt, das klingt unheimlich.
%     Tief brummen und hoch funkeln gleichzeitig: das macht Gänsehaut!
streicher = \fixed c {
  \global
  \clef bass
  d,1:32\pp | d,1:32 | d,1:32 | d,1:32 | d,1:32 | d,1:32 |
  es,1:32\< | e,1:32\mf |      % das Brummen kriecht mit nach oben
  d,1:32\pp |
  r2 d,2:32 |                  % brummt nach dem "ta-DAM" einfach weiter …
}

% --- Pizzicato-Bass: gezupft, schleicht die ganze Zeit
pizzbass = \fixed c {
  \global
  \clef bass
  d8\p r a, r d r gis, r |     % tapp … tapp … wer schleicht da?
  d8 r a, r d r gis, r |
  d8 r a, r d r a, r |
  bes,8 r f r bes, r a, r |
  g,8 r d r g, r gis, r |
  a,8 r e r a, r cis r |
  d8\mf d d d es es es es |    % jeder Takt einen Halbton höher: Gefahr kommt näher!
  e8 e e e f f fis fis |
  g8\p r d r a, r a, r |
  r4 r8 a,8-.\mf d,4-. r |
}

% --- Pauke: die Gefahr. Nur zweimal, aber dann richtig
pauke = \fixed c {
  \global
  \clef bass
  R1*6
  a,4\mf r a, r |
  a,8\< a, a, a, a,4->\f r |   % trommelt sich hoch
  R1
  r4 r8 a,8\mf d4 r |
}

musik = <<
  \new Staff \with { instrumentName = "Celesta"    midiInstrument = "celesta" }           \celesta
  \new Staff \with { instrumentName = "Klarinette" midiInstrument = "clarinet" }          \klarinette
  \new Staff \with { instrumentName = "Fagott"     midiInstrument = "bassoon" }           \fagott
  \new Staff \with { instrumentName = "Pizzicato"  midiInstrument = "pizzicato strings" } \pizzbass
  \new Staff \with { instrumentName = "Pauke"      midiInstrument = "timpani" }           \pauke
  \new Staff \with { instrumentName = "Tiefe Streicher" midiInstrument = "tremolo strings" } \streicher
>>

% Notenblatt (PDF)
\score { \musik \layout { } }

% Klang (MIDI)
\score { \unfoldRepeats \musik \midi { } }
