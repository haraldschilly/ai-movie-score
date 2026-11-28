% Settings for the studio preview only (engrave.py passes them with -dinclude-settings).
% Trusted code of the studio, not part of any song: songs may not set output-attributes
% (lysafe refuses it there).
%
% Every note head gets its musical time in the SVG, so the score can show a playhead:
%   data-w    start, in whole notes from the beginning (grob::when)
%   data-l    length in whole notes (0 for notes without their own event)
%   data-sys  number of the system (line of music) it is in, from 0
% Every staff gets class "ly-staff" and data-sys, so the playhead knows how tall a system is.

#(define (studio-system-number grob)
   (let ((sys (ly:grob-system grob)))
     (number->string
      (if (ly:grob? sys)
          (let* ((orig (ly:grob-original sys))
                 (pieces (if (ly:grob? orig) (ly:spanner-broken-into orig) '()))
                 (tail (memq sys pieces)))
            (if tail (- (length pieces) (length tail)) 0))
          -1))))

#(define (studio-moment->string m)
   (number->string (exact->inexact (ly:moment-main m))))

#(define (studio-note-attributes grob)
   (let* ((cause (ly:grob-property grob 'cause))
          (len (and (ly:stream-event? cause) (ly:event-property cause 'length #f))))
     (list (cons 'data-w (studio-moment->string (grob::when grob)))
           (cons 'data-l (if (ly:moment? len) (studio-moment->string len) "0"))
           (cons 'data-sys (studio-system-number grob)))))

#(define (studio-staff-attributes grob)
   (list (cons 'class "ly-staff") (cons 'data-sys (studio-system-number grob))))

\layout {
  \context {
    \Score
    \override NoteHead.output-attributes = #studio-note-attributes
    \override StaffSymbol.output-attributes = #studio-staff-attributes
  }
}
