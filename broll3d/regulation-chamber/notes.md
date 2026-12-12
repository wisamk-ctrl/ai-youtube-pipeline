# regulation-chamber: notes and what I would still improve

## Self-review fixes made (the two biggest giveaways found in look-dev)
1. The sun came through the screens with no pattern on the floor. The strapwork was 2 cm thick, so the sun's
   penumbra at 10 m blurred it into an even wash. I rebuilt the mashrabiya at an 0.8 m repeat with ~6 cm members
   (54% solid) and set the sun disc to 0.35 deg. It now throws crisp star-and-octagon light across the floor, the
   dais and the stone wall.
2. A black square glitch sat high in the north-west corner. Two wall boxes overlapped on the same plane and
   z-fought. I trimmed the piers so the boxes no longer overlap. I also broke up the big flat display surround
   with bronze reveals, a stepped inner reveal, a top reveal and a stone sill, and softened the boxy chairs with
   a 26 mm bevel.

## Speed (GitHub runner, 2560x1440, 16 spp, OIDN ACCURATE with albedo and normal passes)
- Measured 121 s/frame on the runner (render 118 s). That is over the 90 s budget. In the runner tests, OIDN
  ACCURATE alone took about 36 s at 1440p. With every material replaced by a flat default material the frame
  still took 126 s (with denoise). The scene has only 174k triangles. The cost is the runner's raw path
  throughput, not the scene content.
- Already cut: volumetric haze (removed), max bounces 2 (diffuse 1, glossy 1), transparent 4, no caustics,
  adaptive threshold 0.08 with min 6 samples, no light sampling on the display, LEDs and downlights (the room is
  lit by a matching area light instead), cheaper noise detail, true instancing, 2 fewer area lights.
- Further options if the time must come down: drop the bevel on the large walls, use 'FAST' prefilter (not allowed
  by the contract), or render 2 interleaved half-frame passes.

## What still gives it away / what I would improve
- There is no atmosphere. Volumetric haze, which would give soft sun shafts through the screens, was cut for
  speed. A depth (mist) pass, or a few thin volume slabs only along the beams, would add the depth real footage has.
- The room is too clean. The desks share one walnut shader with no veneer seams or edge wear, there are no
  fingerprints or dust on the black glass tablets, and the chairs are only slightly turned.
- The display wall shows a generic soft idle glow. A real LED wall shows faint module-to-module colour variation.
- The mashrabiya is a single alpha-mapped sheet with no member depth, so there is no parallax up close.
- The ceiling and the south wall are barely seen. They are simple slats with downlights, and plaster.
