# port-container-crane: notes (v1 look test)

**Shot.** 135 mm, f/2, 31.5 m from the box, 1 m above the first tier, 22 degrees off the ship's long axis. A 12.19 x 2.44 x 2.59 m
box hangs from a telescopic spreader (twist-lock housings, flanged beams, short corner guides), headblock, four sheaves with eight falls,
cable basket. Below: first tier with twist locks and crossed lashing rods, lashing bridge with rail. Across the water: a second ship
(stacks, deckhouse, funnel), its quay, four ship-to-shore cranes. All geometry and shaders, no texture files. Marks are plain strokes.

**Motion.** The box hangs 0.86 m above its place at frame 1, lowers (top speed 0.30 m/s), creeps the last 15 cm, far end touches first,
near end by frame 158. The headblock sinks 22 mm as the locks go slack; the ropes take the box again at 206 and it rises (top speed 0.63 m/s)
to where it began. Sway 5.5 cm with the rope's own 10 s period (24.85 m), steadied before landing. Sheaves turn with the falls. Water moves on
closed circles in noise space; far trolleys travel a few metres; the camera drifts 30 cm.
A second box arriving was not used: 10 s would need the first box to vanish and a crane cycle ten times too fast.

**Lessons.** The low light ahead of the lens mirrors off the box's side: with the default specular level all paint turned cream, so it is
almost off on upright faces. Adaptive threshold 0.10 with at least 12 samples more than halved the render time.

**Motion test** (300 frames, 960x540, 16 samples): no lone jumps, no tile jumps, step 300 to 1 is 1.09 against a mean of 1.46.
**Use.** From about frame 206 the same box is lifted again, so the end can read as unloading; for a line strictly about loading use the first 6 to 7 seconds.
