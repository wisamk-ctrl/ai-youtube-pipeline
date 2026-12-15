# agent-training-room: notes

**What is in the shot:** a modern training room in the evening, seen from the back of the room with a 50 mm lens at f/1.6. Focus is on the hologram. The camera makes a slow elliptical drift that completes one cycle per loop.

- **Trainees:** 16 people at four rows of oak training tables, seen only from behind. They include women in abaya and in hijab, and men and women in jackets and knits. The kandura and ghutra figures were dropped because they read as statues. Since review v2 the trainees are true silhouettes:
  - The room downlights and wall washers skip them through Cycles light linking.
  - Only the front display, the hologram, the windows and a cool rim light that reaches only them light them.
  - Clothing is dark, with sewn centre-back and yoke seams, collars, and folds displaced into the geometry.
  - Hair is a volume displaced into strand clumps, with a fuzzy semi-transparent edge.
  - Each trainee slouches forward, with the head ahead of the shoulders, toward the laptop.
  - The near-left trainee sits about 2 m from the lens at f/1.4 and is fully soft.
  - Laptop screens show abstract agent tools (node editor, graph view, dashboard, task board, stepper), with no text or code.
- **Hologram:** above the desks floats an agent node graph. It has a gold core node with rings, three cyan hubs with halos, azure leaf nodes and one magenta node per branch, plus amber satellites and thin light paths. A static ring base with tick marks sits under it, and a ceiling projector sits above it.
  - The halo rings and tick marks under it were removed in review v2: they crossed the display as a bright line.
  - White light pulses travel leaf to hub, then hub to core.
  - The core brightens each time the pulses arrive.
  - The graph turns 120 degrees per loop and bobs 1 cm.
  - Cyan and gold point lights on its axis spill onto heads and desks.
- **Front:** an instructor display on a charcoal feature wall, lit by warm wall washers. It shows an abstract diagram (inputs, then a gold agent core, then tools) and a course progress stepper. Glazing on both sides shows a dusk city. The city is one emissive card at the glazing, projected from the camera so it lines up like a city 75 m away, and pre-blurred to match the lens.
- **Room:** carpet tiles, an acoustic tile ceiling with slot diffusers, speakers and sprinklers, oak slats on the right wall, felt panels on the left, and recessed 3100 K downlights.

**Loop:** everything is a function of (frame-1)/300. The graph has exact 3-fold symmetry: the node layout, edges, hub halos, pulse phases and colours are identical per branch. Pulses are one mesh and one colour. Lights sit on the graph axis. Pulses fade to zero scale before they wrap, so motion blur never smears across the wrap.

The check: frame 301 rendered against frame 1 differs by sampling noise only, with a mean of 0.81/255. Crops of 299/300/1/2/301 show no pop.

**Speed (review v2):** 16 spp, adaptive 0.05 / min 8, OIDN albedo+normal ACCURATE, motion blur on, light tree off.
- **Measured at 1440p:** 139 s on an AMD EPYC 7763 x4 runner (182 s before this round), and 71 s on an AMD EPYC 9V45 x4 runner. The 1080p stills took 55-58 s on an Intel Xeon 8573C.
- **Cuts this round:**
  - remesh, displace and array modifiers are baked once at build, so motion-blur sub-frames no longer re-evaluate them (-3.4 s per 720p frame locally)
  - deformation motion blur is off, since all motion is at object level
  - room materials are cheaper (no bump on the ceiling, tables or walls; plain chair and blind fabric)
  - glass and the far city are replaced by one emissive card
  - only the core-to-hub paths keep a glow sleeve
  - back-row trainees use coarser meshes
- **Result:** -33% locally.
- **Not reached on the slow EPYC 7763 class.** What is left is path tracing itself. Motion blur costs ~10% but is required. Bounces, fast GI, adaptive threshold and light count each change it by under 5%.

## What I would still improve
1. **Trainees.** They hold up as silhouettes, but the heads are still sculpted volumes. Real hair curves, ears in rim light and hands on the keyboards would make the first two rows hold up in close-ups.
2. **Speed on the slow runner class.** 139 s on an EPYC 7763 against 71 s on a 9V45. Getting under 100 s everywhere needs motion blur restricted to the hologram only (if the contract allows it), or fewer, merged trainee meshes.
3. **City.** The emissive card is static; slow, looped traffic and a few aircraft lights would add life.
4. **Tables and floor** are clean. They need cables, chargers, bags under chairs and a jacket over a chair back.
5. **Screens** have no pixel grid or faint anti-glare texture up close.
