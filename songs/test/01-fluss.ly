\version "2.24.0"

% =====================================================================
%  DER GROSSE FLUSS – eine Reise vom Bach bis zum breiten Strom
%  (nach dem Vorbild von „Die Moldau“ von Smetana, aber mit eigener Melodie)
%  Grundtonart: e-Moll, am Ende E-Dur. Takt: 6/8 (wiegt wie Wellen).
%  Tempo wird in punktierten Vierteln gezählt (2 Schläge pro Takt).
%
%  Längenrechnung: Sekunden pro Takt = 2 × 60 / Tempo
%   1 Quellen          12 Takte bei 60  → 12 × 2,00 = 24 s
%   2 Der Fluss        32 Takte bei 66  → 32 × 1,82 = 58 s
%   3 Jagd im Wald     16 Takte bei 72  → 16 × 1,67 = 27 s
%   4 Dorfhochzeit     24 Takte bei 80  → 24 × 1,50 = 36 s
%   5 Mondnacht        20 Takte bei 50  → 20 × 2,40 = 48 s
%   6 Der Fluss        16 Takte bei 66  → 16 × 1,82 = 29 s
%   7 Stromschnellen   16 Takte bei 76  → 16 × 1,58 = 25 s
%   8 Breit und mächtig 16 Takte bei 60 → 16 × 2,00 = 32 s
%   9 Ausklang          8 Takte bei 54  →  8 × 2,22 = 18 s
%  Zusammen 160 Takte ≈ 297 s, mit Nachhall ca. 5 Minuten.
% =====================================================================

\header {
  title = "Der große Fluss"
  subtitle = "Sinfonische Musik für Orchester und Chor, ca. 5 Minuten"
  tagline = ##f
}

% Tonart und Tempo für alle Stimmen. "s2.*12" sind 12 unsichtbare Takte:
% so sagen wir, WANN ein neuer Teil des Flusses beginnt.
global = {
  \key e \minor
  \time 6/8
  \tempo "Quellen im Wald" 4. = 60
  s2.*12
  \tempo "Der Fluss" 4. = 66            % Zahl größer = der Fluss fließt schneller
  s2.*32
  \key c \major
  \tempo "Jagd im Wald" 4. = 72
  s2.*16
  \key g \major
  \tempo "Dorfhochzeit am Ufer" 4. = 80
  s2.*24
  \key as \major                         % weit weg von e-Moll: alles klingt plötzlich verzaubert
  \tempo "Mondnacht, Nixen tanzen" 4. = 50
  s2.*20
  \key e \minor
  \tempo "Der Fluss" 4. = 66
  s2.*16
  \tempo "Stromschnellen!" 4. = 76
  s2.*16
  \key e \major                          % Dur = der Fluss kommt stolz und glücklich an
  \tempo "Breit und mächtig" 4. = 60
  s2.*16
  \tempo "Ausklang" 4. = 54
  s2.*8
}

% ---------------------------------------------------------------------
%  BAUSTEINE (werden unten in den Stimmen mehrmals benutzt)
% ---------------------------------------------------------------------

