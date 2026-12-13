# benchmark-gauge-lab: notes and what I would still improve

## What it is
Metrology lab, camera at part height (50 mm, f/2.5) sliding 13 cm along a row of nine identical machined aluminium
blocks on black-anodised fixtures on a granite surface plate (steel threaded inserts on a 100 mm grid, reference
sphere on its post behind). A CMM ram with articulating head, probe module, carbide stylus and ruby ball re-measures
the centre part: two touches on the top face, one on the front face, home. Passed parts: cool-white/cyan spot pools,
cool back light, cyan light-pipe lamps. Stopped part: amber spot, a low amber softbox (light-linked so only the
stopped station and the probe receive it) and an amber lamp. Camera slide is a cosine and the probe path returns to
home, so frame 301 == frame 1 (loop check 1 vs 300 at 640x360: mean abs diff 0.8/255).

## Self-review fixes made
1. The first runner frames showed the parts as tall cylinders floating above the fixtures: the EXACT boolean with an
   overlapping multi-piece cutter needs `use_self`. Fixed, and checked the baked part volume numerically.
2. Amber read was lost: the stopped part's metal top only showed reflections, and an amber softbox behind it lit
   the whole collinear row. Fixed with light linking (amber only on the stopped station + probe; the cool back light
   excludes the stopped station). Also removed a background rail that read as a stray horizontal streak, dimmed the
   monitor glow, and thickened/matted the stylus (OIDN turned a sub-pixel rim highlight into a wavy line).

## Speed (GitHub runner)
- 2560x1440 at 16 spp: 89 s (final scene). 1920x1080: 75-79 s on the final-stills run, 55 s on a faster runner.
  Runner speed varied by up to 2x between runs; earlier versions measured 95-193 s at 1440 on slow runners.
- Cuts made: max bounces 2 (diffuse 1, glossy 1, transmission 0), adaptive threshold 0.1, no volumes (mist pass
  haze), the granite's second Voronoi and dust Voronoi replaced by snapped white noise, shared baked meshes.

## Biggest remaining CG giveaways
- The parts are too clean and too uniform in brightness: no burrs, no coolant film, no fingerprints that read at
  this distance, and the side faces mirror the big fill light as an even flat silver. The out-of-focus foreground
  blocks are bright, blocky shapes.
- The granite reads a little too bright and milky at grazing angles (the sheen of the overhead and back lights),
  closer to polished slate than to a lapped black surface plate; and the probe head is a plain dark cylinder with no
  seams, screws or cable gland.
- Also: the bridge of the CMM never appears (only the ram), so a viewer who knows CMMs may miss the machine's scale;
  the stylus picks up a slight bend from motion blur at waypoints where the move changes direction.
