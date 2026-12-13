# open-closed-vault: notes

What it shows: a sealed brushed-steel vault cabinet (spun-steel round door, hand wheel, hinge, keypad with
no glyphs) beside a glass-walled cabinet whose 11 server trays, cables and amber light are fully visible. The
middle tray (the "weights") sits under a gold strip and a gold light. Clean lab: polished concrete with saw cuts,
perforated acoustic wall panels with warm downlight scallops, a cyan floor cove, azure ceiling wash, violet fill.
The camera arcs +-17 degrees on a sine around a point between the two cabinets (one cycle per 300 frames).

Measured on the GitHub runner (AMD EPYC 7763, 4 threads), 16 spp, adaptive 0.1, OIDN accurate:
- 1920x1080: 92-93 s/frame. 2560x1440: 161 s (four runs of near-identical settings gave 127-168 s).
- That is OVER the 90 s budget. Path tracing takes about 150 s and denoising about 20 s. Cuts already made: no volume,
  bounces 4/1/1/3, light tree off, emitters not sampled as lights, glass panes as thin-wall quads, cheaper floor and
  steel shaders, clamp 4. None of these moved the time by more than the run-to-run noise.
- Loop check (640x360, frames 1 and 300): mean absolute difference 3/255, the size of one frame's camera step.

Self-review: two fixes made during look-dev
1. A milky slab across the top of the glass door: the soft panel behind the camera was mirrored in it. The panel was
   moved off to the left, so the internals read clearly.
2. The back wall was a flat, over-saturated indigo plane. It now has perforated acoustic panels, warm downlight
   scallops, and a weaker azure/violet wash.
Earlier fixes: the steel scratches were toned down from white scribbles, and green-reading aqua cables became grey/blue.

What I would still improve
- Render time: profile with a local tiny render once the lock is free, to find out what costs ~10 s per sample
  at 1440p (prime suspects: the glass + dense interior and the anisotropic steel). Then consider baking the wall/floor.
- Glass fingerprints near the handle read as bright speckles, a bit like floating dust. They should be softer and
  larger smears with lower contrast.
- The vault is very clean and CG-perfect in silhouette. It needs edge wear and darkening at the seams and around the
  wheel, and a slight warp in the big front-plate reflection.
- No atmospheric depth (the haze was cut for speed). A compositor mist pass with a violet tint would add it cheaply.
- The interior trays get soft and murky after the denoiser. More light on the boards, or a small rim light, would help.
