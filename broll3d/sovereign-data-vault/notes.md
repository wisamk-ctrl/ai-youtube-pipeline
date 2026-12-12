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

## What I would still improve
- The steel door leaves are clean painted slabs; they want edge wear, grime in the stiffener corners and a few
  dents, ideally from an AO/pointiness mask.
- The cages: the racks behind the mesh are dark and repetitive; cable dressing, blanking-panel variety and patch
  cables in the cage would sell scale.
- The mantrap ceiling luminaire is a flat bright panel; a louvred fixture with a visible frame and falloff would read
  more real.
- Real haze (light shafts at the threshold) was dropped for speed; a single local volume just at the door would be
  the next step if the budget allows.
- The denoiser at 16 spp softens the wire mesh slightly; higher samples would sharpen it.
