# uae-skyline-dusk: notes (pass 3, final)

Blue-hour drone shot of a Gulf corniche. The drone hovers about 44 m above the water, 230 m offshore, looking
33 degrees across the shoreline. The corniche (a paved promenade, palms, warm LED lamps, a dual carriageway
with traffic, a palm median) runs from the near left to the far right. Near left is a heritage quarter:
sand-plaster courtyard houses with wind towers (barjeel), crenellated parapets and arched lit windows,
floodlit from the ground, with a mosque behind. Behind the corniche stand 28 detailed mid-rises: shopfront
podiums with lit canopies, balcony slabs with rails and soffit downlights on every floor, aluminium fins on
the offices, mashrabiya-screen hotels, rooftop plant and pergola crowns. About 100 glass towers form the
cluster behind. There is a hero tower with a gold crown wash, a tower under construction with a bare concrete
frame and work lights, three tower cranes and orange-red aircraft-warning lights. Two skyline cards make a dark,
light-speckled far city in the haze. In the water: a marina pier with moored yachts, abras along the quay,
two boat lanes with wakes.

## What changed from pass 2 (reviewer: "low city blocky boxes with painted windows, reads CG, 176 s/frame")
- The box field, the ~1270 instanced villas and the background tower grid are gone. In their place: fewer,
  larger, modelled mid-rises in front (row 1 and row 2), 8 instanced variants of the same builder further away,
  and the far city as emissive skyline cards (no geometry detail).
- The window grids are gone. Lighting is now per apartment unit and per office zone: random unit widths and
  offsets on every floor, occupancy zones, curtains, lamp-pool variation, a vertical falloff within each
  floor, and dim corridor lighting on some unlit floors.
- Water is a real wave spectrum (directional, wind toward the shore). It is split into 5 frequency bands
  whose periods divide 10 s exactly, baked to 512x512 slope textures at scene build (numpy FFT, in memory,
  no files). Each band is cos/sin-weighted per frame, so the sea state loops exactly. This replaces nine 4D
  noise evaluations per bump. Wake slopes come from the same kind of texture.
- Tower glass is more reflective (metallic 0.75, near-mirror, per-panel tilt) so it picks up the sky and
  the lit neighbours. LED neon rings became soft crown washes. Aircraft lights sit on every tower over 120 m,
  every mid-rise over 75 m and every crane (a slow, soft swell, 3 cycles per clip, never a flash).
- Sky: blue hour (deep blue zenith, lavender low sky, a thin peach afterglow behind the city, a faint amber
  light dome over the city, sparse thin cloud). The haze is a shader-side mist (distance plus height
  falloff to a warm, city-lit colour). The post glow has a wide third scale for the humid air.
- Lower, closer drone. Water and the corniche fill the bottom 40% of the frame.
- Speed: 57 point lights (only within 430 m of the camera), with painted light pools beyond them. Noise
  octaves cut, and white noise replaces gradient noise in the facade shaders. Fewer cars, and the bright
  floodlights removed.

## Loop
- Camera: closed ellipse (20 m lateral, 7 m depth, 2 m height), one revolution per clip, keyed on every
  frame, linear. Target sways 9 m.
- Water bands at 4/6/9/13/19 cycles per clip. Traffic shifts by exactly one period per clip. Boats bob and
  crane 1 slews +/-3.5 degrees with integer cycles. A few office floors fade on/off with sin(2*pi*t).
- Loop check (640x360, frames 1 and 300, run 49072288833): mean difference 3.2/255 (pass 2: 2.9), i.e. one
  frame of camera motion plus per-frame grain and water phase; no jump.

## Timings (GitHub runner, 16 spp, adaptive 0.05, OIDN accurate with albedo+normal, motion blur 0.5)
- 2560x1440: 74 s total per frame (69.5 s render). The build before the last tweaks: 74 s on one runner,
  126 s on another.
- 1920x1080: 92 s on the final stills run. That runner was slow: the same build's 1440p frame took 74 s
  elsewhere. Runner speed varies about 1.5x, so expect 70-110 s at 1440p.

## What still gives it away as CG (honest)
- Lit windows are still crisp, evenly filled rectangles. Real interiors show furniture, ceiling grids, blinds
  and glare. At a glance the towers look like a dense patchwork, more uniform and brighter than real offices
  at blue hour.
- The heritage houses and the mosque are clean primitives with even floodlight. There is no weathering
  at the edges, no AC units, signs-free clutter, cars parked on the plots or street furniture.
- Yachts at the pier are simple lofted stacks. Palms are low-poly and identical in silhouette at a distance.
- The far left and right still show repeated instanced mid-rise variants if you look for them.
- The haze is not volumetric: lamps get a post glow but no beams, and the sky has no real cloud structure.
