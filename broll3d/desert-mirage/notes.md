# desert-mirage: notes

S1.6 "AI hallucinations". A low camera (0.86 m, 50 mm, f/4) glides down the right lane of a long, straight desert
highway between Arabian dunes at golden hour. Ahead, the hot asphalt turns into a rippling sheet of "water" that
mirrors the sky, the road posts and an upside-down skyline. The city does not exist: its towers are invisible to
camera rays and show up only in glossy reflections, i.e. only inside the mirage. Seamless 10 s loop.

## How the loop works
- The camera travels exactly PERIOD = 80 m in 300 frames (driver `(frame-1)*80/300`). Every texture is periodic in
  Y with that period. The procedural noise uses circle coordinates (Y mapped onto a circle in noise space). The
  large-scale road surface is a numpy-baked 80 m tile (`tex/road_*_v5.png`; scene.py regenerates it if it is
  missing). Dashes repeat every 10 m, posts every 20 m and shrubs every 80 m.
- The terrain, road and phantom city ride with the camera. The dune heights in geometry nodes are evaluated at
  world coordinates (local position + the object's own location), so the dunes stay fixed in the world. The far
  horizon dunes and the mirage corridor are camera-relative ("at infinity").
- The heat-shimmer post pass and the mirage ripple use whole cycles per loop. The grain seed is `(frame-1) % 300`.
- Loop check (640x360, frames 1 vs 300 on a runner): mean abs difference 1.3/255 at 1/4 scale. The residue is the
  one frame of motion still left before the wrap.

## Speed
- The road's look is baked into periodic textures. Most of the cost was its ~30 procedural noise/voronoi nodes.
- Light paths: max 2 bounces, 0 diffuse bounces (the sky still lights directly, which keeps the shadows violet),
  1 glossy bounce (the mirage needs it). Sand has no specular lobe. Light tree off (one sun plus the sky).
- The terrain uses transform motion blur only: deformation blur would re-evaluate the dune geometry nodes at every
  motion step.
- Cirrus lives in the world shader (projected onto a plane 2.6 km up), so it costs no extra ray hits.
- Clouds are evaluated only for camera and glossy rays (a Light Path split in the world), so world light samples
  skip the cloud noise. This cut sampling time by about 25%.
- Final measurements on the GitHub runner, 16 spp with OIDN (ACCURATE prefilter): 1440p 90-91 s per frame
  (about 66 s sampling, about 16 s denoise), 1080p 59-61 s. Runner hardware varies: on runners where OIDN is slow
  (about 33 s), 1440p comes to about 105 s.
- Self-review fixes in the last round: cirrus had become evenly spaced horizontal streaks (they read as glitches);
  dunes were smooth and plastic (now sharper crests plus megaripples and wind-streak albedo); square repair
  patches read as soft boxes and were removed; glossy tar glinted like white scribbles; mirage specks appeared on
  flat dune tops.

## What I would still improve
- Dunes: still smoother and more uniform than real sand seas. Real ones have knife-edge crests with a sharp
  lit/shadow break, avalanche slip faces, ripple fields with visible anisotropy at mid distance, and darker
  interdune flats. A proper approach would be eroded heightfields (numpy, baked) instead of shaped noise.
- Road near the lens: motion blur plus 2 cm texels make it a dark, fairly featureless smear. A higher-resolution
  near tile (or a detail normal map) would add aggregate sparkle, and a backlit sheen gradient would help.
- Phantom city: reads as a dark band of blocks in the water, not an unmistakable skyline. It could be pushed with
  a slight vertical stretch in the reflection (looming), more spires, and a faint cyan/amber glint from glass.
- The heat shimmer above the horizon is a 2D post warp; real shimmer also blurs and smears contrast. A
  per-frame-varying vertical blur in the band would sell it more.
- No traffic, no tyre debris, no power line or distant structure on the horizon. One vehicle shimmering far ahead
  would give scale (needs a periodic placement).
