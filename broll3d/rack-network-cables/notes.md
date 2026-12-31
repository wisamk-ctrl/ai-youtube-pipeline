# rack-network-cables: notes (look test 2026-12-31)

`tex/` is written again on every run.

**Shot.** 78 mm, f/9, 285 mm away, 61 degrees off the front, 8.5 degrees above. Sharp: the amber boot and its cable. Soft: the bundle, the
rack's post, the next row of racks.

**Built in geometry** (mm): ports 14 apart with folded shields, latch notch, springs and contacts; clear plugs with latch, crimped jacket and
eight conductors; boots with real slots; perforated plate, screws, cage nuts, steel hook, tape strap with nap; far racks unit by unit.
**Drawn:** scratches and the rows of upright strokes. Cables are laid as curves, then `settle()` pushes them apart over frames spread through the loop.

**Motion (v2, 2026-12-31: the first motion test swung too far, as if a hand shook the cables, and the bend flipped to an S).** Twelve loops stir
in the draught, 2 to 4 whole cycles a loop, each differently: the amber one 1.8 mm end to end at mid-span (12 px at 960 wide), the others 2.0 to
2.9 mm (13 to 19 px), at most 0.7 px a frame. The movement is a sin-squared bump: zero at the boot, zero over the last seventh of the loop, so the
bend into the bundle keeps its shape. The rest shape is the one the loops had at frame 150 of the first version (`HANG`). Port lights dip softly (7 to 11 frames each way), irregularly. Frames 70 to 122 a lamp further down comes on, 205 to 268 it
fades (never below 4%). The camera drifts 1.1 degrees each way. `--loop-only` prints ranges and any cables that touch.

## Measured
- 149.2 s for the 1920x1080 frame, 64 samples, 4 threads (adaptive threshold 0.15; at 0.11 it took 247 s).
- 480x270, 24 samples, 0..255 (v2): frame 1 vs 301 mean 0.029, largest 6; 300 vs 301 = 0.58.
- Frame 302 alone vs reached from 300: difference 0.
- Full motion test (v2, 300 frames, 960x540, 16 samples): no lone jumps, step 300 to 1 is 0.50 against a mean of 0.69; five tiles step slightly as the far lamp
  comes on (3.6 of 255 at most). The amber cable's middle travels about 11 px and never jumps.
- (v1 sway) Frames 98 to 102 at 1080p, 64 samples: plugs and boots differ from the mean of their neighbours by at most 0.65 of 255 per 40 px tile. The right-hand
  side (bundle, room) was checked at threshold 0.11 only: mean 0.24, largest 4.6, in one tile (not traced further).

## Still weak
- The room behind is so soft that it reads as racks only faintly; the strap is a brown-grey shape, not clearly tape.
- Only two port lights are plainly in view; the others are half hidden behind plugs.
- The patch panel above shows only its lower edge and four soft loops: the picture is mainly the switch.
- Three pairs of cables still press into each other by 0.4 to 0.7 mm (v1: eleven pairs, up to 2.2 mm), none of them the amber one.
- `out/look_test.jpg` and `out/strip.jpg` are from v1: at frame 150 v2 differs only by small shifts of the cables.
- The highlight along the amber cable is bright and slightly peach; the boot is very clean.
