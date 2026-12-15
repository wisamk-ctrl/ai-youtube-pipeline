# voice-ai-core: notes

## What it is
A dark acoustic studio with a slatted oiled-oak wall on black felt, two freestanding wedge-foam gobos (out of focus at
the frame edges), a concrete floor and a low-pile charcoal rug. In the centre stands a turned aluminium plinth: a dark
anodised column with lathe grooves, a bright machined collar, and a turned top face with concentric tool marks. A thin
azure LED groove runs round the rim, and a low cup holds the crystal.

On the plinth sits a faceted crown-glass core: an 80-facet jittered polyhedron with bevelled edges and slight
polishing imperfections. A small gold heart glows inside, with a soft gold glow shell around it.

Five luminous ring-shaped voice waveforms circle the core in its horizontal plane:
- The waveform is a syllable envelope times mixed carriers, and the louder parts are brighter.
- Each ring is born invisible at r = 0.50 m. It shifts from azure to cyan, flattens out and speeds up as it is drawn
  in, warms to gold, and is absorbed at the crystal's surface.
- The heart, glow shell and inner point light pulse gently (about +-30 %) once a second, as each ring arrives.

Camera: 50 mm at f/2.4, about 1.7 m away and 15 degrees above the ring plane. It makes a slow periodic arc of +-5
degrees with a small push-in, and the crystal sways +-14 degrees. No text, logos, faces or microphone.

## Loop
- t = (frame-1)/300. Ring k has life phase p_k = frac(2t + k/5). Radius, flattening, rotation, colour and brightness
  are functions of p only, so every ring is an identical instance, and at t=1 every ring is exactly where it was at
  t=0.
- Rings have zero emission for p < 0.02 and p > 0.975, and they are additive-transparent, so a ring at zero strength
  is invisible rather than a dark tube. The radius jump at the wrap (and its motion-blur smear) is never visible.
- The pulse is a sum of periodic bumps over the p_k. The camera and crystal sway use sin/cos of 2*pi*t. Everything is
  keyed per frame from -2 to 303 with linear interpolation.
- Check: frames 298, 299, 300, 1 and 2 were rendered at 960x540 on the runner, and zoomed crops (core, left and right
  ring flanks) were compared by eye. They progress smoothly across 300 -> 1 with no pop. The mean abs diff between
  neighbours is 4.71-4.79/255 on every step, including the seam (4.76).

## How the rings are built
Each ring is a 900 x 6 tube mesh with two shape keys: "shrink" moves the centre line to r = 0.112 and "flat" sets the
waveform height to 0. The tube cross-section offsets are kept in every key, so the tube stays 1.3 mm thick while it
shrinks. Shape-key values and z rotation are keyed per frame, which gives correct deformation motion blur. The
loudness along the ring is a point attribute ("env") that drives the emission.

## Speed (GitHub runner, 16 spp, OIDN accurate with albedo+normal, motion blur 0.5, DOF)
- 1080p: 59-61 s per frame (final stills run, Xeon 8573C).
- 1440p: 96 s per frame (timing run, same CPU). This is over the 60 s brief and just over the 90 s floor budget.

Profiled locally at 720p (tiny checks under the lock): the time is almost all per-sample path cost.
- Bounces (5 -> 3), diffuse GI off, motion blur off, DOF off, adaptive off and hiding the rings each changed the time
  by 0-10 %.
- Stripping every procedural texture saved about 20 %, and fully plain diffuse materials about 30 %.
- I already removed what was invisible: the bump on the out-of-focus slats, felt, foam and floor, and the foam sheen.
- An emission volume inside the crystal cost +30 %, so I replaced it with a cheap transparent glow shell.
- Rings and heart are not sampled as lights (an azure fill light stands in), and the light tree is off.
- A further 6 % is available with zero visible change: max bounces 4, diffuse 0, transmission 3, transparent 4. I did
  not apply it, so the stills match the final scene; apply it if the queue needs it.

## Self-review fixes (look-dev)
1. The rings were thick, blown-out white neon tubes. They are now thinner, at a third of the strength, coloured azure
   to cyan to gold by life phase, and their brightness follows the waveform's loudness.
2. The crystal showed a large clipped white "donut". This was the inner point light's sphere seen through the glass.
   The light is now invisible to camera and transmission rays, and the heart reads as a warm gold glow refracted
   through the facets.

Also: pushed the foam gobos back and opened the lens to f/2.4 (they were sharp and busy), darkened the room and the
turned top plate (it was glaring), and made the cradle dark anodised.

## What I would still improve (biggest CG giveaways now)
- The rings are still perfectly clean, even-thickness light tubes. Real light has no such tubes, and in motion they
  will read as stylised graphics more than as a filmed thing. Ideas: subtle thickness and brightness flicker along the
  length, a faint trailing afterglow, and a little defocused dust catching their light in the air.
- The plinth and crystal are spotless: no fingerprints, edge wear or dust on the top face. The floor and rug are
  dark and nearly featureless in the lower corners. A few real studio props would help: an out-of-focus cable run, a
  rug edge, stands in the background.
- Speed: 96 s at 1440p (see above).
