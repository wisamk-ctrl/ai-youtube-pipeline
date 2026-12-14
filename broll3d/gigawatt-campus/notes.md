# gigawatt-campus v3: notes

Aerial establishing shot, 28 mm drone lens at ~230 m altitude, ~700-1100 m from a desert AI campus at golden hour
(sun 4.2 deg above the WNW horizon, Nishita single-scattering sky). Eight 200 m x 40 m x 14 m data halls with
rooftop chillers, penthouses, intake louvres, generator yards and pipe racks; a 400 kV substation (lattice-like
gantries, four transformers with radiators/conservators/bushings, post insulators, busbars, breakers, fire walls);
two double-circuit lattice-pylon lines (44 m towers, insulator strings, catenary conductors) arriving from the
horizon; a single-axis tracker solar field (west-facing, backtracked 28 deg) with an H-frame collector line;
H-frame feeders tapping into each hall; ring roads, perimeter fence, security lights, admin building, car park,
desert scrub. Dunes are a numpy heightfield (megadunes + crescentic transverse dunes with slip faces + star
peaks), graded flat around the campus.

Light/colour: warm low sun on the sand, lavender/violet aerial haze (absorption+emission volume whose colour is
the sky's horizon colour in each ray's direction, tinted violet), cyan LED strips under the parapets, azure
entrance strips, amber pole lights, warm-white obstruction lights, gold energy pulses travelling along the HV
conductors and the feeders into the halls (speeds chosen so pulses complete whole cycles in 10 s).

Camera: a closed ellipse (55 m lateral, 30 m push, 6 m rise) and a small target ellipse, one cycle per 300
frames, driven by `frame` drivers: frame 301 == frame 1. Loop check (frames 1 vs 300, 640x360) matches.

Post: in-script numpy/PIL pass: gentle vignette, 0.06% lateral chromatic aberration, fine luminance grain
seeded by frame number (deterministic).

## Self-review (what still gives it away as CG), and what was fixed
Fixed in this pass (the two biggest):
1. Grey/olive image and a dark band at the horizon (sky through a scattering volume): replaced by a cheap
   emission/absorption haze coloured by the sky's horizon and pushed lavender, plus a magenta lift high in the
   sky. Distant dunes now melt into a violet-warm haze.
2. Toy-like, too-clean campus: removed the raised grey pad slab (the ground is now graded sand with compacted,
   patchy variation), less white, per-panel toned facades with streaks and sand at the base, intake louvres,
   doors, per-hall roof weathering, desert scrub for scale. Also removed a stray grid of "track" streaks I had
   added (it read as a glitch).

Still to improve:
- Solar field reads as a mostly uniform violet-blue slab at this distance; real footage shows row-by-row sheen
  and the sky's gradient. A per-row tilt jitter and a little stronger roughness variation would help.
- Halls are identical and still a bit clean; add roof walkways, cable trays, staining under the chillers,
  and a couple of halls under construction (cranes, bare steel) for a sense of a growing campus.
- Office glazing is a plain dark band; could use mullions and a few lit floors.
- Shrubs cast long triangular shadows in the foreground that are realistic for a 4 deg sun but read a bit
  graphic; a slightly irregular canopy mesh would soften them.
- The HV lines are thin at this distance (true to life); pulses are subtle by design.
- No rolling heat shimmer near the horizon (a tiny animated displacement in post would sell the heat).

## Checks (GitHub runner)
- Loop: frames 1 and 300 at 640x360 (run 49021527310) match apart from grain/noise (mean abs diff 3.5/255);
  camera and pulses are periodic in 300 frames.
- Speed: 2560x1440, 16 spp, adaptive 0.05, OIDN albedo+normal ACCURATE: 89 s/frame in timing.txt
  (run 49023403033; 83 s render only). 1920x1080: 54 s. Cuts made to get there: scattering haze replaced by an
  absorption+emission volume seen by camera rays only (step rate 200), fixtures excluded from light sampling,
  bounces max 3 / diffuse 1 / glossy 1, noise detail capped at 3, fine ripple bump removed. Runner speed varies
  (one runner took 177 s for the same frame); if the overnight budget is tight, the next cut would be the haze
  volume -> compositor mist (function `build_mist_comp` is in scene.py, unused).
- Look-dev used 4 local renders (3 at 960x540 before the 640x360 rule, 1 at 640x360); the rest on GitHub.
