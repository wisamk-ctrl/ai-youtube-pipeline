# circuit-board-chip: notes (look test 2026-12-31)

`tex/` (a stain map for flux residue and dust) is written again on every run.

**Shot.** 90 mm, f/13, 198 mm from the aim point, 15.5 degrees above the board, looking 33 degrees across it. f/8 left the package unreadable.
Sharp: the near half of the chip, its capacitors, the traces to the gold pads.

**Built in geometry** (mm): 28 x 28 package on solder balls (0.8 pitch), stepped substrate, 13.2 x 11.2 bare silicon die with a chipped edge,
underfill, capacitors with solder fillets; traces as 0.06 mm ridges under the mask, serpentines, tented and open vias, 13 gold pads with one
trace each; QFNs, coil, crystal, memory packages, chokes, cans, heat sink. An occupancy grid keeps nets apart: a trace that meets another ends in a via.
There is also a connector (behind, right) that is hardly seen.

**Motion** (`lamp_at`, `cam_at`). A 72 mm line lamp, 23 mm over the board and out of shot, crosses from left to right at 0.49 mm a frame (over the chip at frame 150).
It wraps round outside the picture at 1e-4 of its power. Camera: closed ellipse, 1.6 degrees each way, 7 mm push. Nothing glows.

## Measured
- 1920x1080, 64 samples, 4 threads: 162.8, 217.9 and 209.9 s (near-identical versions; shared machine).
- Frame 301 vs 1 (640x360, 24 samples, of 255): mean 0.020, largest 17. 300 vs 1: 0.642; 299 vs 300: 0.653.
- Frame 301 alone vs reached from two frames earlier: difference 0.
- Five neighbouring frames at 1920x1080, 64 samples (die and capacitors 196-200; coil, gold, QFN 178-182): there-and-back change
  mean 0.11 to 0.15, worst 40 px tile 0.62. Measured before the last changes to gold colour, marks, fill lights and routing.
- Final still: 2.05% of pixels over 200, 0.30% over 245 (solder and die edge).

## Still weak
- For about 70 frames round the loop point the lamp is outside the picture: only the camera moves then.
- Render time is over the 150 s aim and, on a busy machine, over 200 s.
- The gold pads nearest the lens go pale while the lamp is over them.
- The far corners of the package and the front of the board are soft; the QFN at the right is cut by the frame.
- Flux residue and dust are very faint. The heat sink is dark; the chokes behind read as plain blocks.
- The coil's copper is a second warm colour beside the gold.

## Motion test (300 frames, 960x540, 16 samples)
Pass. Frame-to-frame change mean 0.82, largest 1.13 at frame 130, loop point 0.61 (of 255). No lone jumps. Blown at most 0.05%, no violet.
There-and-back change mean 0.18, worst tile 0.62. Five small tile steps (largest 4.1) as the lamp crosses the capacitors; smooth by eye at frames 98-100 and 140-142.
