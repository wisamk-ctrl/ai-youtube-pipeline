# server-hall-locked-door: notes (v2, 2026-12-24; the founder approved the motion test)

**Motion test (all 300 frames, 960x540, 16 samples, 4 threads):** frame-to-frame difference 0.91 to 3.06 of 255 (mean
2.22); frame 300 to frame 1 = 2.95; no lone jump in the whole frame; no violet; nothing blown out.
**Preview noise:** a few small tiles jump for one frame at 16 samples. The two strongest (into frames 296 and 163) were
repeated at 64 samples, the master's setting: 4.6 became 3.4 and 4.5 became 2.9, level with their neighbours.

**Built.** The lock, cylinder, light and screws are height fields (0.12 to 0.2 mm grid): real fillets, paint worn where the
metal is convex, key scratches. The mesh is real wire (3.4 mm, 46 mm openings). Nothing is a texture file. The hall is plain
boxes: it is never in focus. Distance haze is a little emission by depth, not a volume.

**Motion.** The camera drifts sideways 32 mm each way on one closed ellipse, focus held on the lock. The status light
breathes twice (60 to 100%). Seven of nine groups of server lights flicker softly, whole cycles per loop. Keys run past
both ends of the loop: when they began at frame 0, the curve's end handle made frame 1 differ from 301 (0.308 of 255).

v1 (not kept here): the lock worked, the hall read as lockers or a
corridor. v2 keeps the lock, its wear, the key cylinder and the gold light.

- **Racks:** near-black open fronts, 750 mm wide, bright vertical edges, a metal lip under every server (2U or 4U), one
  status light per server in the same place, so the lights stand in columns. Fewer are lit far down the hall, or the
  blur joins them into a pale wall. The aisle is 1.5 m wide and the camera is turned a little toward the right row.
- **Door:** turned 42 degrees to the aisle (was 27), seen about 34 degrees off its face; the lens stands 10 cm below
  the lock (was 3) and 90 cm away. Plain steel on the left: 9 to 11% of the frame. Mesh openings 46 mm (was 34).
- **Light:** the worn edges are a bluish steel that the warm lamp turns neutral; hall light cooler.
- **f/8 stays.** At f/5.6 the lights of neighbouring racks merged and the vertical edges were lost beyond the second rack.

## v2 measured
- 155.4 s for the 1920x1080 frame at 64 samples, 4 threads (v1: 125.3 s).
- 640x360, 24 samples, mean absolute difference on 0..255: frame 1 vs 301 = 0.015 (largest 4); 300 vs 1 = 3.071; 1 vs 2 = 3.015.
- Three consecutive frames (1, 2, 3), 1080p, 64 samples, the right-hand hall and mesh: the blurred lights are clean discs,
  the wires keep their edges. Frame 2 differs from the mean of its neighbours by 1.05 of 255; steps are 3.72 and 3.77.
- No moire in any still.

## v2: still weak
- It moves the most of the three server and chip clips: mesh, racks and lights slide against each other.
- In the second half of the loop the left row narrows to a grey strip with few lights; the right row carries the shot.
- The strip is rendered at 24 samples: its lights look rough there, not at 64.
- The lever's left edge still mirrors the warm lamp faintly. The door's angle to the aisle is a cheat.
- The nearest servers' fronts are plain: no vents or drive bays, only lips and lights.
