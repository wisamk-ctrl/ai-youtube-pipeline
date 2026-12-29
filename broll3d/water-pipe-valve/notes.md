# water-pipe-valve: notes (look test 2026-12-28)

**Shot.** 74 mm, f/4, 2.3 m away, nearly level. Hero: a DN200 gate valve, grey-blue cast iron, on a deep green main, its stem leaning 26 degrees towards the lens
(so the handwheel's face shows without looking down). Black handwheel worn to iron, brass stem nut (the only gold), two-start threaded stem, gland, gasket line,
bolts with washers. Left: pressure gauge on its cock, plain strokes only. Behind: in-line pumps, pipes on hangers, small valves, a bulkhead lamp, concrete wall, steel window.

**Motion.** A gearmotor on a bracket turns the handwheel through a roller chain (44 links, 25.4 mm pitch, 11 and 27 teeth): 210 degrees open, a pause, 210 degrees back.
The stem climbs 11 mm through the nut; its thread is left-hand, so anticlockwise opens. The needle swings about 140 degrees, a little late, with a small tremor.
At most 2 degrees a frame and 3.8 mm of chain (pitch 25.4). It was twice that in the first motion test: about 9 links a second passed each point and the chain flickered. Camera: ellipse 2.2 degrees each way, 110 mm push.

**Different from its neighbours.** `refinery-at-night` has a still green valve with a red wheel and a brass gauge, outdoors at night. Here: indoors by day, close, driven
by a motor, black wheel, steel gauge, brass on the nut.

**Built.** All from code, no files. Castings are distance fields turned into meshes, with paint chips on outer corners from the surface's own curvature.

## Measured
- 107 to 130 s for the 1920x1080 frame at 64 samples, 4 threads (the last one, 130 s, on a busy machine).
- Final scene, 480x270, 16 samples: frame 301 (reached from 285) vs frame 1 alone: difference 0. Frames 16, 142 and 293, alone vs reached from earlier frames: difference 0.
- **Trap found:** `use_persistent_data` must stay False here. With it on, the wheel, nut, stem and pinion kept wrong shading once the motor stopped (up to 222 of 255
  between frame 301 and frame 1), so sections of the final render would not have matched. A check on moving frames alone did not show it.
- Frames 77 to 79, wheel and nut at 2560x1440, 64 samples: looked at side by side, no fizz seen (before the last small changes to the gauge).

## Still weak
- The chain has no guard; a modern plant would have one.
- Reversal: the valve opens and closes in ten seconds, faster than a real one this size.
- Bright pins and rollers on the chain are small and still glint a little as they run.
- The grease on the stem is faint. The near pipe's paint is plain. The motor cable simply goes over the back of the main.

## Motion test (300 frames, 960x540, 2026-12-29)
Passed on the second run, at half the first speed. No jumps, violet 0, and the loop closes. There-and-back change on the chain fell from 15.6 to 6.3 of 255
at its worst spot. The other flagged spots are blurred background bars under the camera move.
