# gpu-rack-status-lights: notes (2026-12-24; the founder approved the motion test)

**Motion test (all 300 frames, 960x540, 16 samples, 4 threads):** frame-to-frame difference 1.35 to 2.25 of 255 (mean
1.87); frame 300 to frame 1 = 2.07; no lone jump in the whole frame; no violet; at most 0.02% of pixels near white.
**Preview noise:** at 16 samples a few far, blurred lights at the right edge dim or appear for one or two frames (143 to
144, 162 to 166). At 64 samples, the master's setting, frames 142 to 146 and 161 to 166 hold steady (largest step in the
worst tile 6.4 before, 2.5 after). The other frames were not repeated at 64.
**Changed after the look test:** the point light inside the gold lens is 15 times weaker (0.006, was 0.09): it painted a
yellow strip on the server's side.

**Shot.** 80 mm, f/2.8, 0.90 m from the aim point, 26 degrees off the rack fronts, 6 degrees above. Sharp: the machined
pull handle of a 2U server and the light column on its ear, whose third element is the one gold light. Above it a 2U chassis of upright
accelerator sleds with latch levers; below it a 1U switch full of braided cables; the neighbour racks are soft on both sides.

**Built in geometry** (no image textures, no `tex/`): 19-inch units on a 44.45 mm grid, 600 mm rack pitch; honeycomb with
real cell walls and chamfers; handles, screws, knurled thumbscrews, cages, plugs with pull tabs, braided cables. Units sit
up to 0.5 mm out of line. No text, logo or label is drawn.

**Light.** A small warm key from down the row, spread limited so it falls off before the next rack; a cool fill from behind the
lens; a slim card for the handle's highlight. The lights are not sampled as lamps, except that the gold one has a small
point light inside its lens.

**Motion.** Camera: closed ellipse, 1.6 degrees each way, 4.5 cm push. Lights: 1109, each with its own list of soft pulses on a
300-frame circle, rises of 6 to 9 frames and falls of 8 to 13 for the activity lights, bursts with rests between; others
swell slowly or stay on. Gold swells three times a loop. Lights far from the hero are driven up to 4.2 times harder so that
their out-of-focus discs hold: a cheat.

## Measured
- 132.6 s for the 1920x1080 frame at 64 samples, 4 threads. 11 to 12 s a 960x540 preview at 16 samples.
- Light levels: frame 301 identical to frame 1; largest change of any light in one frame 0.23 of its range.
- Pictures, 960x540, of 255: frame 1 vs 301 = 0.14 (0.009% of pixels differ by more than 8), not bit-identical; the same
  frame rendered twice is identical. The cause was not traced. Frame 300 vs 1 = 2.07, frame 1 vs 2 = 2.10.
- Moire: over frames 1 to 6 at 960x540, the frame-to-frame residue left after removing steady motion follows the cell edges
  and shows no bands; it is highest (4.8 of 255) on the sharp honeycomb of the upper left sled.

## Still weak
- Beyond the sharp zone the honeycomb turns into soft horizontal lines (the raking angle). Rescaling to other sizes was not
  tried.
- The gold light is small, about 25 pixels wide at 1080p.
- Some lights far down the row merge into short green smears.
- The copper cables are orange-brown and compete a little with the gold.
- Most of the metal shares one warm grey; the left rack is a large soft shape.
- The plugs' metal looks dusty and flat; no single connector is fully sharp.
