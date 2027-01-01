# linked-data-centres: notes (look test v2, 2027-01-01; v1 still kept as out/look_test_v1.jpg)

**Shot.** 30 mm (the place is the subject), f/1.3, 7.4 m up on a gantry, focus on the near bridge. Building A's wall is at the right edge; the glazed
bridge leaves it beside the lens, 28 m to building B; a second bridge (8 m) goes on from B to C. Coolers on the roofs, generators in the yard.
Cooler, vapour and mesh kit come from data-centre-exterior-night. Gold: one brass cable gland under the junction box.

**Motion.** 11 lamp sections, one after another every 11 frames: up in 18 frames, on for 130, down in 34, never under 42% (BASE).
At frame 1 most of the near bridge is lit; about frames 190 to 230 all sections are low. Fans 5 to 7 turns a loop (at most 8.4 degrees a frame, blade pitch 60).
Camera ellipse 22 cm, push 35 cm. Lamp powers and shader values are set per frame in place(f); everything else is keyed from -4 to 307.

**Changed in v2.** Near generator removed (the others stand in the shade behind the second bridge); walls, doors and generators darker, with rust runs,
soot and dirt at the foot; f/2.8 to f/1.3 so B, C and the coolers fall soft; haze with distance; wet slab ground with puddles; far less cool fill.
Three helper lights (spill1, spill2, spill2_ground) stand for the light the dirty panes scatter outward; they follow the lamps and are kept off
the bridges by light linking, otherwise they show as pale rectangles in the near panes.

**Measured.** 200 s at 1920x1080, 64 samples. 640x360: frame 1 vs 301 = 0.09 of 255 mean (38 at the worst pixel); frame 40 alone vs reached from 38 = 0.
Lamp ramp, second bridge, frames 11 to 39: rises steadily, largest step 2.0 of 255 between neighbours. Yard, frames 148 to 151: 0.18 a frame.
Moire test done on v1 only (bridges, louvre, cables: tiles match at 0.98 to 1.00 after tracking); that geometry is unchanged.

**Weak.** The dry slabs look brownish and smooth, and the puddles mirror sky and walls, not the lit windows (the angle does not allow it). The roll
doors and far generators are now close to black. The lamp wave is gentle. The vapour is thin and a little cloudy in texture. The gland is small.

**Motion test (300 frames): passes.** Mean 1.11, max 1.53 at 287, seam 1.47, no lone jumps and no tile jumps. The vapour, twelve enlarged frames in a row, changes smoothly.
