# saudi-desert-buildout: notes (v4, third pass)

## Why it was rebuilt
The reviewer held v3 because it read as an architectural miniature: a high, wide orbit over an even pink sand plain,
a layer-cake escarpment and a toy-like site, too close to gigawatt-campus (a finished campus seen from high up).
v4 is a new scene. The only things kept from v3 are the helpers, the truck and plume tricks and the post grade.

## What it shows now
A drone 38 m up with a 50 mm lens looks east along the work front of a 430 m data hall on a winter morning. The sun
is 15 degrees up in the east-south-east, so the light comes from the front right (3/4 backlight).
- Foreground, the unpoured bays: two layers of rebar mats on blinding, pile caps with starter bars, yellow edge
  formwork and a plywood stop end at the pour line. Rebar crews are crouched and bent over the mats, and a few
  people walk short beats with their legs swinging.
- Behind them, the poured slab with anchor bolts. An all-terrain mobile crane on outriggers is setting the next
  column, which hangs on slings with a tag line. The load sways slightly and the superstructure slews a little.
- Then the frame rises in stages: level-1 columns, full-height columns with beams, bracing and scissor or boom
  lifts with workers, roof trusses, purlins, mezzanine and roof deck, and cladding at the far end. Ironworkers
  stand on the beams.
- Tower crane A flies a 28 m roof truss and tower crane B works the far end. Both slew, and the hooks sway.
- On the right, a haul road with a convoy of tippers, each trailing dust that hangs where it was raised. The road
  has wheel ruts and dark damp patches from the water bowser, windrow berms and a line of orange and white water
  barriers. Beyond it is a laydown with steel stacks, rebar bundles and containers, light towers (two still on),
  generators, toilets, mixer trucks with turning drums, and pickups.
- The ground: a compacted grey-beige pad with grader lines and crossing tyre tracks, lumpy spoil heaps, and a
  trench with its spoil windrow. Outside the pad is a brown gravel plain with pebbles, wind streaks, orange sand
  drifts and shrubs.
- The horizon is a hazy Tuwaiq-style escarpment, about 230-270 m high and 4 km away, with a talus apron, gullies,
  re-entrant wadis and alluvial fans at their mouths. Its west face is in shadow, so mostly the outline reads.

How it differs from gigawatt-campus: that clip is a finished campus with pylons, a substation and solar, seen from
high and wide. This one is a low, long-lens shot of construction activity, with people, rebar, cranes and dust.

## Loop
Every motion is a periodic function of w = 2*pi*(f-1)/300:
- the camera's lateral ellipse, height breathing, counter-yaw and micro-jitter
- the crane slews
- the load sway (integer harmonics only)
- the mixer drums (one turn per loop)
- the walkers: their beats are multiples of 0.75 m, so the stride phase also closes

The tippers run a 4.2 km closed loop with 67 evenly spaced slots, and each tipper moves exactly one slot in 10 s.
The return leg is out of frame. Keyframes are baked only at f-1, f and f+1 of the frames being rendered. They come
from closed-form functions, so each frame is deterministic and the build stays at about 5 s.

Loop check on GitHub (run 49072837701, 640x360, frames 1 vs 300): mean absolute difference 4.2/255. The difference
image is thin edges only. That is the one-frame step from 300 to 301, plus grain and denoise noise. Nothing jumps.

## Timing (GitHub runners, 16 spp, adaptive 0.08, OIDN albedo+normal ACCURATE)
- 1920x1080, final stills: 104-108 s per frame on EPYC 9V74.
- 2560x1440: 254 s on EPYC 7763, which is the slowest class. A heavier earlier build took 145 s on Xeon 6975P.
  The estimate on EPYC 9V45 is about 130 s.
- This is over the 90 s target and the 120 s ceiling. All 16 samples run at a flat cost of about 8-15 s per sample
  at 1440p, so adaptive sampling is barely stopping early.
- Already done to cut time: diffuse bounces 0, 2D noise and voronoi in the ground shader, a lighter bump input,
  transparent bounces 8, no dust-bank shells, terrain build optimised (20 s down to 5 s).
- Remaining cuts, in the order I would try them:
  1. Merge the rebar mats (about 1,100 thin beams) into a textured plane with an alpha-free bump. This would cut
     BVH traversal in the lower left.
  2. Plume shells only on the trucks that can be on screen, with an end-on fade.
  3. Ground shader: drop the voronoi pebbles beyond about 300 m. Fold the 4 tyre-track noises into 2.
  4. Set the beacon and lamp emissive meshes to emission_sampling NONE, so they glow but stay out of the light tree.
  5. Adaptive threshold 0.1 if the denoiser stays stable in motion.

## Self-review against the bar
Now it reads as footage: low long-lens perspective, people for scale with long shadows, rebar mats, formwork, real
dust trails, a varied ground with ruts and damp patches, hard sun with long shadows, and haze with depth.

What still gives it away as CG:
1. The steel is too clean and uniform: identical sections, no connection plates, bolts or temporary bracing, and
   every member is on the grid.
2. Small plant is still box-like: generators, trailers, toilets and the mixer cab have little detail up close.
3. The roof deck and cladding at the far end read as flat bright planes.
4. The truss on tower crane A is hard to read at this angle.
5. The dust is shell-based. It reads well at this distance, but it does not billow and has no volumetric light.
6. The sky is a plain haze gradient with no high cloud.
7. The escarpment's shadowed face shows little relief.
