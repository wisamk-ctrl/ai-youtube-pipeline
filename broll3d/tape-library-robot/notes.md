# tape-library-robot: notes (v2; motion test checked 2026-12-26)

**What is honest here.** The machine moves tape cartridges, on which data centres keep archives and backups. It does not show
software, an AI agent or data being processed, and no cartridge goes into a drive. Under a line about software it is a picture of the
idea "work done by a machine, without people". The machine and the cartridges are invented, no maker's shape.

**v2 changes: materials and marks only.** Mechanism, motion, framing and lights as in v1.
- Gripper casing, camera back, bearing block, slide, motor, pulleys: even bead-blasted aluminium with a very fine grain, thin bright
  edges, five hairline scratches. The cloudy mottling is gone.
- Brass jaw: brushed along its length, light and dark bands, face shaded as slightly crowned, dull round the screws and at the edges.
- Hub ring and all labels darker; label strokes fewer and wider (0.5 to 0.78 mm), because thin ones changed shape in the preview.
- Eight faint rubbed marks run round the deck's belt, exactly in step with gripper and pulleys. The long belt's teeth already moved.

**Shot.** 82 mm, f/4.5, 850 mm from the aim point, 33 degrees off the wall, 10 degrees above. Sharp: the jaws and the cartridge.
Around: picker deck with belt drive, motor, back plate, small camera, greased rail, cable chain; rows of cartridges; far right, soft
drive fronts with two still green lamps.

**Motion (300 frames).** 1..150: jaws close, 114 mm pull, 90 mm glide (three slots), push into the empty slot, jaws open, back off
24 mm, come in again. 151..300: the same way back. The chain rolls, the belt pulleys turn, the camera follows part of the glide.
Improved on the brief: the cartridge changes slots instead of going back into its own.

**Gold.** The pair of brass jaws (one is seen); in view through the whole loop because the slot to the left of each used slot is empty.

**Built in geometry** (millimetres, no image textures). Cartridge 102 x 105.4 x 21.5 mm, slots at 30 mm, rows at 132 mm; hub side as a
0.34 mm height field. Marks are strokes and dots on one pitch, never letters or codes.

## Measured (v2)
- 137.0 s for the 1920x1080 frame at 64 samples, 4 threads.
- All positions, belt marks and the camera: frame 301 identical to frame 1. Pictures (960x540, 16 samples, 0..255): 1 vs 301 mean
  0.047, largest 40 (not bit-identical, cause not traced); 300 vs 1 = 0.93.
- `--loop-only`: order of events, and at 23 frames of the first half no mesh of cartridge, jaws, gripper, picker, wall and pulleys touches.
- Still, 0..255: hub teeth 125 on their lit faces (90th percentile; glints to 155, gaps near 0), hero label at most 126, wall labels at
  most 96, jaw face about 134, its lit edge 239 to 241.
- Shimmer, frames 54 to 61 (preview, during the glide), after lining the frames up: there-and-back change 0.84 on the hero label, 2.65 on
  the hub ring. By eye the teeth hold their shape; the smallest label strokes still change a little at 960x540.
- Motion test (300 frames, 960x540, 16 samples): loop join 0.93, no lone jumps, none in any tile. Steps run from 0.46 to 9.85 because the picker
  moves and stops.

## Still weak
- The jaw's lit edge is pale, nearly peach, not deep gold.
- The hub's teeth are fine; they held steady in the motion test.
- The belt marks are quiet, and read as marks only when they move.
- The small camera is seen from behind: no glass. The motor and the chain are cut by the frame's lower edge.
- A real picker also moves up and down; here only along the row.
