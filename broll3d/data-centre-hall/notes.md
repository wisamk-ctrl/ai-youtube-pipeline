# data-centre-hall: notes

**What it is:** a slow dolly down a cold aisle between rows of server racks, built from nothing in Python and path-traced in Cycles. Some racks have perforated mesh doors; the others are open and show their faceplates, handles, patch cords and cable managers. The floor is raised tiles with gaps, with perforated tiles in front of the racks. Overhead there are linear light fixtures (area lights), cable trays with fibre and copper bundles, busways with tap-off boxes, and ladder trays. Depth haze comes from a mist pass mixed in the compositor.

**Loop:** the aisle repeats every 6 racks (3.6 m). The camera moves exactly 3.6 m from frame 1 to frame 301 with linear F-curves and linear extrapolation, so frame 301 equals frame 1, motion blur included.

## Fixes made after review
- **Long cyan/magenta/amber streaks across the rack walls.** These were mirror reflections of the LED strips in glossy, clear-coated doors, plus the gold bars on the busy racks. The doors are now matte powder coat with no clear coat, and the gold bars are gone (gold survives only as a few status LEDs).
- **Flat, grainy doors.** Only 2 of the 6 rack types have doors. Near the camera the door holes are see-through; beyond about 2.5 m they become opaque dark holes, which filter cleanly instead of turning into denoiser grain.
- **Grey, desaturated image.** Added a violet ambient fill from above and a violet-blue mist. Colour stays in light: cyan rack-top strips, magenta kick strips, cyan/blue status LEDs, and amber/gold only on the busy racks.
- **Empty ceiling.** Added busways with tap-offs and drop cables, ladder trays with cables, and the ceiling grid.
- **Hard violet rectangle at the end of the aisle.** More racks and a denser mist now hide it.
- **Bright, flat floor.** Darker floor laminate, with scuff and wipe-mark roughness.

## Speed (GitHub runner, 2560x1440)
- 145 s at 16 samples with the first version, which used a volume-free mist already.
- Cuts since then: tiny LEDs and diffusers are no longer sampled as lights (`material.cycles.emission_sampling = 'NONE'`); Bump nodes removed from the procedural hole patterns; hole grid done with fract/length math instead of Voronoi; fewer noise octaves; bounces reduced (max 4, diffuse 1, glossy 1, transparent 4) with Fast GI (AO) replacing deeper diffuse bounces.
- Final (runner, 16 samples): 58 s per frame at 1920x1080, 108 s at 2560x1440 (over the 90 s budget). About 40 s of that is a fixed per-frame cost I could not break down from the runner log. Next things to try: drop the near-camera see-through doors, merge the two violet strip lights into the world, and profile with --haze none.

## What I would still improve
- At 16 samples plus OIDN the faceplates are slightly painterly, and the nearest door's holes don't resolve. A real normal map for the mesh, or 24 to 32 samples, would sharpen it at about 1.5 to 2x the cost.
- Server LEDs never blink, because blinking would need a loop-safe pattern. Adding one (whole cycles in 300 frames, no strobing) would add life.
- The mist pass gives depth but no light shafts under the fixtures. A real volume looks better (`--haze volume`) at roughly 1.5x the cost.
- The racks still look too clean and uniform: no labels (by rule), no unevenly seated servers, no blanking-panel gaps.
- The scene uses Blender's bundled `interior.exr` studio light for reflections, found via `bpy.__file__` and skipped if missing. On GitHub a CC0 Poly Haven HDRI would give richer reflections.
