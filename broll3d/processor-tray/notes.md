# processor-tray: notes (2026-12-24; the founder approved the motion test)

`tex/` is written again on every run.

**Changed in v2.** The lids' marks were slanted invented characters and read as handwriting: they are now plain upright strokes of one
weight on straight baselines at one pitch, in groups, and the square code is a 7 x 7 field of separate dots with no frame. The lamp is
held back more over the nearest rows. A third soft wall between the other two is mirrored by the sharp lid while the lamp is away.

**Shot.** 80 mm, f/5, 0.345 m from the aim point, 24 degrees above it, looking 27 degrees across the tray. Sharp: the part in
the middle column, third row. A stack of four full-size matrix trays comes out of a smoke-grey anti-static bag that is pulled
back over its far half; more parts show through the film. A second, lower stack is soft at the upper left.

**Built in geometry:** trays 322.6 x 135.9 mm, 10.2 mm stacking pitch, 3 x 8 pockets with ledges, openings, ribs and corner
guides, ribbed outer walls, nesting feet; 35 x 35 mm parts with substrate, adhesive, stepped nickel lid and small capacitors, each
a little shifted, turned and tilted; one part face down with about 600 raised gold contacts at 1.27 mm (the only gold); the bag's
film from some 400 added straight creases. **Drawn:** laser marks (upright strokes and dots, four serials), hairlines, glove smears.

**Light.** The inspection lamp is a small soft area light, 150 x 34 mm, 115 mm over the bench. Its place is computed so that the
row it is over mirrors it into the lens; the brushed lids spread it over one to three rows. It goes away and back once a loop,
at rest at both ends, so there is no jump. It is held back over the nearest rows and over the film (a cheat). Plus a warm low key from
the left, a cool fill from the right, a cool rim, and three soft walls that the resting lids mirror.

**Camera.** Closed drift: 1.9 degrees each way, 14 mm push.

## Measured
- 1920x1080, 64 samples, 4 threads, frame 80: 170.8, 174.4 and 214.2 s in three renders (v1: 208.7 s). 960x540, 16 samples: 14 to 19 s.
- Frame 1 vs 301 (960x540, of 255): mean 0.033, max 29, 5 pixels over 8. Not bit-identical. 300 vs 1 = 0.74.
- Mean level of the sharp lid at frames 1, 51, 80, 101, 151, 201, 251: 96, 123, 184, 128, 101, 138, 124 (v1: 22, 161, 186, 85, 16, 97, 159).
- Brightest near lid (first two rows): 171 at frame 51 and 181 at 251 (v1: 225 and 224); 183 at frame 72 in a draft.
- Frames 76 to 86: there-and-back change (shimmer) mean 0.18; at most 0.99 in a tile over the gold contacts; no bands seen by eye.
- Motion test (all 300 frames, 960x540, 16 samples): steps mean 1.11 (0.72 to 2.09), seam 0.74, no lone jumps, no violet, nothing
  blown; there-and-back change 0.19 on average, 0.78 in the worst tile.

## Still weak
- The front half of the contact field blurs into plain gold.
- With the third wall the lids never go fully dark, so the light passing row by row is gentler than in v1.
- The upper lines of marks on the sharp lid are already a little soft.
- The lit film breaks into large soft patches; its creases are only crisp at the right.
- The room is only darkness: "cleanroom" is carried by the bag and the trays.
- The lids' near sides are almost black. The lower right corner is empty and dark.
- The gold is brightest near frame 80 and a darker bronze near frame 150: the first half is the stronger one.
