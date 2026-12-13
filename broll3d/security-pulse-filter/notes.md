# security-pulse-filter: notes

## What it is
A macro, 50 mm at f/3.2 and about 0.3 m from the subject, of the front of a rack seen through the welded mesh of a cage.
There are three 1U LC patch panels with duplex uniboot connectors and ribbed boots, dust caps on empty ports, finger
cable managers, and an SFP switch below with port LEDs. Dark patch cords loop into the managers. Four cords come in
from the lower left through a small machined inline filter module: a satin anodised body with a split lid, cap screws,
vent grooves and strain-relief boots on both faces. From there they go up into the panel.

Light pulses travel along the cords: cyan and azure trains on the four filter cords and on five other cords. Every
5 s (frames ~94 and ~244) an amber pulse runs in along the second filter cord. It stops dead at the tip of the input
boot, a small amber ring and point light glow there, and it fades out over ~1.4 s. Nothing comes out the far side of
that channel. Cyan pulses on the same cord and on the other three cords pass through the filter and on into the
panel.

Camera: focus starts on the panel ports. It racks to the filter as the first amber pulse arrives (t 0.10-0.27). The
camera pulls back about 7.5 cm to mid-loop, so the out-of-focus cage wires come further into the foreground, and then
eases back in. Focus racks back to the panel at t 0.66-0.86, while the second amber stop happens out of focus.
`stills/frame_0100_amber_stop.png` is the key beat, downscaled from the 1440p timing render. The three contract stills
(1, 150, 290) fall between the stops.

## Loop
Everything is a function of t = (frame-1)/300 with period 1:
- Pulse trains move an integer number of spacings per loop (shader clock = a keyframed Value node, linear-extrapolated).
- The amber cycle is frac(2t).
- Camera position, dolly, drift and focus distance are keyed on every frame 0..302 from periodic functions.
- The amber light and ring strength are keyed per frame in the same way.

Loop check at 640x360 on the runner: frames 1 and 300 differ by a mean of 1.8/255.

## Speed (GitHub runner, 16 spp, OIDN accurate with albedo+normal, motion blur 0.5, DOF)
- 1080p: 41-48 s per frame wall time on the final stills run.
- 1440p: 74-79 s per frame wall time on the final timing run, so within the 90 s budget.
- The runner speed varies: one 1440p run of the same settings took 146 s, and an earlier 1080p run took 79-88 s.

What keeps it cheap:
- Auto-tiling off and light tree off.
- Bounces 3 (diffuse 1, glossy 1, transmission 1) and indirect clamp 6.
- Adaptive threshold 0.08.
- Emissive cords and LEDs are not sampled as lights.
- Haze is a mist pass mixed in the compositor, with no volumes.

## Self-review fixes (two biggest giveaways found in the stills)
1. The cable-manager fingers were large, identical, clean flat slabs that dominated the right half. They are now
   tapered fingers with rounded tips and retaining hooks. Each has a slightly different depth, sag and position, and
   the plastic has a moulded stipple bump, dust and handling smudges.
2. The cords were perfectly uniform, clean tubes. They now have per-cord diameter variation, a fine jacket bump, dust
   and smudges.

Earlier look-dev fixes:
- Raised the "black" albedos to real-world values so the warm key actually reads.
- Changed the anodised filter from full metallic, which only mirrored the violet surroundings, to satin, so it reads
  as grey metal.
- Re-routed the hero cords to enter from the left, so the amber pulse has a visible run before it stops.
- Moved the stop point to the boot tip, so the stop is not hidden inside the boot.

## What I would still improve
- The pulse cords are a stylised "light inside a smoked jacket" look: real fibre jumpers do not glow along their length.
  The emission is centre-weighted with a fresnel term, and the hot cores still clip towards white in places.
- The filter module still looks clean and CG: no edge wear on the anodising, and the vent grooves are very regular.
- The cage mesh reveal is subtle: at macro distances the 4 mm wires defocus into faint soft bands. A heavier door frame
  or a padlock hasp in the out-of-focus foreground would sell "locked cage" more.
- The upper-left cords form similar repeated loops. More slack variation and a few cable ties would help.
- The pulses have no motion blur, because they are shader-driven. Stretched tails stand in for it.
