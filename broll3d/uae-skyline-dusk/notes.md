# uae-skyline-dusk: notes

A Gulf waterfront skyline at blue hour from a drone over a calm creek. About 800 procedural towers sit on a
city-block grid. The tallest tower has the one gold LED crown; a few others have cyan, azure, white and one
magenta crown. Sodium-lit streets and promenades with palms, two speedboat lanes with Kelvin wakes, moored yachts
and abras bobbing, cars on the waterfront roads. The sky is a violet/indigo gradient with a peach afterglow low in
the west and thin lit cloud streaks. Haze is a per-material aerial-perspective mix (no volumes).

## How the loop works
- Camera: closed ellipse (34 m lateral, 10 m depth, 2.5 m height), one revolution per clip, keyed on every
  frame; it tracks a target that sways 14 m. Frame 301 == frame 1.
- Water: 4D noise; the 3rd/4th coordinates trace a circle once per clip (evolving ripples, exact loop).
- Boats and cars: spatially periodic traffic. Each lane shifts by exactly one period per clip. Instances use
  linear keys with linear extrapolation, so nothing ever jumps inside a shutter interval.
- About 6% of windows fade on/off with sin(2*pi*t) (0.8 s fades, never a flash); moored boats bob with integer
  cycles.

## Speed decisions
- Emissive surfaces (windows, LED crowns, lamp heads, haze, road glow) are never sampled as lights. The ~220
  waterfront sodium point lights plus the sky do all the lighting; city-grid lamps are fixtures only, and the
  roads carry a faint sodium glow instead.
- Bounces 3 / diffuse 1 / glossy 2, clamp 6, adaptive 0.05, OIDN accurate with albedo+normal, 16 spp.
- Post (numpy only): vignette, 0.045% lateral CA, half-res halation on practicals, per-frame seeded grain.

## What I would still improve
- Windows: lit cells are still crisp rectangles with no interior depth (no ceilings, furniture or blinds
  parallax). An interior-mapping shader would sell the towers far better from up close.
- Boats are small and simple at this distance; their wakes read mainly as reflection breakup. A closer lane or
  a second, lower camera pass would show them better.
- Towers share one curtain-wall language (mullion and spandrel grid). Real Gulf skylines mix in stone-clad,
  mashrabiya-screen and diagrid facades, and have rooftop plant, cranes and aircraft warning lights.
- The haze is a distance/height mix, not real scattering, so lights get no glow in the haze and there are no
  light shafts.
- Traffic is periodic by design (one car pattern per 130-150 m); a sharp eye could spot the repeat on the road.
