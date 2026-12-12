# automated-port: notes

High drone shot of an automated container terminal on the Gulf coast at dusk (sun just below the sea horizon).
Nine ship-to-shore cranes along a 2.4 km quay: six work a 365 m container ship (trolleys drift, spreaders hoist,
some carry boxes) and three are parked with their booms raised. Behind them is a straddle-carrier stacking yard:
11 blocks of rows with 1-3 high stacks built in runs, about 100 driverless straddle carriers (three closed lane
loops, shuttles on the side roads, carriers working inside the rows, carriers waiting under the cranes),
floodlight masts with warm and neutral-white pools, and cyan/amber status LEDs on the machines. In the far haze:
a second terminal across the bay and a breakwater. Slow drone orbit (closed ellipse, 10 s).

Loop: every motion is a function of (frame-1)/300 with whole cycles. Loop carriers move exactly two spacings per
10 s, so carrier k lands where carrier k+2 started (same mesh, same box colour per loop). Frames 1 and 300
checked on the runner at 640x360: they match apart from grain and one frame of motion.

Colour as light only: cyan status strips on carriers and the crane cab, amber obstruction lights and beacons,
warm-white and neutral-white floods. Gold #D9B13B is a narrow lamp on the hero crane's trolley (x = 14 m) lighting
the box it is lifting. Violet/indigo comes from the dusk haze and sky, plus a small indigo toe in the grade.
There is no text, no logos, no flags and no people.

## Speed work (runner, 2560x1440)
- The scene-wide volume haze was replaced by a shader-level aerial perspective (each material blends toward an
  analytic dusk-haze colour by camera distance; the world uses the same colour at the horizon).
- Light paths: max 1 bounce (no indirect diffuse; glossy 1 for the water reflections), clamp indirect 3.
- No per-carrier spot lights (emissive lamp heads only); 53 lights total, light tree, light threshold 0.05.
- Fewer noise octaves; no bump on the ground; no bevel modifiers on the carriers (the cranes keep 5 cm bevels).
- Post (vignette, 0.06 % lateral CA, grain, indigo toe) now uses PIL resampling and takes under 1 s.

## Still to improve
1. Containers are plain boxes with edge-rail shading only: no corrugation, door ends, lock rods or castings. In
   the near rows they read as toy blocks. Next step: a normal-mapped corrugation texture (generated with numpy)
   and modelled door-end frames on the nearest blocks.
2. The far terminal is a flat pale slab with crane silhouettes. It reads a little like a floating pier. It needs
   a low revetment edge, some stacked boxes on it and a few more lights.
3. The ship's deckhouse is still a simple stack of boxes (no bridge-wing detail, lifeboats or railings), and the
   hull has no flare at the bow visible from this angle.
4. The cranes are clean and identical apart from grime variation. Add handrails, stair towers, festoon cable
   trolleys and a second colour scheme on the older cranes.
5. The yard lacks small-scale clutter (reefer racks, lashing cages, painted bay numbers would be text, so no),
   and there are no tyre marks or oil stains in the lanes.
6. 1440p cost at 16 spp is 96-105 s on a typical runner (184 s on one slow runner), just over the 90 s budget. Further cuts would
   be merging container geometry into instances and dropping motion blur on the static yard.
