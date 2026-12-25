# storage-drive-bay: notes (2026-12-25; the founder approved the motion test)

**v2 changes.** Camera, layout and lights are unchanged; only finishes:
- Gold catch and open lever: one even tone, fine brushing, lighter edges, no cloud pattern. The closed levers keep v1's finish.
- Disk label: about 180 down to 122 to 133 of 255, with its own darker ink. Gold: 176 typical, 215 at its brightest.
- Trays from x = 180 mm on (end of the row, next rack): matt finishes with more contrast between lever, vent and marked plate, so the
  blur keeps their rhythm without glints. A cheat: matt grey, not steel. Upper right rack: median 60 to 82 of 255.

**Shot.** 80 mm, f/5.6, 560 mm from the aim point, 33 degrees off the row, 9 degrees above. Sharp: the outer half of a 3.5-inch hard
disk pulled 100 mm out on its tray, and the tray's front. Before it four closed trays, behind it the rest of the row, a rack post and
the next rack, all softer.

**Built in geometry** (millimetres, no image textures): 3U shelves on a 133.35 mm grid, 15 bays at 29 mm; perforated vents with real
holes and a little lint; folded steel levers with worn edges; the disk's lid as a 0.33 mm height field (rim, raised face, spindle, screw
wells, breather hole); rails, screws, earthing springs. Marks are upright strokes and dots, one pitch per line.

**Gold.** The zinc-yellow catch that holds a lever shut: seen only where the lever is open.

**Motion.** Camera: closed ellipse, 2 degrees each way, 22 mm push. Activity lights: one per tray, soft white or dull green, some
always dark, own list of soft pulses on a 300-frame circle. The pulled disk is still.

## Measured (v2)
- 142.5 s for the 1920x1080 frame at 64 samples, 4 threads (128.5 s for a near-identical version).
- Camera and lights: frame 301 identical to frame 1; largest change of a light in one frame 0.22 of its range.
- Pictures, 960x540, 16 samples, 0..255: frame 1 vs 301 mean 0.073, largest 42 (not bit-identical, cause not traced); 300 vs 1 = 1.43.
- Label in the six strip frames: at most 133.
- Lit, blurred lights at the right, frames 99 to 104: peaks 194 to 207, 165 to 171 and 163 to 169, no jumps; there-and-back change of the
  right side 0.10 on average, 0.75 in the worst 20 px tile.
- Motion test (all 300 frames, 960x540, 16 samples): steps mean 1.47 (1.31 to 1.62), seam 1.37, no lone jumps, at most 0.01% of a
  frame blown, no violet; there-and-back change 0.35 on average, 1.07 in the worst tile (the perforated fronts).

## Still weak
- A cheat: the lid's round face is turned like a lathe part, so the disk is known at a glance. Real lids are plainer. Some viewers
  may take it for the bare platter.
- The small marked plate on the pulled tray's front is still pale (about 190, level with the gold strip): v2 changed only the disk's label.
- The gold strip takes a slightly olive tone from the cool light; the hook above it is the warmer part.
- The lights are quiet: at small sizes the camera drift is most of the motion.
