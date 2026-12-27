# shop-counter-tablet: notes (2026-12-27)

**Shot.** 75 mm, f/5, 1.12 m away, 7 degrees above the counter. Sharp: the tablet. Behind: twine, a paper roll on an iron
cutter, shelves of stoneware and folded linen, towels on a rail. In front of them, top right: a price tag on an iron bar.

**Built.** Helpers and `Kit` come from `lecture-hall-laptop`. The folio is one sheet with a sewn ridge that holds the
tablet's lower edge, and a prop behind. One real sun through a window frame (never seen) at the left; a few area lamps for
sky and room; one small lamp is linked to the bell only. No texture files.

**Screen.** One shader: a strip of twelve rows that repeats, and two keyed values (rows scrolled, rows ticked).
`emission_sampling = 'FRONT'`: do not remove. Marks are upright strokes and dots.

**Motion.** 12 ticks, 21 frames apart, 5 frames each; two scrolls of six rows in 8 frames (from 139 and 289). Tag: 0.625 s a
swing (97 mm pendulum), two draughts. A shadow crosses twice, near frames 40-90 and 205-265; it is a sheet that lets the sun through at its edges (`passer_by`). A solid figure darkened the tag in one frame (251), like a flicker: do not go back to one. Camera: 1.5 degrees each way.

## Measured
- 140.1 s for the 1920x1080 frame at 64 samples, 4 threads.
- 640x360, 24 samples, frame 1 vs 301: mean 0.013 of 255, largest 10. Camera, screen, tag and shadow values are identical.
- Motion test, 300 frames at 960x540, 16 samples: mean step 1.10, last to first frame 1.01, no violet. The only lone jumps are the two
  list scrolls (frames 141 and 291).
- Shelves at most 185 of 255 (0.15% of that area over 180). No violet in the strip.

## Still weak
- The tablet takes about a quarter of the frame; at small size the ticks read, the strokes do not.
- The hanging tag is grey-brown and plain; its eyelet is lost in the blur.
- The bar near the lens leaves the frame, so its stand is not seen.
- Smears on the glass are hardly visible. The counter shows little wear at this distance.
- The shadow has no shape on purpose: it reads as light changing, not as a person.