% Die Fluss-Melodie in Moll (16 Takte). Sie steigt und fällt wie Wellen.
themaMoll = \fixed c' {
  g4.( fis8 e b) | a4 g8 fis4 e8 | dis4.( e8 fis g) | fis2. |
  g4.( a8 b c') | d'4 c'8 b4 a8 | g4 fis8 e4 dis8 | e2. |
  b4.( c'8 d' e') | d'4 b8 g4 b8 | a4.( b8 c' a) | b2. |
  c'4.( b8 a g) | fis4 a8 c'4 b8 | a4 g8 fis4 dis8 | e2. |
}

% Dieselbe Melodie in Dur: aus g wird gis, aus c wird cis – sofort klingt sie stolz.
themaDur = \fixed c' {
  gis4.( fis8 e b) | a4 gis8 fis4 e8 | dis4.( e8 fis gis) | fis2. |
  gis4.( a8 b cis') | dis'4 cis'8 b4 a8 | gis4 fis8 e4 dis8 | e2. |
  b4.( cis'8 dis' e') | dis'4 b8 gis4 b8 | a4.( b8 cis' a) | b2. |
  cis'4.( b8 a gis) | fis4 a8 cis'4 b8 | a4 gis8 fis4 dis8 | e2. |
}

% Die zwei Quellen: kleine schnelle Tonkreise wie sprudelndes Wasser
quelleA = \fixed c'' { e16 fis g fis e b, e fis g fis e b, }
quelleB = \fixed c'' { e16 fis a g fis e dis e fis e dis b, }
quelleC = \fixed c'' { c16 d e d c b, a, b, c b, a, g, }
quelleD = \fixed c'' { b,16 cis dis e fis g a g fis e dis b, }
quelleE = \fixed c'' { e16 fis gis fis e b, e fis gis fis e b, }   % die Quelle in Dur, ganz am Ende

% Wellen der Harfe: rauf und runter durch einen Akkord, immer weiter
wEm   = \fixed c' { e16 g b e' b g e g b e' b g }
wAm   = \fixed c' { e16 a c' e' c' a e a c' e' c' a }
wHs   = \fixed c' { dis16 fis a b a fis dis fis a b a fis }      % H7: will unbedingt zurück nach e
wC    = \fixed c' { e16 g c' e' c' g e g c' e' c' g }
wG    = \fixed c' { d16 g b d' b g d g b d' b g }
wDs   = \fixed c' { d16 fis a c' a fis d fis a c' a fis }
wF    = \fixed c' { f16 a c' f' c' a f a c' f' c' a }
wAmH  = \fixed c' { e16 a c' e' c' a dis fis a b a fis }
wDim  = \fixed c' { e16 g ais cis' ais g e g ais cis' ais g }   % verminderter Akkord = Gefahr!
wE    = \fixed c' { e16 gis b e' b gis e gis b e' b gis }
wA    = \fixed c' { e16 a cis' e' cis' a e a cis' e' cis' a }
wFism = \fixed c' { fis16 a cis' fis' cis' a fis a cis' fis' cis' a }
wAH   = \fixed c' { e16 a cis' e' cis' a dis fis a b a fis }

wellenThema = { \wEm \wAm \wHs \wHs \wC \wG \wAmH \wEm
                \wG \wG \wAm \wEm \wC \wDs \wAmH \wEm }
wellenJagd  = { \wC \wC \wG \wC \wC \wF \wG \wC }

% Mondlicht auf dem Wasser (Flöten): leise Wellen in As-Dur
mAs  = \fixed c' { es16 as c' es' c' as es as c' es' c' as }
mDes = \fixed c' { f16 as des' f' des' as f as des' f' des' as }
mF   = \fixed c' { f16 as c' f' c' as f as c' f' c' as }
mEs  = \fixed c' { es16 g bes des' bes g es g bes des' bes g }
mBm  = \fixed c' { f16 bes des' f' des' bes f bes des' f' des' bes }
mDim = \fixed c' { es16 ges a c' a ges es ges a c' a ges }

% Mondnacht (Harfe): langsame, tiefe Akkord-Bögen
hAs  = \fixed c { as,8 es as c' es' c' }
hDes = \fixed c { des8 as des' f' as' f' }
hF   = \fixed c { f,8 c f as c' as }
hEs  = \fixed c { es,8 bes, es g des' g }
hBm  = \fixed c { bes,8 f bes des' f' des' }
hDim = \fixed c { c8 es ges a c' a }
hH   = \fixed c { b,8 fis a dis' fis' dis' }

% Stromschnellen (Geigen): wilde Sechzehntel, das Wasser schäumt
gEm  = \fixed c'' { e16 fis g fis e dis e fis g a g fis }
gC   = \fixed c'' { e16 f g f e d c d e g e c }
gAm  = \fixed c'' { e16 f e d c b, a, b, c d e c }
gF   = \fixed c'' { f16 e f a c' a f e f a c' a }
gDim = \fixed c'' { g16 fis g ais, cis e g e cis ais, cis e }
gH   = \fixed c'' { fis16 g fis e dis e fis a fis dis b, dis }

% Jagdsignal der Hörner: punktierter Rhythmus = Pferde galoppieren
jagdHorn = \fixed c {
  g4 c'8 c'8. d'16 e'8 | g'4. e'4 c'8 | d'8. e'16 d'8 c'4 b8 | c'4. g4. |
  g4 c'8 e'8. f'16 g'8 | a'4 g'8 f'4 e'8 | d'8. e'16 d'8 b4 d'8 | c'2. |
}
geigenJagd = \fixed c' {
  \repeat unfold 6 <e g>8 | \repeat unfold 6 <e g>8 | \repeat unfold 6 <d g>8 | \repeat unfold 6 <e g>8 |
  \repeat unfold 6 <g c'>8 | \repeat unfold 6 <f a>8 | \repeat unfold 6 <d g>8 | <e g c'>2. |
}
bassJagd = \fixed c {
  c4. g,4. | c4. g,4. | g,4. d4. | c4. g,4. | c4. g,4. | f,4. c4. | g,4. d4. | c4. c,4. |
}
paukenJagd = \fixed c {
  c4 c8 g,4 g,8 | c4 r8 r4. | g,4 g,8 g,4 g,8 | c4. r4. |
  c4 c8 g,4 g,8 | c4 r8 r4. | g,4 g,8 g,4 g,8 | c4. c4. |
}

% Dorfhochzeit: ein Tanz zum Mitklatschen
tanzGeige = \fixed c'' {
  d8 g fis g4 d8 | e8 g fis e4 c8 | b,8 d g b4 a8 | a4. d4. |
  d8 g fis g4 d8 | e8 g fis e4 c8 | d8 fis a c'4 fis8 | g4. r4. |
}
tanzFloete = \fixed c'' {
  a8 fis a d'4 a8 | g8 e g b4 g8 | fis8 d fis a4 fis8 | e4. a,4. |
  a8 fis a d'4 a8 | b8 g b d'4 b8 | a8 fis d e4 cis8 | d4. r4. |
}
% "q" heißt: denselben Akkord nochmal. Bass auf 1, Harfe danach = "umm-pa-pa"
harfeTanzA = \fixed c {
  r8 <b d' g'>8 q r8 q q | r8 <c' e' g'>8 q r8 q q | r8 <b d' g'>8 q r8 q q | r8 <a d' fis'>8 q r8 q q |
  r8 <b d' g'>8 q r8 q q | r8 <c' e' g'>8 q r8 q q | r8 <a c' fis'>8 q r8 q q | r8 <b d' g'>8 q r8 r4 |
}
harfeTanzB = \fixed c {
  r8 <a d' fis'>8 q r8 q q | r8 <b e' g'>8 q r8 q q | r8 <a d' fis'>8 q r8 q q | r8 <a cis' g'>8 q r8 q q |
  r8 <a d' fis'>8 q r8 q q | r8 <b d' g'>8 q r8 q q | r8 <a cis' g'>8 q r8 q q | r8 <a d' fis'>8 q r8 r4 |
}
bassTanzA = \fixed c {
  g,4 r8 d4 r8 | c4 r8 g,4 r8 | g,4 r8 d4 r8 | d4 r8 a,4 r8 |
  g,4 r8 d4 r8 | c4 r8 g,4 r8 | d4 r8 a,4 r8 | g,4 r8 r4. |
}
bassTanzB = \fixed c {
  d4 r8 a,4 r8 | e,4 r8 b,4 r8 | d4 r8 a,4 r8 | a,4 r8 e4 r8 |
  d4 r8 a,4 r8 | g,4 r8 d4 r8 | a,4 r8 e4 r8 | d4 r8 r4. |
}

% Begleitung zur Fluss-Melodie
chorThema = \fixed c' {
  <e g b>2. | <e a c'>2. | <dis fis b>2. | <dis fis a>2. | <e g c'>2. | <d g b>2. | <e a c'>4. <dis fis b>4. | <e g b>2. |
  <d g b>2. | <d g b>2. | <e a c'>2. | <e g b>2. | <e g c'>2. | <d fis c'>2. | <c e a>4. <dis fis b>4. | <e g b>2. |
}
chorDur = \fixed c' {
  <e gis b>2. | <e a cis'>2. | <dis fis b>2. | <dis fis a>2. | <e a cis'>2. | <dis fis b>2. | <e a cis'>4. <dis fis b>4. | <e gis b>2. |
  <e gis b>2. | <e gis b>2. | <e a cis'>2. | <e gis b>2. | <e a cis'>2. | <fis a cis'>2. | <e a cis'>4. <dis fis b>4. | <e gis b>2. |
}
hornThema = \fixed c {
  <e b>2. | <e a>2. | <dis a>2. | <dis b>2. | <e c'>2. | <d b>2. | <e a>4. <dis b>4. | <e b>2. |
  <g d'>2. | <g b>2. | <a c'>2. | <g b>2. | <g c'>2. | <fis c'>2. | <e a>4. <dis b>4. | <e b>2. |
}
hornDur = \fixed c' {
  <e b>2. | <e a>2. | <dis a>2. | <dis b>2. | <e a>2. | <dis b>2. | <e a>4. <dis b>4. | <e b>2. |
  <e b>2. | <e gis>2. | <e a>2. | <e b>2. | <e a>2. | <fis a>2. | <e a>4. <dis b>4. | <e b>2. |
}
bassThema = \fixed c {
  e,2. | a,2. | b,2. | b,2. | c2. | g,2. | a,4. b,4. | e,2. |
  g,2. | g,2. | a,2. | e,2. | c2. | d2. | a,4. b,4. | e,2. |
}
bassDur = \fixed c {
  e,2. | a,2. | b,2. | b,2. | a,2. | b,2. | a,4. b,4. | e,2. |
  e,2. | e,2. | a,2. | e,2. | a,2. | fis,2. | a,4. b,4. | e,2. |
}

% ---------------------------------------------------------------------
%  DIE STIMMEN
% ---------------------------------------------------------------------

% --- Flöten: die Quellen am Anfang, später glänzen sie über der Melodie
floeten = {
  % 1 Quellen: zwei kleine Bäche sprudeln
  <>\pp \quelleA \quelleA \quelleB \quelleB
  \quelleA \quelleA \quelleC \quelleC
  <>\p \quelleA \quelleB \quelleD \quelleD
  % 2 Der Fluss: beim zweiten Mal singen die Flöten die Melodie eine Oktave höher mit
  R2.*16
  <>\mf \transpose c c' \themaMoll
  % 3 Jagd
  R2.*8
  <>\f \transpose c c' \jagdHorn
  % 4 Dorfhochzeit: im Mittelteil haben die Flöten den Tanz allein
  R2.*8
  <>\mf \tanzFloete
  <>\f \tanzGeige
  % 5 Mondnacht: Mondlicht glitzert auf dem Wasser
  <>\pp \mAs \mAs \mDes \mAs \mF \mDes \mEs \mAs
  \mAs \mDes \mAs \mF \mBm \mEs \mAs \mAs
  \mAs \mF \mDim \wHs
  % 6 Der Fluss
  <>\f \transpose c c' \themaMoll
  % 7 Stromschnellen: lange schrille Töne, dann wilde Läufe
  \fixed c'' { b2.\ff~ | b2. | c'2.~ | c'2. | c'2.~ | c'2. | c'2.~ | c'2. | }
  \transpose c c' { \gEm \gEm \gC \gAm \gDim \gDim \gH \gH }
  % 8 Breit und mächtig
  <>\ff \transpose c c' \themaDur
  % 9 Ausklang: die Quelle vom Anfang kommt nochmal, jetzt in Dur
  R2.*3
  <>\p \quelleE <>\pp \quelleE \quelleE
  \fixed c'' { e4.\ff r4. | e2.\fermata | }
}

% --- Hörner: Jagdsignale und ein warmer, voller Klang
hoerner = {
  R2.*12
  R2.*16
  <>\mp \hornThema
  <>\f \jagdHorn
  <>\ff \jagdHorn
  R2.*16
  <>\f \transpose c' c \tanzGeige        % die Hörner tanzen eine Oktave tiefer mit
  R2.*12
  \fixed c' { <des f>2.\pp | <des g>2. | <c es>2.~ | <c es>2. | }
  R2.*4
  <>\mf \hornThema
  % Stromschnellen: harte Stöße (">" = Akzent, besonders laut anspielen)
  \fixed c {
    <e b>8\ff-> r r <e b>4.-> | <e b>8-> r r <e b>4.-> |
    <g c'>8-> r r <g c'>4.-> | <g c'>8-> r r <g c'>4.-> |
    <a c'>8-> r r <a c'>4.-> | <a c'>8-> r r <a c'>4.-> |
    <f c'>8-> r r <f c'>4.-> | <f c'>8-> r r <f c'>4.-> |
    <e b>8-> r r <e b>4.-> | <e b>8-> r r <e b>4.-> |
    <g c'>8-> r r <g c'>4.-> | <a c'>8-> r r <a c'>4.-> |
    <g cis'>2.-> | <g cis'>2. | <a dis'>2.-> | <a dis'>4. <a dis'>4.-> |
  }
  <>\ff \hornDur
  R2.*6
  \fixed c' { <e b>4.\ff r4. | <e b>2.\fermata | }
}

% --- Pauken: Trommelwirbel (viele schnelle Schläge) = Spannung
pauken = {
  \clef bass
  \fixed c { R2.*11 <>\pp \repeat unfold 12 b,16 }
  \fixed c { R2.*16 R2.*7 e,4.\mp r4. | R2.*7 e,4. r4. | }
  <>\f \paukenJagd
  <>\ff \paukenJagd
  \fixed c {
    R2.*16
    <>\mf \repeat unfold 7 { g,8 r r d r r } g,4 r8 r4. |
    R2.*19
    <>\pp \repeat unfold 12 b,16
    R2.*7 e,4.\mf r4. | R2.*7 e,4. r4. |
    % Stromschnellen: Wirbel, Schläge, Wirbel
    <>\f \repeat unfold 24 e,16
    \repeat unfold 4 { e,8 r r e, r r }
    R2.*2
    <>\ff \repeat unfold 24 e,16
    \repeat unfold 2 { e,8 r r e, r r }
    R2.*2
    \repeat unfold 24 b,16
    % Breit und mächtig
    e,4.\f r4. | R2. | b,4. r4. | b,4. b,4. | R2. | b,4. r4. | r4. b,4. | e,4. e,4. |
    e,4. r4. | e,4. r4. | R2. | e,4. r4. | R2. | R2. | r4. b,4. | e,4. e,4. |
    R2.*6
    e,4.\ff r4. | e,2.\fermata |
  }
}

% --- Chor: singt "Aaah" im Hintergrund, wie eine Stimme des Flusses
chor = {
  \fixed c' { R2.*8 <e g b>2.\pp | <dis fis b>2.~ | <dis fis b>2.~ | <dis fis b>2. | }
  <>\p \chorThema
  <>\mp \chorThema
  R2.*16
  R2.*24
  % Mondnacht: hier ist der Chor am schönsten, ganz leise und geheimnisvoll
  \fixed c' {
    <es as c'>2.\pp | <es as c'>2. | <f as des'>2. | <es as c'>2. | <f as c'>2. | <f as des'>2. | <es g des'>2. | <es as c'>2. |
    <es as c'>2. | <f as des'>2. | <es as c'>2. | <f as c'>2. | <f bes des'>2. | <es g des'>2. | <es as c'>2.~ | <es as c'>2. |
    <es as c'>2. | <f as c'>2. | <es a c'>2. | <dis fis a>2. |
  }
  <>\mf \chorThema
  \fixed c' {
    <e g b>2.\f~ | <e g b>2. | <e g c'>2.~ | <e g c'>2. | <e a c'>2.~ | <e a c'>2. | <f a c'>2.~ | <f a c'>2. |
    <e g b>2.\ff~ | <e g b>2. | <e g c'>2. | <e a c'>2. | <e g ais>2.~ | <e g ais>2. | <dis fis a>2.~ | <dis fis a>2. |
  }
  <>\f \chorDur
  \fixed c' {
    <e gis b>2.\mp | <e a cis'>2. | <dis fis b>2. | <e gis b>2.\p~ | <e gis b>2.~ | <e gis b>2. |
    <e gis b e'>4.\ff r4. | <e gis b e'>2.\fermata |
  }
}

% --- Harfe: das Wasser, das die ganze Zeit fließt
harfe = {
  R2.*4
  <>\p \wEm \wEm \wAm \wAm \wEm \wHs \wHs \wHs
  <>\mp \wellenThema \wellenThema
  <>\mf \wellenJagd \wellenJagd
  \harfeTanzA \harfeTanzB \harfeTanzA
  \clef bass
  <>\pp \hAs \hAs \hDes \hAs \hF \hDes \hEs \hAs
  \hAs \hDes \hAs \hF \hBm \hEs \hAs \hAs
  \hAs \hF \hDim \hH
  \clef treble
  <>\mf \wellenThema
  <>\f \wEm \wEm \wC \wC \wAm \wAm \wF \wF
  <>\ff \wEm \wEm \wC \wAm \wDim \wDim \wHs \wHs
  <>\f \wE \wA \wHs \wHs \wA \wHs \wAH \wE
  \wE \wE \wA \wE \wA \wFism \wAH \wE
  <>\mp \wE \wA <>\p \wHs \wE <>\pp \wE \wE
  \fixed c' { <e gis b e'>4.\ff r4. | <e, b, e gis b e'>2.\fermata | }
}

% --- Geigen: sie singen die Fluss-Melodie
geigen = {
  R2.*12
  <>\mf \themaMoll
  <>\f \themaMoll
  <>\f \geigenJagd
  <>\ff \geigenJagd
  <>\mf \tanzGeige
  R2.*8
  <>\f \tanzGeige
  % Mondnacht: ganz hohe, lange Töne – wie Nebel über dem Wasser
  \fixed c'' {
    es2.\pp | c4. es4. | f2. | es4. c4. | c4. as,4. | des4. f4. | es2. | c2. |
    es4. as4. | f2. | es4. c4. | as,4. c4. | des2. | g,4. bes,4. | as,2.~ | as,2. |
    c2. | c4. as,4. | a,2. | b,2. |
  }
  <>\f \themaMoll
  <>\f \gEm \gEm \gC \gC \gAm \gAm \gF \gF
  <>\ff \gEm \gEm \gC \gAm \gDim \gDim \gH \gH
  <>\ff \themaDur
  % Ausklang: der Anfang der Melodie, ganz leise, dann zwei große Schlussakkorde
  \fixed c' {
    gis4.\mf( fis8 e b) | a4 gis8 fis4 e8 | dis4.\p( e8 fis gis) | e2.~ | e2.\pp~ | e2. |
    <gis b e'>4.\ff r4. | <gis b e'>2.\fermata |
  }
}

