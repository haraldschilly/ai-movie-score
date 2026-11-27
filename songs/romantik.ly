\version "2.24.0"

% =====================================================================
%  ROMANTIK – 30 Sekunden kitschige Liebesmusik (Sonnenuntergang, Kuss …)
%  Tonart: Es-Dur, ab Takt 6 E-Dur, Tempo: 72 Schläge pro Minute, 9 Takte
%  (8 Takte × 4 Schläge = 32 Schläge bei 72 pro Minute ≈ 26,7 s,
%   dazu der letzte Takt etwas langsamer bei 60 = 4 s → ca. 30 Sekunden)
%
%  Der Kitsch-Trick: In Takt 6 springt alles einen Halbton höher
%  (Es-Dur → E-Dur). Das klingt wie „jetzt noch mehr Gefühl!“ und kommt
%  in ganz vielen Schnulzen vor.
% =====================================================================

\header {
  title = "Romantik"
  subtitle = "Filmmusik, ca. 30 Sekunden, sehr kitschig"
  tagline = ##f
}

% Tonart und Tempo für alle Stimmen. "s1" ist ein unsichtbarer Takt,
% damit wir sagen können, WANN sich etwas ändert.
global = {
  \key es \major
  \time 4/4
  \tempo "Sehr gefühlvoll" 4 = 72   % Noch schmalziger? Zahl kleiner machen (z. B. 60)
  s1*5
  \key e \major                     % Takt 6: einen Halbton höher = noch mehr Gefühl
  s1*3
  \tempo "langsamer" 4 = 60         % letzter Takt: bremsen, damit es "schmachtend" endet
  s1
}

% --- Geigen: die Melodie zum Dahinschmelzen
geigen = \relative c'' {
  R1                                % Takt 1: nur die Harfe "glitzert"
  g4.\mp as8 bes4 es |              % großer Sprung nach oben = Sehnsucht
  d2 c4 g |
  c4. bes8 as4 c |
  f2\< fis |                        % fis statt f: der Schubs in die neue Tonart
  gis,4.\f a8 b4 e |                % dieselbe Melodie wie Takt 2, nur einen Halbton höher!
  dis2 cis4 gis |
  cis4. b8 a4 fis' |
  e1\ff\fermata |                   % ganz hoch und lang: Taschentuch raus
}

% --- Harfe: Töne der Akkorde nacheinander, wie Wasser, das plätschert
harfe = \fixed c' {
  es,8\p bes, es g bes es' g' bes' |       % Takt 1: von ganz unten nach ganz oben
  es8\mp bes es' g' bes' g' es' bes |      % Es-Dur
  c8 g c' es' g' es' c' g |                % c-Moll (Moll = etwas wehmütig)
  as,8 es as c' es' c' as es |             % As-Dur
  bes,8 f bes d' b, fis b dis' |           % zweite Hälfte: H-Dur, bereitet E-Dur vor
  e8\mf b e' gis' b' gis' e' b |           % E-Dur
  cis8 gis cis' e' gis' e' cis' gis |
  a,8 e a cis' b, fis b dis' |
  e,8\f b, e gis b e' gis'4 |              % zum Schluss nochmal nach oben "glitzern"
}

% --- Streicher: lange, weiche Akkorde wie ein Teppich unter allem
streicher = \fixed c' {
  <es g bes>1\pp |
  <es g bes>1\p |
  <es g c'>1 |
  <es as c'>1 |
  <d f as>2\< <dis fis a> |
  <e gis b>1\mf |
  <e gis cis'>1 |
  <e a cis'>2 <dis fis a> |
  <e gis b>1\f |
}

% --- Kontrabass: der tiefste Ton jedes Akkords
bass = \fixed c {
  \clef bass
  es,1\p |
  es,1 |
  c,1 |
  as,1 |
  bes,2 b, |
  e,1 |
  cis,1 |
  a,2 b, |
  e,1 |
}

% Hier wird jede Stimme mit "global" (Tonart, Tempo) zusammengelegt.
musik = <<
  \new Staff \with { instrumentName = "Geigen"     midiInstrument = "string ensemble 1" } << \global \geigen >>
  \new Staff \with { instrumentName = "Harfe"      midiInstrument = "orchestral harp" }   << \global \harfe >>
  \new Staff \with { instrumentName = "Streicher"  midiInstrument = "string ensemble 2" } << \global \streicher >>
  \new Staff \with { instrumentName = "Kontrabass" midiInstrument = "contrabass" }        << \global \bass >>
>>

% Notenblatt (PDF)
\score { \musik \layout { } }

% Klang (MIDI)
\score { \unfoldRepeats \musik \midi { } }
