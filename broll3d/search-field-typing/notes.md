# search-field-typing: notes (2026-12-23; the founder approved the motion test)

`tex/` is written again on every run and is not committed; `out/` named below was on the machine that made the look test.

**Motion test (all 300 frames, 960x540, 16 samples):** frame-to-frame difference 0.20 to 3.89 of 255 (mean about 0.8);
frame 300 to frame 1 = 0.21; no lone jump; nothing near white. The largest steps are the frames in which the
question lifts out of the field (208 to 220).

**Found by the motion test:** the older text dropped to half its brightness in one frame, at 57. It was meant to dim
from the first key (20), but the condition waited until half a loop after the submit. It now dims with the typing. The
look-test stills had not shown it: only the difference between neighbouring frames did.

**What it is:** a macro of a laptop at night, 90 mm, f/5.6, 0.30 m from the glass, 41 degrees off axis, 15 degrees above
it, 5 degrees of roll. The prompt field runs in from the left and leaves the frame on the right; the gold caret is the sharp
detail; older text above, the warm-lit edge of the deck and black keys below are soft. A dim warm lamp mirrors in the
glass, fine dust sits on it. No pen: the keyboard already does the foreground's work.

**Loop** (all from the frame number): frames 1-19 empty field, blinking caret, dim placeholder; from 20 a question
of 9 words / 37 marks is typed at uneven intervals, ending at 180; hold; at 206 it is submitted, the line lifts out over
15 frames and joins the conversation above; from about 230 the answer appears word by word (three lines, to about 288).
One question and answer arrive per loop and the conversation is that pattern repeated, so the display at 301 is
byte-identical to 1. The caret is solid while keys arrive; the blink (32 frames, soft edges) restarts at the last key and
at the submit. Focus follows the caret and eases back in 44 frames after the submit. The camera slides 13 mm and turns
1.6 degrees each way.

**Script:** thin round strokes, x-height 1.7 mm. At 200% (`out/texture_200pct.png`) it looks like an unknown script; no
Latin letter or digit is drawn. Some marks recall other shapes: a w/u-like bowl, a "#"-like pair of stems, a t-like tick.

**Measured**
- 1920x1080, 64 samples, `--threads 2`, machine shared: 216.5 s. Previews (960x540, 16 samples): 16-21 s.
- Seam on previews (of 255): 300 vs 1 = 0.213; 1 vs 2 = 0.208.
- Typing, frames 126-145: 0.27 to 0.58 a frame. Submit and clear, frames 204-233: 0.62 to 3.89, rising and falling
  smoothly with the lift (peak at 213) and the first answer line's step up (2.74 at 223).
- Persistent-data check: frames 205 and 212 inside a run vs alone: at most 1 level of 255 different. Two solo renders of
  205 differ by the same amount, so renders are repeatable to 1 level, not bit-identical (cause not investigated).

**Tried and dropped:** the whole field in frame at 85 mm (a UI mockup); a lamp in front of the glass (its mirror
image blew out half the frame); larger type (read as a foreign alphabet lesson, not as text).

**Still weak**
- Only the last word or two before the caret is sharp; the first words are bright blurred shapes.
- The submit control never appears in the rendered frames, so the submit is only told by the text lifting.
- The black band of bezel and hinge between display and keys is thick and nearly featureless.
- The field's fill is a flat blue; no pixel structure is drawn (at this scale it would alias at 1080p).
- The answer mostly streams beyond the sharp zone. The same answer returns each loop.
- Slower than the other clips; the cause was not looked into.
- The full 300 frames have not been rendered. 1440p has not been tried.
