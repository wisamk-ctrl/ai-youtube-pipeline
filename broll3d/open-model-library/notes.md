# open-model-library: notes (look test, 2027-01-01)

**Shot.** 80 mm, f/5.6, about 900 mm from a cast-glass block that has been taken out of a rotary archive and stands on its oak counter. Behind it the
archive's open shelves carry other blocks upward; a second borrowed block, the chain, the painted post and a blue aisle with a window are soft.

**Why the hero stands on the counter.** On a shelf it would leave the frame, or the shelves would have to go back and forth. On the counter it is sharp in
every frame, the shelves can run one way without a stop, and "anyone can take one" is in the picture.

**Built in geometry** (mm). Hero 86 x 86 x 100: glass with cut chips and bubbles, pressed steel corners, five layers of brass beads joined by wire. Three
shelf designs with two rows of blocks (glass boxes, round glass, machined steel), gaps, card holders with plain strokes. Front run up, rear run down.

**Glass.** No caustics: shadow rays pass through, tinted, so the lamp reaches the models. Shelf glass roughness 0.05 with little film (at 0.17 it was
milky). The grains once seen at frames 152 and 153 came from the daylight lamp standing too close to the rear run; it is now far off and weaker.

**Changed in v2.** Aisle: one standing rack across it, facing the lens, with file boxes, and a door frame (long shelf edges running away from the lens
blurred into pale diagonal bars). Counter: five oak boards, each its own object with its own grain and tone. The lens looks along it at 4 degrees, so
only streaks of 5 mm and more show across the grain, and any round noise turns into clouds. Hero corners: bent skin, rolled lip, pressed bead, dark
tarnish. All wire in the hero is one even brass. Card strokes 1.5 mm wide at 4.1 mm pitch, because the lens blurs about 3 mm there. f/6.3.

**Motion.** 1.14 mm a frame, three shelves (342 mm) a loop, even speed. Chain link 19 mm, 18 links a loop. Wide and narrow links take turns, so the number
must be even (15 links did not loop); the chain is one repeated pair so that its wear repeats. Shelves run far above and below the frame, or the light
at frame 301 differs from frame 1. Camera: closed ellipse, 20 mm each way. Keys for frames -4 to 307.

**Measured** (v2).
- 121.2 s for 1920x1080, 64 samples, 4 threads (102 and 106 s for near-identical versions).
- Frame 301 vs 1 (960x540, 16 samples, 0..255): mean 0.186, largest 30, 0.07% of pixels over 8.
- Frame 142 alone vs rendered from 140: difference 0.
- Frames 152 to 156, 1920x1080, 64 samples, one crop of the shelves and one of the hero's glass: no grains or blinking seen. These were rendered just
  before the steel corners were darkened; nothing else changed after them. Other parts of the loop were not checked.
- Frame 1, 99th percentile of 255: counter's right end 142 (largest 173, in a screw), upper front corner fold 180 (largest 191), brass 207, card 127.

**Still weak.** A glint in the chipped front edge of the hero is close to white, though tiny. The machined block with the large bore is plain. The
rear run is nearly black. Card strokes on the far cards almost vanish. The aisle boxes are very soft and the door frame is hard to name.

**Motion test: passes.** Step between frames: mean 3.24, max 3.54 at 242, seam 3.19 (0..255). Nothing blown, no violet, no lone jumps. Two tiles were flagged
(a daylight streak on a rising glass jar at 240, the post at 228); cropped neighbours show steady travel. The glint in the hero's chipped edge does not flicker.
