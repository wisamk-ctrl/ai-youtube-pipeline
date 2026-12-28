# refinery-at-night: notes (motion test passed 2026-12-28)

**Shot.** 75 mm, f/8, 3.6 m from a 6-inch gate valve on a pipe rack. Valve body, bonnet, yoke and wheel are melted into castings by a voxel
remesh. Weld-neck flanges, studs, weld beads, pressure gauge with a brass bezel (the gold), insulated line and rack beams behind.

**Plant.** Invented. Columns with platforms, caged ladders and overhead lines, open structures, a sphere, tanks, stacks, pipe bridges,
150 to 330 m away; the flare at 520 m. Placed by where they stand in the picture (`at`, `high`). Lamplight is worked out per face in
`bake()` and shown as emission (sampling NONE): no noise, but no cast shadows. Halos, steam and flame are flat sheets, no volumes.

**Motion.** Camera ellipse 8.5 cm each way, 10 cm push. Steam: noise sampled on a circle, one period up per loop; flame the same,
9 and 14 periods. Needle: whole sine waves, about 9 degrees at most each way. Six drops run round the flanges, hang and fall once each.

**Measured.** 94.7 s for the 1920x1080 frame at 64 samples, 4 threads. 640x360, 24 samples: frame 1 vs 301 mean 0.007, largest 7 of 255;
steps 1.58 to 1.59 across the seam (frames 297 to 303). Violet 0%. Dial about 80 of 255.

**Weak.** The small beads on the pipe may sparkle at 16 samples (count: `range(90)` in part "standing water"). The falling drops are small.
The bottom of the frame is dark. The plant's lamps are brighter than the brass.

**Motion test (960x540, 16 samples, 300 frames).** Steps mean 1.14, largest 1.69, seam 1.58, no lone jumps, violet 0, blown 0.02%. Lamps steady; the beads glint faintly.
