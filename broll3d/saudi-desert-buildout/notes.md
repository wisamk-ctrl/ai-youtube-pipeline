# saudi-desert-buildout: notes

## What it shows
An aerial view slowly orbiting a giant AI data-centre construction site in red Najdi desert on a winter morning
(sun 10 degrees up, from the east-south-east). It shows:
- the steel frame of a 320 m x 96 m two-storey data hall going up on its slab: the west third is clad, with
  pilasters, a louvre band, a parapet and rooftop fans; the middle has its frame, girts and roof trusses; the east
  end has bare columns and pile caps
- three tower cranes slewing back and forth, one swing per loop: one carries a chiller module, one a steel bundle
- stacked air-cooled chiller modules on timber dunnage, plus six already set on the plant pad
- containers, site offices, a batching plant, spoil heaps and parked tippers
- 28 dump trucks on a closed haul loop out into the dunes, each trailing dust
- a low earth-toned Najdi village with shurfat crenellations and mud watchtowers, and a palm farm
- a cliffed limestone escarpment on the horizon

## How the loop works
- Camera: a closed ellipse that completes in 300 frames, using drivers on the frame number.
- Cranes: slew = base + A*sin(2*pi*(f-1)/300 + phase).
- Trucks: keyframed along a 2.7 km closed loop at 28 evenly spaced slots. In 10 s each truck moves exactly one
  slot, so frame 301 matches frame 1. Traffic is made uneven by a monotonic warp of position along the loop
  (trucks bunch and slow in places). The warp depends only on loop position, so the loop stays exact.
- Dust: the plume shape moves with each truck, but its detail noise is anchored in world space, so the dust hangs
  where it was raised.
- Loop check on GitHub (640x360, frames 1 and 300, final code): mean absolute difference 3.07/255, which is
  grain and denoise noise only. The camera, cranes and trucks match.

## Speed decisions (budget: 90 s per frame at 2560x1440, 16 spp)
- Volumetrics were too slow. Each truck's dust volume spent about 4.5 s building its density octree, about 127 s
  per frame in total. The plumes are now soft translucent shells whose opacity comes from the facing ratio, which
  costs almost nothing.
- There is no haze volume. Aerial perspective is a camera-ray-only blend inside every surface shader: warm toward
  the sun, violet-indigo away from it. The materials that carry it have emission sampling off, so they stay out of
  the light tree.
- Bounces are capped at diffuse 0, glossy 1 and transmission 2. Sky and sun still arrive as direct light through
  NEE; the warm bounce from the sand into the shadows is lost.
- Adaptive threshold is 0.06, with OIDN (albedo + normal, ACCURATE prefilter).

## Measured timing (GitHub runner, 16 spp, final code)
- 2560x1440: 98 s per frame on AMD EPYC 9V45 (4 vCPU). That is 8 s over the 90 s budget. Earlier runs of the
  same scene on slower runner classes: EPYC 9V74 at about 178 s, EPYC 7763 at about 108 s for 1080p.
- 1920x1080: 57-60 s per frame on EPYC 9V45.
- An A/B test on one runner at 720p showed:
  - motion blur, terrain bump, and the 1000 palms together with the plumes are each under 3% of the cost
  - diffuse bounces made no difference
  - OIDN with the ACCURATE prefilter is about 25%; the rest is primary path tracing
  Getting to 90 s would mean going below 16 spp or dropping the denoise prefilter, both of which the contract
  forbids.

## Self-review fixes made in the final round
1. Glitch: dark wedges behind bunched trucks. Overlapping dust shells ran out of transparent bounces and went
   black. Transparent bounces went from 4 to 12, and the fog emission was removed from the shells (it made the
   whole transparent shell visible as a crescent).
2. Fake-looking items:
   - the spoil heaps were perfect pyramids and are now lumpy tipped heaps
   - the escarpment was an evenly striped layer cake and now has gullies, varying tier heights, an intermittent
     upper tier and varnish streaks
   - the convoy was evenly spaced and now runs as uneven traffic

## What I would still improve
1. The escarpment is still a little "layer cake": two continuous cliff tiers with very even tops. Real Tuwaiq
   cliffs have deeper re-entrant wadis, rock-fall fans and darker varnish streaks. This needs a real erosion pass
   on the heightfield and a higher-resolution band of the grid.
2. The site pad is too clean and uniform for a project this size. It needs graded terraces, rutted haul tracks
   as real geometry, puddled curing water, rebar mats on the unbuilt slab, and people-scale clutter such as
   barriers, light towers and generators.
3. The cranes are pure geometry with no rope sag. The hook loads hang perfectly still, while real loads sway
   slightly and rotate on the slings.
4. The dust shells read well from this distance but would look like shells close up. Nearer shots would need a
   proper (baked) volume.
5. With diffuse bounce 0 there is no red-sand bounce light in the shadows. A cheap fix would be a large warm
   area light below the horizon, or an AO-style fill in the materials.
6. The village is generic boxes with crenellations. It needs courtyards, wind towers and tonal variation per
   building, and the palm farm would look better with irrigation rows and gaps.
