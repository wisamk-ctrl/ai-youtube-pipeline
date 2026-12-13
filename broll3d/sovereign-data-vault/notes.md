# sovereign-data-vault: notes

## What it is
A walk through an in-country data vault. A cage hall (server racks behind welded steel mesh, cyan-tinted luminaires,
cyan/azure server LEDs, one rack with gold LEDs) leads to a sliding blast door under amber bulkheads. The two steel
leaves part slowly; warm light spills out of the mantrap behind (blank card readers on a pedestal and on the walls,
CCTV dome, a second mesh gate) and the camera walks through into the next cage hall, where the next blast door waits
closed.

## Loop
The vault is a chain of identical 13 m modules (blast wall, mantrap, gate wall, cage hall). The camera walks exactly
one module in 300 frames. Every door's opening is a function of its distance to the camera only, so at frame 301 the
next door is where the previous one was at frame 1. Camera drift is periodic over 300 frames. Doors and camera are
keyed on every frame (0..302, linear), so motion blur matches across the loop point.

## Speed work (runner timings at 2560x1440, 16 spp)
- Cut-out (alpha) wire mesh -> real thin-box wire geometry: the cage view went from ~205 s to ~107 s.
- Wall concrete: a 2048 px float tile generated with numpy at build time (formwork panels, tie holes, rust bleed,
  streaks, bug holes, height, roughness) instead of a long procedural noise stack. Floor stays procedural.
- Full-detail shaders only for camera rays (Light Path mix); bounce rays see a plain BSDF.
- Volume haze replaced by a mist-pass violet veil in the compositor.
- Light tree off (measured slower here), emissive parts not sampled as lights, bounces 2 (diffuse 1, glossy 1),
  adaptive threshold 0.05 with min 8 samples, modules built only -1..1.

Budget: NOT met. At the 16 spp floor the runner measured 169 s/frame at 2560x1440 on the final run (104-107 s on a
less loaded runner earlier; 58-60 s at 1080p). Runner speed varied about 2x between runs for the same scene. The rest
of the cost is the cage view (racks behind dense wire) plus ACCURATE OIDN at 1440p. The remaining cuts would be to drop
motion blur or the ACCURATE denoise prefilter, and the contract requires both.

## Self-review fixes made (the two biggest giveaways found in the stills)
1. The mantrap ceiling light was one flat, blown-out panel. It is now two recessed louvred linear fittings.
2. The blast-door leaves were clean, uniform slabs. They now have kicked-up dirt on the lower third, run-down
   streaks and a worn band at hand height.
Also fixed during look-dev: the amber bulkheads were aimed into the wall and blocked by the track beam. They are now
spots on the beam that light the threshold. Rack fronts were unlit, so the cage luminaires were moved over the gap
between the mesh and the racks.

## Loop check
Frames 1 and 300 at 640x360 match: same camera and the same door states. Frame 300 is 1/300 of a module short of
frame 1, as expected. The mean pixel difference is 9/255, all of it in the high-frequency wire mesh.

## What I would still improve
- The door leaves still have no dents, and their edges have no paint chipping (it would need an AO or pointiness
  mask).
- The cages: the racks behind the mesh are dark and repetitive; cable dressing, blanking-panel variety and patch
  cables in the cage would sell scale.
- The mantrap walls show broad soft glossy smears near the camera. They read a little like wet plaster rather
  than sealed concrete.
- Real haze (light shafts at the threshold) was dropped for speed; a single local volume just at the door would be
  the next step if the budget allows.
- The denoiser at 16 spp softens the wire mesh slightly; higher samples would sharpen it.
