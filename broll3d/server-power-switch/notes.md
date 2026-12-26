# server-power-switch: notes (motion test checked 2026-12-26)

**Shot.** 90 mm, f/8, 430 mm away, 32 degrees off the unit's face, 8.5 degrees above. Hero: a machined brass toggle, standing at I,
between the two ears of a folded steel guard. Around it: perforated vent, engraved I and O, green glass pilot lamp with an arched
filament, 66 mm cooling fan behind a wire guard, mains plug with its wire retaining bail and a braided cord. Behind: next rack, soft.
f/8 is outside the usual f/2.8 to f/5.6: the lever points partly at the lens and is 26 mm deep.

**Built in geometry**, millimetres; one drawn texture, tex/face.png (scratches, chips, engraving, hand polish), made on every run.
Marks: upright strokes and dots only; I and O are the ordinary symbols.

**Motion.** Fan: 5 whole turns, 6 degrees a frame against a 51.4 degree blade pitch, so no strobing. Lamp: two breaths, 10 to 100%,
never 0. Camera: closed ellipse, 2.6 degrees each way, 20 mm push. The switch never moves.

**Measured.** 113.6 s per 1080p frame. Camera, fan, lamp: frame 301 equals frame 1. Pictures at 960x540, 16 samples: 1 vs 301 mean
0.039 of 255 (largest 22); 300 vs 301 = 1.96, 299 vs 300 = 1.94. Before the last finish changes, frames 140 to 151 stepped evenly
(1.95 to 2.06), largest there-and-back change 2.4 in one tile on the fan (its blades pass there). Blown 0.12%, violet 0. 
**Motion test** (300 frames, 960x540, 16 samples): steps 1.74 on average (1.24 to 2.09), loop join 1.97, no lone jumps. The quick local
changes are the fan blades passing; the vent does not shimmer.

**Cheats.** The lamp is excluded from two lights (light linking), or their mirror image hides the filament. The fan turns slowly
(30 rpm). A brass bat toggle this size is industrial, not what a stock server power supply carries.

**Still weak.** The lever's tip covers the lower part of the fan. The lamp's breath is small on screen. The vent at the left is the
busiest area. The plug takes a brownish tone from the warm key. The fan is soft, so its turning is quiet at small sizes.
