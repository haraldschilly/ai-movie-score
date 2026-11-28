\version "2.24.0"

% =====================================================================
%  WEITES LAND – 1 Minute ruhige, epische Landschaftsmusik
%  Die Kamera fliegt langsam über Berge, Täler und Wälder.
%  Tonart: D-Dur (hell und weit), Tempo: 72, 18 Takte
%  (18 Takte × 4 Schläge = 72 Schläge; bei 72 pro Minute = 60 Sekunden)
%
%  Ablauf:  Takt 1–4   Morgennebel: Harfe und Streicher, ganz leise
%           Takt 5–10  das Horn singt die Melodie über das Land
%           Takt 11–16 der große Moment: Chor und Horn zusammen, Pauke
%           Takt 17–18 alles wird wieder still, die Sonne geht unter
% =====================================================================

\header {
  title = "Weites Land"
  subtitle = "Filmmusik, 1 Minute"
  tagline = ##f
}

global = {
  \key d \major
  \time 4/4
  \tempo "Ruhig, weit" 4 = 72   % langsam = die Landschaft wirkt riesig
}

% --- Horn: die Melodie. Hörner klingen warm und nach Abenteuer.
horn = {
  \global
  R1*4
  \fixed c' {
    a2.\mp fis4 |              % lange Töne = wie ein weiter Blick
    e2 a4 cis' |
    d'2. cis'8 b |
    g2 b4 d' |
    e'2. d'8 b |
    a1 |                       % hier wartet die Musik … gleich kommt der große Moment
  }
  \fixed c {
    d'2.\f fis'4 |             % jetzt singt der Chor dieselbe Melodie eine Oktave höher
    e'2 cis'4 e' |
    fis'2. e'8 d' |
    d'2 b4 d' |
    e'2. g'4 |
    e'2\> cis' |
  }
  \fixed c' {
    b2\p a |
    a1\pp |
  }
}

% --- Chor: kommt erst beim Höhepunkt, ganz hoch. Gänsehaut!
chor = \fixed c' {
  \global
  R1*10
  d'2.\f fis'4 |
  e'2 cis'4 e' |
  fis'2. e'8 d' |
  d'2 b4 d' |
  e'2. g'4 |                   % C-Dur in D-Dur: ein "fremder" Akkord, klingt nach Heldenfilm
  e'2\> cis' |
  d'1\p |
  <fis a d'>1\pp |
}

% --- Harfe: plätschert die Akkordtöne nacheinander, wie ein Bach im Tal
harfe = \fixed c' {
  \global
  d8\p a d' fis' a' fis' d' a |        % D-Dur
  b,8 fis b d' fis' d' b fis |         % h-Moll
  g,8 d g b d' b g d |                 % G-Dur
  a,8 e a cis' e' cis' a e |           % A-Dur
  d8 a d' fis' a' fis' d' a |
  a,8 e a cis' e' cis' a e |
  b,8 fis b d' fis' d' b fis |
  g,8 d g b d' b g d |
  e,8 b, e g b g e b, |                % e-Moll
  a,8 e a cis' e' cis' a e |
  d8\mf a d' fis' a' fis' d' a |
  a,8 e a cis' e' cis' a e |
  b,8 fis b d' fis' d' b fis |
  g,8 d g b d' b g d |
  c8 g c' e' g' e' c' g |              % C-Dur: der epische Moment
  a,8 e a cis' e' cis' a e |
  g,8\p d g b d' b g d |
  <d a d' fis' a'>1\arpeggio |         % zum Schluss: einmal über alle Saiten streichen
}

% --- Streicher: ein weicher Klangteppich, wie der Himmel über der Landschaft
streicher = \fixed c' {
  \global
  <d fis a>1\pp\< | <d fis b>1 | <d g b>1 | <cis e a>1 |
  <d fis a>1\mp | <cis e a>1 | <d fis b>1 | <d g b>1 | <e g b>1 | <cis e a>1\< |
  <d fis a d'>1\f | <cis e a cis'>1 | <d fis b d'>1 | <d g b d'>1 |
  <e g c'>1 | <e a cis'>1\> |
  <d g b>1\p | <d fis a>1\pp |
}

% --- Kontrabass: das Fundament, ganz tief, wie die Berge
bass = \fixed c {
  \global
  \clef bass
  d,1\pp | b,,1 | g,,1 | a,,1 |
  d,1\mp | a,,1 | b,,1 | g,,1 | e,1 | a,,1 |
  d,1\f | a,,1 | b,,1 | g,,1 | c,1 | a,,1 |
  g,,1\p | d,1\pp |
}

% --- Pauke: rollt wie fernes Donnergrollen vor dem großen Moment
pauke = \fixed c {
  \global
  \clef bass
  R1*9
  a,16\pp\< \repeat unfold 15 a,16 |   % Wirbel: wird immer lauter …
  d4\f r r2 |                          % … BUMM! Der Höhepunkt beginnt
  R1*6
  d16\pp \repeat unfold 15 d16 |       % ganz leises Grollen in der Ferne
}

musik = <<
  \new Staff \with { instrumentName = "Chor"       midiInstrument = "choir aahs" }        \chor
  \new Staff \with { instrumentName = "Horn"       midiInstrument = "french horn" }       \horn
  \new Staff \with { instrumentName = "Harfe"      midiInstrument = "orchestral harp" }   \harfe
  \new Staff \with { instrumentName = "Streicher"  midiInstrument = "string ensemble 1" } \streicher
  \new Staff \with { instrumentName = "Kontrabass" midiInstrument = "contrabass" }        \bass
  \new Staff \with { instrumentName = "Pauke"      midiInstrument = "timpani" }           \pauke
>>

% Notenblatt (PDF)
\score { \musik \layout { } }

% Klang (MIDI)
\score { \unfoldRepeats \musik \midi { } }
