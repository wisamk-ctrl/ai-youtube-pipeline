# agent-training-room: notes

**What is in the shot:** a modern training room in the evening, seen from the back of the room with a 50 mm lens at f/1.6. Focus is on the hologram. The camera makes a slow elliptical drift that completes one cycle per loop.

- **Trainees:** 16 people at four rows of oak training tables, seen only from behind. They include a man in kandura and ghutra, women in abaya and in hijab, and men and women in shirts and knits. Each leans a little toward a laptop. Laptop screens show abstract agent tools: a node editor, a graph view, a dashboard, a task board and a course stepper. There is no text and no code.
- **Hologram:** above the desks floats an agent node graph. It has a gold core node with rings, three cyan hubs with halos, azure leaf nodes and one magenta node per branch, plus amber satellites and thin light paths. A static ring base with tick marks sits under it, and a ceiling projector sits above it.
  - White light pulses travel leaf to hub, then hub to core.
  - The core brightens each time the pulses arrive.
  - The graph turns 120 degrees per loop and bobs 1 cm.
  - Cyan and gold point lights on its axis spill onto heads and desks.
- **Front:** an instructor display on a charcoal feature wall, lit by warm wall washers. It shows an abstract diagram (inputs, then a gold agent core, then tools) and a course progress stepper. Glazing on both sides shows a dusk city.
- **Room:** carpet tiles, an acoustic tile ceiling with slot diffusers, speakers and sprinklers, oak slats on the right wall, felt panels on the left, and recessed 3100 K downlights.

**Loop:** everything is a function of (frame-1)/300. The graph has exact 3-fold symmetry: the node layout, edges, hub halos, pulse phases and colours are identical per branch. Pulses are one mesh and one colour. Lights sit on the graph axis. Pulses fade to zero scale before they wrap, so motion blur never smears across the wrap.

The check: frame 301 rendered against frame 1 differs by sampling noise only, with a mean of 0.81/255. Crops of 299/300/1/2/301 show no pop.

**Speed:** 16 spp, adaptive 0.05 / min 8, OIDN albedo+normal ACCURATE, motion blur on, light tree off.
- **Measured:** 1080p 80 s and 1440p 130 s, both on an Intel Xeon 8370C x4 runner. An earlier, heavier version took 182 s at 1440p on an EPYC 7763.
- **This is over the 90 s budget.** Local profiling at 720p (separate processes) found no single dominant cost:
  - turning the light tree off saved about 15% (now applied)
  - hologram transparency about 9%
  - people about 7%
  - glossy bounces 0 about 7%
  - motion blur, denoise, DOF and adaptive threshold each about 0
  - the cheapest possible light paths together about 15%
  - It is mostly primary shading of a dark interior with many small emitters.

## What I would still improve
1. **People.** They read as smooth sculpted mannequins whenever a head or shoulder catches light (the near-left figure, the bun and short-hair heads). They work as silhouettes, but real hair strands, collars, seams and sculpted cloth folds would sell them. Making more of them very soft foreground shapes, or darker against the front light, would also help.
2. **Speed.** To reach 90 s, the next cuts would be:
   - glossy bounces 0 (loses the screen reflections in the glass)
   - lower remesh resolution on the back rows
   - bake the city and windows into one emissive card
   - fewer hologram glow shells
3. **The hologram base ring** is seen almost edge-on, so its ticks alias into a stepped line. A slightly higher camera, or a softer base, would read cleaner.
4. **Tables and floor** are clean. They need cable clutter, chargers, a few bags under chairs and the odd jacket on a chair back.
5. **Laptop and display screens** lack a pixel grid and the faint anti-glare texture of real screens up close.
