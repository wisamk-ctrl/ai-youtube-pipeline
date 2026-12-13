# model-sizes-bench: notes

## What it is
A dark lab with a painted block wall, a steel shelf and a server rack (its status LEDs blur into soft bokeh) in the
background. Three compute units of graded size stand on a worn grey-blue ESD mat on a workbench. Left to right:
- a palm-sized fanless edge box (130 x 110 x 36 mm, bead-blasted anodised aluminium, 17 machined fins, two RJ45,
  two USB-A, a power button, status LEDs and a light-pipe strip)
- a 2U rack server (440 mm wide). It has sixteen 2.5" drive trays with zinc-plated hex perforation, and each
  tray has a latch, a light pipe and an LED. The trays are seated slightly unevenly. It also has rack-ear
  handles and a lid seam with screws.
- a 6U multi-GPU chassis. Five 80 mm fans spin behind a see-through perforated grille. It has eight GPU sleds
  with pull bars, light pipes and LEDs, eight NVMe bays, perforated side intakes, a blank asset sticker and
  big rack handles.
Light-blue patch cables link the three units across the mat, and black power leads trail off the back.

Story: every status light idles in dim cyan. The edge box warms to gold first (about 0.3 s in), then the server,
then the big chassis brings its sleds up in a cascade. Each unit throws a gold spill onto the mat, and its
size sets the spill: small, medium, large. The units then cool down in reverse, so the loop is seamless.
Camera: 38 mm, f/1.8, about 1.8 m away, 3 degrees above the bench. It slides 16 cm laterally on a cosine with
a 300-frame period, and the rack focus follows whichever unit is waking (small, then mid, then large, and back).

## Light
A warm overhead soft spot makes a pool on the bench that falls off into darkness. A cyan rim from behind-left and
an azure kicker from behind-right graze the lids. An indigo wash lights the wall, and the world ambient is
indigo. The compositor adds indigo mist from the mist pass (no volumes), plus a little lens dispersion and a
numpy vignette.
Render: 16 spp, adaptive threshold 0.05, OIDN with albedo and normal passes (ACCURATE), 4 bounces (diffuse 1,
glossy 2), indirect clamped at 3, auto-tile off, light tree on. The LED materials are not sampled as lights.

## Self-review (fixed during look-dev)
1. The first pass was a wide, high shot that showed the whole bench edge. It read as an architectural
   miniature, with the spill lights pointing into the units and washing the faceplates white. The camera now
   sits closer and lower at f/1.8, the bench runs out of frame, and the spill lights face outward and down
   onto the mat.
2. At the low camera angle the mat reflected the cyan rim and became a pale, foggy sheet with blotchy wipe
   marks. The mat now has low specular, is rougher and darker, and has faint scuffs and dust.
3. The LEDs blew out to white through AgX. Their emission is lower and more saturated now, and light pipes were
   added so that gold reads at 1080p.

## What I would still improve
- The big chassis's left flank is lit evenly by the cyan rim and reads as a flat teal panel. It needs a second
  sheet-metal seam, rivets and an uneven reflection (for example a slightly dented panel).
- All units are too clean for a working lab: no dust on the fins, no fingerprints on the handles, no cable
  ties or labels on the cables. The patch cables are perfect tubes with no strain-relief bend.
- The block wall pattern is regular. Real blocks vary in size and paint, and there are conduits and outlets.
- The edge box is small in frame (about 90 px wide at 1080p), so its fins and ports barely resolve. A closer
  variant of this shot would help when the script focuses on small or on-device models.

## Speed and loop (GitHub runner)
- 16 spp: 67 to 69 s per frame at 1920x1080 (frames 1, 150, 290) and 79 s at 2560x1440 (frame 150). This is
  inside the 90 s budget.
- Loop check at 640x360: frames 1 and 300 differ by a mean of 0.09/255 per pixel, so they match.
