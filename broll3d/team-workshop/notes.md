# team-workshop: notes

**Shot:** a modern Gulf meeting room at dusk, seen from the near end of a long walnut table.
- **Camera:** 40 mm at f/1.4, focused on the 2x2 video wall at about 7.4 m. Over the loop it makes one slow lateral truck (±0.34 m) with a small crane, always aimed down the table at the screen. The move is different from office-ai-work's elliptical dolly past a desk.
- **Team:** six people sit along both sides with laptops, chairs turned toward the screen, all seen from behind: a man in a blazer, a woman in an abaya and shayla, a man in a kandura and ghutra, and three in shirts or knits.
  - Poses vary: one leans in with a hand on the laptop, one leans back on the armrest, one has hands in the lap.
  - Light linking stops the warm room fixtures (pendants, sun) from lighting the people. They read as dark back views, rim-lit by the wall screen, the window sky and the warm lattice wall.
  - The near figures sit well outside the depth of field.
- **Wall screen:** an abstract layered node graph with two cluster boxes, a mini-map and header chips. There is no text and there are no numbers.
  - Packets travel along about 70% of the edges, each with a whole number of trips per loop.
  - A node glows softly when a packet arrives. A gold output node breathes once per loop, and a gold tick circles it once per loop.
  - The thin video-wall seams are drawn in.
- **Regional cues:**
  - a backlit timber lattice (an 8-point star pattern generated in numpy) on the left wall
  - a brass dallah with finjan cups on a tray on the table
  - fluted stone on the far wall
  - towers seen through the corner glazing against a violet-to-rose dusk sky
  - No flags, no text and no single real building.
- **Palette as light:** cyan and azure from the screen spill and the credenza wash, magenta and amber in the graph, gold for the output node, warm pendants at 2900 K, a 2300 K lattice glow, and an indigo sky.

**Loop:** the camera, the people's lean and sway, the screen UI and the grain are exact functions of (frame-1) mod 300.
- `wall_ui(301) == wall_ui(1)` gives a max difference of 0.0.
- Around the wrap, consecutive frame-to-frame UI differences are 0.22-0.26/255, the same as mid-loop, so there is no pop.
- `cam_state(301) == cam_state(1)`.
- Moving packets are drawn per edge in that edge's colour and model, so no instance changes look across the wrap.

**Speed:** 16 spp, adaptive sampling 0.05 with a minimum of 6, OIDN with albedo and normal and the ACCURATE prefilter, 3/1/1 bounces, fast GI, noise detail capped at 2, and no object motion blur on the people (the camera blur stays). The timing depends heavily on the runner class; see meta.json.

## What I would still improve
1. **People:** they are still sculpted voxel forms. They hold up only as dark silhouettes with shallow depth of field. Real cloth simulation, hair cards and hands with fingers would let a figure come into focus. A standing presenter was tried and dropped, because in focus it read as a mannequin.
2. **Speed:** at 16 spp the render cost is spread over shading and sampling, with no single hotspot. A 1440p frame takes 88 s on an AMD EPYC 9V45 x4 runner (81 s of that is rendering) and about 134 s on an EPYC 9V74 x4. The next steps:
   - bake the city and the lattice into emissive cards
   - replace the fluted-wall and floor procedurals with small generated textures
   - drop the glazing glossy layer in favour of a reflection card
3. **Wall surfaces:** the fluted stone reads warm brown under the 2900 K pendants. A cooler stone, or a little cool wall-washing from the screen, would separate it from the walnut.
4. **Life outside:** the towers are static boxes with lit windows. Crown lighting, slow road traffic far below, and a little atmospheric haze between tower layers would add depth.
5. **Table detail:** there are no cables between the laptops and the grommets, no papers, and no fingerprints or smudges on the glossy walnut.
