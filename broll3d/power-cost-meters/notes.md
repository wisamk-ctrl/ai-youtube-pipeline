# power-cost-meters: notes

## What it is
Close-up, 40 mm f/2.8, along a lineup of ten light-grey switchgear cubicles in the switch room that feeds an AI cluster.
The hero is an electromechanical energy meter: its aluminium rotor disc spins (6 turns per loop) and its counter
drums turn (2 turns per loop). The drums carry blank block marks, not digits. Next to it is a 2x2 block of analog
panel meters whose needles drift gently, with amber pilot lamps below. The middle hero lamp is gold #D9B13B. Lower
down, open busbar chambers show laminated copper busbars with bolted splice joints, droppers, tinned lugs and brass
cable glands, lit by warm compartment lights. At the end of the room a glass door to the server hall spills cyan
light along the floor. A violet/indigo cove light keeps the shadows in the brand.
The camera rides a slider through one sine cycle per loop. Every animated value is periodic in 300 frames, so
frame 301 equals frame 1.

## Loop and speed (all on the GitHub runner)
- Loop check at 640x360, frames 1 and 300: mean abs difference 2.7/255. That is one frame of slider motion plus grain.
- Final 1080p stills at 16 spp: 65-67 s per frame (run 49026322865).
- Final 1440p at 16 spp: 109 s (run 49026029969). That is OVER the 90 s budget. Opening the busbar chambers made
  the copper readable but let fewer pixels stop early under adaptive sampling. A sharp compartment light gave
  229 s. Softer lights and rougher copper brought it back to 109 s.
  Probes at 720p showed that no single cost dominates. Motion blur, DOF, glass, the point lights and the bounce
  count each saved only 0-10%, and a flat override material saved about 17%. The per-sample cost of an indoor
  scene with many practicals is what remains. Volumetric haze (`--haze`) is off by default for the budget.

## What I would still improve
1. The server hall through the door reads as a dark teal void. The racks and LEDs are too small and too far away
   to register through the bokeh. It needs larger, brighter rack-front features or a visible bright cold aisle.
2. The paint is too clean and uniform. It needs scuffs round the handles and locks, dust on the top ledges and
   slight colour variation per door.
3. No real atmospheric depth, because the volumes were dropped for speed. A depth/mist pass in post would bring
   back the haze cheaply.
4. Dial faces and the meter face plate are clean vector prints. Real ones have a slight sheen, parallax under the
   glass and dust on the glass.
5. The counter drums are small in frame. A tighter variant framed on the register would sell "counter turning" better.
