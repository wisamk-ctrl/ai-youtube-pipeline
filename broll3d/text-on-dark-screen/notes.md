# text-on-dark-screen: notes (look test, 2026-12-31)

**Shot:** the lower part of a 24-inch monitor in a dark room, 100 mm, f/20, 0.29 m from the glass, 50 degrees off its normal,
rolled 4.6 degrees. Unreadable text appears word by word, a gold bar cursor leads it. In the glass: a dusk window with its
bars and a warm desk lamp (real objects in front of the screen, mirrored by Cycles), fine dust, two broad faint smears.
Moulded black bezel with rubbed edge and scratches; mug, books and desk soft behind. An arm (out of frame) holds the monitor.

**Loop:** the page is a ring of six rows (`ROWS`: a three-line paragraph, a three-item list) that goes round once in 300 frames.
`WORDS` / `PAUSE` time every word; a row scrolls in 8 frames. The cursor blinks once in each long rest (frames 142, 195, 273).
The finished block turns grey as the next begins. The page picture is computed in memory per frame (5 taps across the shutter
while it scrolls); no texture files. Camera and focus are keyed for frames -4 to 307. Run `--check` after any change of timing.

**Marks:** upright strokes and dots only, 0.34 mm wide, 1.2 mm pitch. The lines stop at about 95 mm because
beyond that the last words blurred into solid bars.

**Unlike the others:** code-line-flagged has code and a marked line; log-lines-monitor a table in a rack console;
search-field-typing one input field; phone-assistant-chat a phone. Here prose writes itself.

**Measured:** 1920x1080 at 64 samples, 4 threads, shared machine: 169 s. Frame 301 vs 1 (640x360, 16 samples): 0.016 of 255 mean, 3 at most. Frame 237 alone against
reached from 235: difference 0. The page and camera inputs of 1 and 301 are identical (`--check`).

**Weak:** the right third is quiet, dark glass; the books behind read only as soft stripes; the smears are very faint; the motion
has been seen only as a strip and five neighbouring frames of one crop.

## Motion test
- **First run** (scene_v1.py): every number passed, but by eye the cursor lay over the finished line for 2 to 3 frames at each scroll, and the first
  letters were cut by the left edge at about frames 70 to 105. Now the cursor rises with its new row (`up` in `page`, page grid down to -12 mm) and the
  lens shift is .045 instead of .07.

### Second run (2027-01-01, after the two fixes): pass
- Frame steps of 255: mean 1.13, largest 4.92 at 162 (a scroll); loop point 0.54. Blown 0, violet 0, there-and-back 0.130.
- 103 tile jumps: words appearing, the cursor blinking and stepping, the scrolls. Expected.
- By eye: nine frames at each of the six scrolls (50, 101, 159, 202, 239, 292): the cursor never lies on a line. Left edge at 65-105: no letter cut.
