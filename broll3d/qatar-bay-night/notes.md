# qatar-bay-night: notes

**What it shows:** a crescent bay at night, seen from water level (camera 2.8 m up, 40 mm lens, f/2, focus 27.5 m).
- **Foreground:** three wooden sambuk-style dhows with oiled-teak planking, white chunam bottoms, tyre fenders, furled lateen sails, brass lanterns (gold glass on the hero boat) and festoon bulbs.
- **Mid-ground:** more festoon-lit dhows, some in mid-bay and some moored along the corniche.
- **Background:** the corniche sweeps round the bay with sea wall, paving, palms and paired lamps. Across the water, about 1.3-1.6 km away, a cluster of invented Gulf-style towers: a twisting tower, a rounded tower with a diagrid screen and spire, a tapering triangular blade, a tower with an amber lattice crown, twin chamfered towers, and supporting towers.

**Loop:** the camera glides about 4.6 m side to side along a closed path (one cycle per 10 s). The dhows heave, roll and pitch at whole-cycle rates (2, 3 and 5 cycles per loop). The water is a sum of 12 directional gravity waves; each wave's deep-water frequency is rounded to whole cycles per 10 s, and the capillary noise circles once per loop. Frame 301 equals frame 1, and the 1 vs 300 check matches.

## Review fixes made (wave 2 / overnight gate)
1. **Black silhouette hulls.** The near dhows were unlit shapes. Fixed with an off-screen warm corniche floodlight behind the camera (area light), stronger outboard lanterns, and stronger cool moonlight. The hulls now read as planked wood.
2. **Water read as straight parallel streaks**, a glitch look caused by long directional sine crests. Fixed with a low-frequency domain warp and a wider direction spread, so the crests break and curve.
3. **Smaller fixes:**
   - The white chunam band no longer cuts through the hull above the waterline; there is now a dark, wet, glossy band at the waterline plus grime.
   - Tower windows were dimmed and made less uniform, with a faint glow behind unlit glass.
   - The foreground was covered by the land plane, because the camera sits in the bay mouth. Land is now limited to the shore arc.

## Speed
- The 6 km haze volume was replaced by a per-shader aerial-perspective blend (camera View Distance, toward the horizon colour).
- Emission sampling is off on all materials, so the fog emission does not turn every triangle into a light.
- Other cuts:
  - The water normal is computed analytically, with no 3x Bump re-evaluation.
  - Bounces are 2 (diffuse 1, glossy 1).
  - The distant corniche lamps are emissive only.
  - Adaptive threshold is 0.05.
- **The decisive fix was `use_auto_tile = False`**: a 2560x1440 frame then renders as one tile. On the runner this took the 1440p frame from about 150 s to 75 s, and 1080p from 102 s to 41 s, at 16 spp with OIDN ACCURATE.
- Before that fix, runner timing for the same frame ranged 92-186 s, so expect some variance between machines.
- Final: 16 spp, adaptive 0.05, about 41 s/frame at 1080p and 75 s/frame at 1440p on the runner.

## What I would still improve
- **Tower windows** are still one random grid pattern per tower. Real towers show floor-wide lighting zones, blinds, ceiling grids and core walls. An interior-mapping shader or per-floor emission gradients would help.
- **Hulls** are still too clean and too even in curvature. They need rub marks behind the tyres, darker oil streaks under the scuppers, uneven plank fairing, and visible frames or knees inside the bulwark.
- **Festoon bulbs** are uniform beads. Real strings sag unevenly and have a few dead or dimmer bulbs.
- **No contact interaction at the waterline** (no ripple rings or wake against the hull), and the hull does not displace the water surface.
- **The far corniche** has no people or traffic. A few out-of-focus walking silhouettes and slow car lights would add life, but need careful loop design.
- **No glow or halo around bright lights.** The volume was dropped for speed, so lamps have no halation in the humid Gulf air. A gentle physically based glare in post could restore it.
