# release-hold-gate v3: notes

## What is in the shot
A dark, clean industrial release bay. Twin steel rails (clips, embedded edge angles, trench cover plates) run across
sealed power-trowelled concrete (saw-cut joints, fine aggregate, scuffs) to a monumental gate in a board-formed
concrete wall (form panels, tie holes, streaking). The gate has two machined gunmetal leaves (8 panel courses,
stiffener ribs, bolt rows, big hinge knuckles, a steel portal liner and a sill) and stays shut. A heavy lock hub sits
across the seam with four locking dogs in keeper blocks, a meeting-stile cover strip, and an amber seal ring that
breathes slowly. Three identical capsules wait on rail carriers (sled, padded saddles, flanged wheels, buffers).
Each is an octagonal faceted crystal with truncated points, in a machined steel cage with end collars and a waist
band, and glows cyan from a layered core. The lead capsule is held under a C-frame inspection gantry. A scan
collar slides along it once per loop and lights it gold, and its own core glows gold. Floor uplights wash the
concrete wall violet-azure. The camera (38 mm, f/2.8, focus on the held capsule) drifts slowly on a cosine.

## Loop
Every value is a function of u = 2*pi*(f-1)/300. The capsules never move. The collar does one cosine stroke
(0.56 m), the seal ring and its light breathe two full cycles, and the camera does one cosine cycle. Frame 301 ==
frame 1. Checked on frames 298, 299, 300, 1 and 2 at 960x540, with per-region diffs and zoomed crops. The 300->1 step
matches its neighbouring steps. The held capsule has the gold core but never moves, so no instance swaps colour.

## Tricks worth knowing
- Capsule core without transmission (speed): the crystal shader continues the view ray into the capsule and
  takes its closest approach to the axis in object space. That gives a filament and halo that sit inside the
  body and shift with parallax. A cosine of the axial position adds faint stacked layers. The surface stays a
  dark glossy dielectric, so the facet reflections are real.
- Speed: the light tree is OFF. That alone took the render down by about 1.75x, with emission sampling NONE on all
  small emitters. Bump runs only where it reads, and the floor aggregate is snapped white noise, not Voronoi.
  Max bounces 3 (diffuse 1, glossy 1), clamp indirect 3, no volumes (mist-pass indigo haze), adaptive threshold
  0.1, OIDN ACCURATE.

## Self-review fixes made
1. Capsules read as flat, uniformly lit cyan plastic lanterns, and an early voronoi version showed honeycomb cells.
   I replaced this with the ray-to-axis core, cut the facet in-scatter to a trace, and toned the layer bands down
   from a "waveform" look to a subtle structure.
2. The amber seal read as a pale peach disc. The ring had a bright diffuse base that the cool graze light washed
   out, and too much emission for AgX. I made the base dark and the emission lower and slightly yellow-shifted, so
   it now reads clearly amber. I also removed thin blue vertical streaks on the portal jambs (azure uplights too
   close to the portal) and grey "camouflage" blotches on the gate (too much roughness contrast).
Also: I reframed several times so the held capsule sits at the centre with the queue receding to the left. I
redesigned the hub (the first version had a long horizontal bar that read as a key). I changed the gantry to a
C-frame so no column blocks the held capsule.

## Speed
On the GitHub runner at 16 spp: 2560x1440 took **81 s** (an earlier run of the same scene took 103 s), and
1920x1080 took 42-92 s across runs (65 s on the final-stills run). Runner speed varies up to about 2x.

## What I would still improve (biggest remaining weaknesses)
- The capsules still look more like a designed prop than a manufactured object. The glass has no thickness,
  refraction or edge chipping. The core is a procedural fake that does not refract at the facets. The cage
  edges are uniform wireframe tubes with no welds, fasteners or wear.
- The inspection gantry and the carriers are plain bevelled boxes in flat enamel and graphite: no cable carriers
  with real links, no sensor heads, labels-free plates or fastener detail. The scan collar is a simple octagonal
  ring, so it reads as a light frame rather than a scanner.
- Also: the gate leaves are a little too clean and regular (identical courses, no weld seams or streaking from the
  hinges). The upper third of the frame is gate only, and the ceiling is never seen. The floor reflections are
  soft and do not pick up much of the amber or gold. The motion is very subtle (by design), so on a phone the clip
  may read as a still except for the gold collar.
