# graphics-card-board: notes (2026-12-24; the founder approved the motion test)

`tex/` is written again on every run.

**v2 changes.** Copper darker, browner and rougher: the brightest 1% of the lowest pipe fell from 216 to 136 of 255, the
contacts stayed at 215. The warm key is unchanged: the material alone does this. Background: two cable looms, a case panel and its folded edge, a charcoal wall,
with their own small lamp facing away from the board; median 59 to 39, now near neutral (37, 40, 42). The two cool fills are
20 to 28% weaker. Camera, fan, card, slot and board shapes are unchanged.

**Shot.** 80 mm, f/5.6, 246 mm from the aim point, 41 degrees off the card, 11.5 degrees above the board. Sharp: the latch end
of the slot and the first contacts. Above: fan, fin stack, three copper heat pipe bends, the card's sawn edge and small parts.
Around: chokes, capacitors, chips and chip parts with solder fillets, traces under dark green solder mask.

**Built in geometry** (millimetres): 1 mm contact pitch, 89 mm socket with a folded steel shield and solder feet, lever latch
holding the card's hook, 1.57 mm card, 76 fins at 1.75 mm, 6 mm pipes, 11-blade fan. **Drawn:** copper, pads and outlines of
both boards (`tex/`). Component marks are broken bars, never letters.

**Light.** Small warm key, low from the right, under the cooler; a long low warm card that the contacts pick up; cool fill from
behind; a small lamp behind the board for the case interior.

**Motion.** Camera: closed ellipse, 2 degrees each way, 11 mm push. Fan: one whole turn a loop, 1.2 degrees a frame against a
blade pitch of 32.7, so it cannot appear to stand still or run backwards. Its dust and sheen turn with it.

## Measured
- 157.8 s for the 1920x1080 frame at 64 samples, 4 threads (179 to 192 s for near-identical versions). 12 to 13 s a 960x540 preview at 16 samples.
- Frame 301 vs 1 (960x540, 0..255): mean 0.082, largest 19, 0.005% of pixels over 8. Not bit-identical, though camera and fan
  values are. Cause not traced.
- Frame 300 vs 1 = 2.78; steps over frames 298 to 303: 2.75 to 2.86.
- Shimmer (there-and-back change), measured on v1 over frames 298 to 307, mean per 60 px tile: contacts, slot and exposed fins at most 1.2; board parts
  at most 1.5; the fan at most 3.7, where bright blade edges pass. With two turns a loop the fan reached 8.0, so it was slowed.
- Motion test (all 300 frames, 960x540, 16 samples): steps mean 2.65 (2.34 to 2.93), seam 2.78, no lone jumps, at most 0.07% of a
  frame blown, no violet; there-and-back change 0.52 on average, 2.4 in the worst tile (the fan).

## Still weak
- A cheat: 3.8 mm of the contacts show. On a real, fully seated card they are almost hidden.
- The contacts merge into a plain gold band further
  down the slot, and at 640 px wide they nearly merge everywhere.
- The copper pipes are still the largest warm shape, though now well below the gold in brightness.
- The fan is cut by the frame's corner and its blade edges are the brightest moving thing.
- The end of the fin stack and the pipes are in front of the sharp zone, so the fins read as fins mainly low down and behind the fan.
- The slot's steel side is a large plain band; the latch is simple in shape.
- The cable looms and case panel are very soft: they read as depth, not as named objects. The board beyond the card still has a
  teal cast.
