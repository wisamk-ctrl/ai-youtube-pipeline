# server-memory-modules: notes (look test and motion test 2026-12-29)

`tex/` is written again on every run.

**Shot.** 103 mm, f/10, 238 mm away, 37 degrees off the module's face, 7.5 degrees above the board. Sharp: the first two memory
packages. Behind the near module: four seated modules, a heat sink, connector leads, the chassis wall, all soft.

**Built in geometry** (mm): 133 x 31 module, 0.85 contact pitch, packages 9.6 x 13.2 on solder balls with a pin-1 dimple, resistor packs,
capacitors with solder fillets, socket with contact springs, guide tower, lever latch. **Drawn:** traces, pads, outlines, laser strokes.

**Motion** (`state(f)` in scene.py). 4-90 the head lowers the module 8.2 mm and presses it home; 97-148 the fingers open and the head
backs off; 158-211 it returns and grips; 214-297 it lifts. The latch angle comes from the module's height: its lower edge pushes the
latch's foot, the hook swings into the side notch. `--loop-only` checks latch against module in every frame: 0 collisions.
The module never leaves its guides. The warm lamp follows the head and drifts 15 mm along the row.

## Measured
- 155.3 s for the 1920x1080 frame at 64 samples, 4 threads.
- Frame 1 vs 301 (640x360, 24 samples, 0..255): mean 0.043, largest 17. 300 vs 1: 0.605; 1 vs 2: 0.612.
- One frame alone vs reached from two frames earlier: difference 0 (frames 120 and 301).
- Three neighbouring frames at 2560x1440, 64 samples (chips, traces, contacts, resistor packs): no moire. Fine dust on the chips
  fizzed at first and followed the world, not the module; fixed.

## Still weak
- Seated (about frames 90 to 214) the gold is hidden, as on a real board.
- From about the fifteenth contact on the gold blurs into one band.
- The background is dark and very soft: the heat sink reads as depth, not as a heat sink.
- While the head is up, only the head, lamp and camera move.
- The gripper finger is plain, and the clearance check does not cover it. The latch and guide tower are simple in shape.
- A few dust specks touch the laser strokes on the first package.

## Motion test (2026-12-29, 960x540, 16 samples, all 300 frames): passed
- Mean step 1.60 of 255, largest 5.36 (frame 81, the module being pressed home); seam 0.58; no lone jumps, no violet.
- 12 tile jumps, mostly the small blurred solder highlights at the top right twinkling (up to 32 of 255 at frame 231). Frames 229 to 233 of that corner
  at 1920x1080 and 64 samples: steady from frame 230 on (117 to 120 at the brightest, against 95 to 130). It was the test's low sampling, not the scene.
- A small glint in the slot's far end at frames 262 to 264: seen in the test only, not checked at 64 samples.
