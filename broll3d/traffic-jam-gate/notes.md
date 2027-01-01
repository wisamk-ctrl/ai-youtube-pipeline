# traffic-jam-gate: notes (look test 2027-01-01)

**Shot.** 85 mm, f/9, 420 mm from the gate, 17 degrees above the tray. 86 steel balls (20 mm) crowd a tray in front of one turned steel ring
(70 mm, bore 29 mm) in an old enamelled plate. One brass ball sits beside the ring and never gets through: the only gold.

**Files the scene needs:** `scene.py` and `balls.npz` (160 KB). `tex/` is written again on every run.

**Motion.** A pin in the ring lifts every 50 frames and lets one ball go (6 a loop). The balls' paths are a contact simulation (`sim_dem.c`),
steered softly so that after 300 frames every place is taken again; six balls have left, six have come in out of shot. Near the mouth a small
guiding force stops two balls from wedging for good. Rolling is worked out in `scene.py` from the paths and handed on from place to place, so attitudes
match at the loop too. Camera: closed ellipse, 1.5 degrees.
The sim scripts need scipy; `sim_loop.py 101 103 86 10` then `sim_bake.py r102` is how the file was made.

## Measured
- 1920x1080, 64 samples, 4 threads: 188 s (an earlier heavier version 224 s).
- `--check`: smallest distance between two middles 19.86 mm (20 = touching); frame 301 against 1: 0.
- Frame 301 vs 1 rendered (640x360, 24 samples, of 255): mean 0.05, largest 17 (noise). Frame 101 alone vs reached from 99: difference 0.
- Five neighbouring frames, crowd at rest (240-244, 1080p, 64 samples): there-and-back mean 0.6, worst 40 px tile 1.8. No sparkle seen.
- Final still: 9.3% of pixels over 200, 2.5% over 245.

## Still weak
- The beats are not equal: about frames 110-180 and 205-220 the crowd surges, after frame 1 and 235-250 it is almost still.
- Highlights on the left rows are close to white. The tray itself is hardly seen: the crowd covers it.
- The released ball is quick (up to 9.6 mm a frame as it enters the bore).
- What lifts the pin is out of frame. Background is plain: soft dark shapes only.
- Render time is over the 150 s aim.

**Motion test (300 frames): passes.** Mean 2.21, max 8.08 at 214 (the crowd surges there), seam 1.30, no lone jumps. By eye: the pin lifts, one ball passes, the
pin drops and the next ball takes its place.
