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

## Timing (GitHub runners, 16 spp, adaptive 0.05 / min 8, OIDN albedo+normal ACCURATE)
Speed pass (2026-12-13, as the coordinator asked):
1. Rebar mats as a shaded plane. I tried this and reverted it. At 1080p it read as a flat terracotta floor,
   compared side by side with the approved still in run 49073869786. The bars are back as geometry.
2. Dust plumes only on tippers that can be on screen: 18 of 67 per frame. The test is deterministic from the
   truck's position, and the region is wide enough that no trail pops at a frame edge.
3. Far ground: faces more than 470 m from the camera use a cheap ground shader with no voronoi, 2 track layers
   and no bump. The near shader fades its pebbles, extra tracks and bump to exactly that by 450 m, so there is no
   seam. I checked this at 1080p.
4. Beacon, lamp and screen emitters use emission sampling NONE. They still glow to the camera.
5. Render settings: light tree off, auto-tile off (it already was), adaptive threshold 0.05 with min 8 samples,
   max bounces 2 (diffuse 0, glossy 1, transmission 2), transparent bounces 8.
   The only big transparency stacks are the plumes seen end-on down the road, and those are now culled.

Measured:
- 1440p, frame 150: 226 s on AMD EPYC 7763 (run 49073234521). It was 254 s on the same CPU class before the cuts,
  so the cuts saved 11%. That run used the trial rebar plane.
  - Profile: about 11 s per sample for 16 samples, then about 40 s for the denoise with the ACCURATE prefilter.
  - Adaptive sampling does not stop early anywhere. The haze and grain keep every pixel above the threshold.
- 1080p, frame 150: 69 s on AMD EPYC 9V45 (run 49073646212) and 70 s on Intel Xeon 6975P-C (run 49073869786).
  - Scaled by the pixel count (x1.78), 1440p would be about 120-130 s on those faster classes.
- Verdict: not reliably under 120 s at 1440p. It is borderline on the fast runner classes and about 225 s on the
  slow EPYC 7763.
- The shipped code (rebar as geometry) was not timed as a whole. Its only change from the timed build is the rebar.

What would still get it under 120 s:
- About 20-25% of the time is the ACCURATE denoise at 1440p. That is fixed by the contract.
- The rest is primary path tracing over fog-mixed shaders on every surface.
- Next steps:
  - Bake the far ground, escarpment and sky into one emissive backdrop (it moves very little).
  - Make the hall steel and rebar instanced meshes (one per bay type) instead of one big unique mesh.
  - Merge the fog term into a single shared node group.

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

## v5 vehicles and site-plant pass (2026-12-14, founder feedback "the cars look like white blocks")
Everything else (camera, timing, loop, light, composition) is unchanged. Replaced the box vehicles and box props
with procedural models; each is one shared mesh (linked duplicates), and the livery comes from the object colour
through Object Info, so the colours vary without extra meshes:
- Tippers: cab-over cab with raked windscreen, side glass, mirrors, grille, bumper, lamps, steps and beacons; ladder
  frame, fuel tank, side guards, exhaust stack, rear under-run bar and mud flaps; ribbed body with headboard,
  tailgate and a heaped load. They have 10 tyres on 3 axle objects that roll with the distance driven. The angle
  is a function of the shared haul-loop parameter, so the loop stays seamless. 11 cab colours and 5 body colours.
- Mixers: the same cab and chassis, a water tank, a pedestal, a rear frame with rollers, a hopper, a chute and a
  ladder. The drum has two raised helical bands. It now spins about its own axis, with the opening raised at the
  rear (the old drum spun about the wrong axis and was tilted the wrong way).
- Pickups and SUVs: wheel arches, greenhouse and glass, lamps, mirrors, bed and rack, roof rails. White, silver,
  sand, dark grey, muted navy and muted maroon.
- Gensets, portable toilets, skips, light-tower trailers, portacabins (office row), ISO containers (frame, castings,
  door bars, corrugation), pallets (cement bags, blocks, wrapped loads), scissor and boom lifts with wheels and
  rails, and mobile-crane carrier wheels, deck and cab glass.
Still to improve: the mobile-crane boom and turret are still simple sections. The tyres have no tread. The
laydown steel stacks are unchanged.