% --- Kontrabässe: das tiefe Flussbett unter allem
kontrabass = {
  \clef bass
  \fixed c { R2.*4 e,2.\pp~ | e,2.~ | e,2.~ | e,2. | e,2. | b,,2.~ | b,,2.~ | b,,2. | }
  <>\mf \bassThema \bassThema
  <>\f \bassJagd
  <>\ff \bassJagd
  <>\mf \bassTanzA \bassTanzB
  <>\f \bassTanzA
  \fixed c {
    as,2.\pp | as,2. | des2. | as,2. | f,2. | des2. | es,2. | as,2. |
    as,2. | des2. | as,2. | f,2. | bes,,2. | es,2. | as,2.~ | as,2. |
    as,2. | f,2. | c,2. | b,,2. |
  }
  <>\mf \bassThema
  % Stromschnellen: Oktavsprünge in Achteln treiben alles nach vorn
  \fixed c {
    <>\f \repeat unfold 2 { e,8 e e, e e, e } \repeat unfold 2 { c,8 c c, c c, c }
    \repeat unfold 2 { a,,8 a, a,, a, a,, a, } \repeat unfold 2 { f,8 f f, f f, f }
    <>\ff \repeat unfold 2 { e,8 e e, e e, e } c,8 c c, c c, c | a,,8 a, a,, a, a,, a, |
    \repeat unfold 2 { g,8 g g, g g, g } \repeat unfold 2 { b,,8 b, b,, b, b,, b, }
  }
  <>\ff \bassDur
  \fixed c { e,2.\mp | a,2. | b,2. | e,2.\p~ | e,2.\pp~ | e,2. | e,4.\ff r4. | e,,2.\fermata | }
}

% Hier wird alles zusammengelegt. Jede Stimme bekommt "global" (Tonart, Tempo).
musik = <<
  \new Staff \with { instrumentName = "Flöten"      midiInstrument = "flute" }             << \global \floeten >>
  \new Staff \with { instrumentName = "Hörner"      midiInstrument = "french horn" }       << \global \hoerner >>
  \new Staff \with { instrumentName = "Pauken"      midiInstrument = "timpani" }           << \global \pauken >>
  \new Staff \with { instrumentName = "Chor"        midiInstrument = "choir aahs" }        << \global \chor >>
  \new Staff \with { instrumentName = "Harfe"       midiInstrument = "orchestral harp" }   << \global \harfe >>
  \new Staff \with { instrumentName = "Geigen"      midiInstrument = "string ensemble 1" } << \global \geigen >>
  \new Staff \with { instrumentName = "Kontrabässe" midiInstrument = "contrabass" }        << \global \kontrabass >>
>>

% Notenblatt (PDF)
\score { \musik \layout { } }

% Klang (MIDI)
\score { \unfoldRepeats \musik \midi { } }
