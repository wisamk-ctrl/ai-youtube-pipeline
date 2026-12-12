# agent-robot-cell: notes

## What it is
A fenced automation cell in a dark hall. Foreground line: parcels ride the infeed belt to an end stop. Arm R1 (white/graphite,
4-cup vacuum gripper) picks each one, turns it 90 degrees and sets it on an inspection plate between two cyan machine-vision
bars. Arm R2 picks it, turns it back and places it on the outfeed belt. Behind the wire-mesh fence (out of focus), a
graphite arm R3 transfers parcels belt to belt. One parcel every 5 s per line; the two parcel sizes alternate, so
everything repeats exactly every 10 s. The camera (42 mm, f/2.8) pushes in for about 6 s and eases back out over 4 s.

How it works: IK is solved analytically per frame (tool always vertical; FK check error 0.00000 m) and baked as linear
per-frame keys, so motion blur is correct. Parcels are pooled per line (8 and 10 objects) and parked under the floor
between uses. Dress-pack cables are NURBS curves hook-deformed by the links, so they flex over shoulder and elbow. The
belt texture is a tileable numpy image that slides exactly 5 periods per loop. Frame 301 equals frame 1 exactly (checked
with `--check`), and a 640x360 render of frames 1 and 300 matches apart from one frame of motion.

## Speed (GitHub runner, 16 spp, OIDN albedo+normal, ACCURATE prefilter)
- Final scene.py: 1920x1080 53-60 s/frame (3 stills); 2560x1440 131 s and 150 s on two runs (runners vary ±15-20 %).
- That is OVER the 90 s budget. Already cut: volume haze replaced by a compositor mist pass; 3 bounces max
  (diffuse 1, glossy 1); adaptive threshold 0.08, min 8; noise octaves cut; coat and bump removed from paint and
  metals; compositor blur replaced by a numpy vignette; emissive fixtures not sampled as lights; background lamps cut.
- Profiling on the runner (1440p): motion blur, fence transparency, the compositor, 12 lights and bevel modifiers each
  cost under 6 %. Denoising costs ~21 s by itself. The rest is plain path-tracing cost per pixel.
- What would still get it under 90 s: render at 16 spp with a 0.1 threshold and accept more denoiser smoothing; or
  replace the full-frame transparent fence with real wire geometry; or render the background line and hall as a
  separate looping plate.

## What still gives it away as CG (most important first)
1. The robots are clean primitive shapes: no visible fasteners, cast-housing draft, joint seals, warning decals' outlines
   or grease at the joints, and the dress-pack cables are thin and hard to see. Real cell robots are dirtier and busier.
2. The belts read like smooth grey sheet metal under the overhead fixtures, not matte rubber; there are no belt
   seams or splices, and the conveyor frames have no fasteners or cable trays.
3. The wire-mesh fence is perfectly regular and clean. It needs slight panel sag, a few dents and dust.
4. The floor is clean apart from tyre/polish variation: no oil spots, cable covers, anchor bolts or debris.
5. The inspection plate's legs and the vision posts sit in the centre foreground and read a bit like furniture.
6. The camera move is a pure cosine dolly; a little hand-held drift (looping noise) would sell it as filmed.
