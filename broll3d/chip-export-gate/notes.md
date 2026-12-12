# chip-export-gate v3: notes

## What is in the shot
Night customs and logistics hall. Sealed dark-grey hard cases, each with a glass window over a black tray of
gold-contact (LGA) chip packages, come out of an X-ray tunnel (lead curtains, an azure scan sheet sweeping
inside) at the left edge. A shoe sorter sends them into lanes. The two far lanes are lit cyan/azure: barrier arms
are up, cyan signal lamps are on, and cases ride on through a dock door into a container. The near lane is held.
Its barrier arm is down across the conveyor (amber and charcoal paint with an amber LED strip), the beacon and
gantry signal show amber, there is a hatched amber zone on the floor, four cases wait nose to tail, and the
conveyor past the arm is empty up to a closed roller shutter. Magenta yard light shows through the dock opening
behind. The camera makes a slow sine slide of 0.45 m along the line, with no jerk at the loop seam.

## Loop
Everything is a function of u = (frame-1)/300. 18 cases sit on a 24.1 m path and move 4 spacings per loop
(0.54 m/s). Lane assignment is by parity, so a 4-spacing shift returns the same layout. Cases appear and
disappear only inside the tunnel or deep in the dark container (scale 0). The scan sheet does 5 sweeps per loop.
The camera does 1 sine cycle.

## Render settings
Cycles CPU, 16 spp (adaptive: threshold 0.06, min 10). OIDN with albedo and normal passes, prefilter ACCURATE.
Persistent data, motion blur with shutter 0.5, a 24 mm lens at f/2.0 with 7 blades. AgX Medium High Contrast.
Bounces: max 2, diffuse 1, glossy 1. Indirect clamp 3, caustics off. Depth haze comes from the mist pass,
screened in indigo in the compositor (a volume cost too much), plus a gentle colour balance and an analytic
vignette.

## What I would still improve
- Speed: the GitHub runner is the limit (see meta.json). The next cuts I would try are cheaper floor and steel
  shaders (fewer noise nodes, no bump on far surfaces) and turning motion blur off for the camera. The motion is
  so slow that the blur is under 1 px.
- The gold reads as muted brass at a distance. A small dedicated warm reflector card in the mirror direction of
  each lane, or slightly larger pads, would make the chips "glint" more.
- The closed-lane queue is static for the whole loop. One extra case arriving and settling would add life, but
  that needs a loop design where the queue length returns to its start (for example, the front case being lifted
  off by an inspector, seen from behind).
- Surfaces still too clean for a working dock: no tyre marks from pallet jacks near the shutter, no labels
  (these are not allowed anyway), and the side wall is plain. Cable drops from the ceiling trays to the barrier
  cabinets would help scale.
- The X-ray tunnel sits at the frame edge, so its scan glow is the only cue. A slightly wider framing would
  show more of it, at the cost of making the barrier smaller.
- Chromatic dispersion was removed from the compositor for speed. Doing it as a cheap per-channel scale would
  bring back the lens character.
