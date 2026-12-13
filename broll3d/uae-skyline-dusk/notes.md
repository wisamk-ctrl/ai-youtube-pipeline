# uae-skyline-dusk: notes

A Gulf waterfront skyline at blue hour from a drone over a calm creek. The main towers are reflective blue-violet
curtain-wall glass in varied forms: tapered, stepped setbacks, twisted up to 45 degrees, blade and sail plans,
diagrid and slender spires (no named building copied). Only some floors are lit, dimly, through the glass, and
about 3% of floors fade on/off over the loop. The tallest tower has the one gold LED crown. The low city is
sand/stone: podiums with warm shopfronts, 4-12 storey blocks with sparse warm windows, ~1250 instanced villas,
two generic dome-and-minaret silhouettes floodlit from ground fixtures, and uplit palms along a sodium-lit
corniche. Haze is a warm rose low over the city fading to violet higher up; a soft two-scale glare halo sits
around bright light sources (post, numpy only, no streaks or ghosts).

## How the loop works
- Camera: closed ellipse (34 m lateral, 10 m depth, 2.5 m height), one revolution per clip, keyed on every
  frame; it tracks a target that sways 14 m. Frame 301 == frame 1.
- Water: 4D noise; the 3rd/4th coordinates trace a circle once per clip (evolving ripples, exact loop).
- Boats and cars: spatially periodic traffic. Each lane shifts by exactly one period per clip. Instances use
  linear keys with linear extrapolation, so nothing ever jumps inside a shutter interval.
- About 6% of windows fade on/off with sin(2*pi*t) (0.8 s fades, never a flash); moored boats bob with integer
  cycles.

## Speed decisions
- Emissive surfaces (windows, LED crowns, lamp heads, haze, road glow) are never sampled as lights. About 130
  promenade sodium point lights plus the sky do all the lighting; road-side and city-grid lamps are fixtures
  only, and the roads carry a faint sodium glow instead.
- Water ripples use 4D noise with few octaves (the bump node evaluates it 3x per hit); cloud noise is 4 octaves.
- Bounces 1 / diffuse 0 / glossy 1 (night scene: GI adds little), clamp 6, adaptive 0.05, OIDN accurate with albedo+normal, 16 spp.
- GitHub runner timing (final build, 16 spp): 77 s/frame at 1920x1080, 176 s/frame at 2560x1440. Runner speed
  varies about 2x between runs (the previous build measured 94, 138 and 159 s at 1440p). This is above the 90 s
  target; the remaining levers would cost quality (motion blur off, adaptive threshold above 0.05, fewer villas
  and towers, simpler facade shaders).
- Loop check (640x360, frames 1 and 300): mean difference 2.9/255, i.e. one frame of motion plus grain.
- Post (numpy only): vignette, 0.045% lateral CA, half-res halation on practicals, per-frame seeded grain.

## What I would still improve
- Glass towers are still smooth, perfectly clean lofts: no mullion depth, no fins casting shadow, no
  rooftop plant, cranes or aircraft warning lights; reflections show sky and haze but few neighbouring towers
  (one glossy bounce).
- Boats are small and simple at this distance; their wakes read mainly as reflection breakup. A closer lane or
  a second, lower camera pass would show them better.
- Low city: stone blocks are plain extrusions with a painted window grid; no balconies, mashrabiya screens,
  shading or signage-free retail detail. The mosques are simple primitives.
- The haze is a distance/height mix, not real scattering, so lights get no glow in the haze and there are no
  light shafts.
- Traffic is periodic by design (one car pattern per 130-150 m); a sharp eye could spot the repeat on the road.
