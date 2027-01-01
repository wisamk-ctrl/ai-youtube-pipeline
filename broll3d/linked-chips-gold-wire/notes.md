# linked-chips-gold-wire: notes (look test 2027-01-01)

`tex/` (the drawings on the four dies) is written again on every run. One Blender unit is one MILLIMETRE, so the f-number in the file is not the lens maker's.

**Shot.** 80 mm lens, 15.9 mm from the aim point, 14.5 degrees above the carrier, 34 degrees across it, opening 0.42 mm.
Sharp: the near row of loops and the upper half of the front die.

**Built in geometry** (mm): four dies of 3.1 to 3.5, 0.36 thick, chipped rims, sawn sides, a bead of die-attach glue, clear gaps of about 1.1 to 1.3.
26 gold wires of 0.066, each with a squashed ball, a collar, a loop and a flattened stitch. Ceramic carrier with printed silver lines, film resistors and capacitors with
solder fillets; the wall of the package; the ceramic tool of a wire bonder with the next ball on its wire.

**Motion** (`stage_at`, `lamp_at`). The stage travels 1.24 mm across the view and back, at rest at frames 1 and 151. The lamp carriage travels 16 mm along the wires and back,
40 frames later, so one of the two always moves. In the file the module stands still and lens, lamps and tool slide the other way: same picture, cheaper motion blur.

## Measured
- 1920x1080, 64 samples, 4 threads: 141.8 and 114.4 s (near-identical versions).
- Frame 301 vs 1 (640x360, 32 samples): difference 0. 299 vs 300: 0.96; 300 vs 1: 0.74 (mean, of 255).
- Frame 301 reached from 251 and from 300: difference 0.
- Frames 74-78 at 1920x1080, 64 samples, stage at full speed (about 3.5 px a frame): there-and-back change after matching the movement,
  mean 0.74, worst 48 px tile 1.67 (of 255). By eye the wires hold still; the residue is in the wires' reflections and the finest lines on the die.
- Final still: 3.0% of pixels over 200, 0.5% over 245 (gold and solder).

## Still weak
- The fourth die (behind, centre) is mostly hidden by loops; the one behind at the left leaves the frame for part of the loop.
- The highlight on the loops shifts only softly; the warm sheen passing from die to die is the stronger effect.
- The near die goes pale when the lamp is over it, and its block pattern can read as a mosaic.
- The wires are high for their span and, at the right, the last three cross in the picture.
- The background is the package wall and soft dark shapes; the microscope itself is not recognisable.
- The bonding tool does not move.

**Motion test: passes.** Step between frames: mean 2.99, max 4.16 at 89, seam 0.73 (0..255). Nothing blown, no violet, no lone jumps. Three tiles over the
blurred far wires were flagged (104, 248, 256); cropped neighbours show steady camera travel and no blink. The front wires do not twinkle.
Weak: the front die pales for a moment as the lamp passes; the fourth chip is mostly hidden; the tool behind stands still.
