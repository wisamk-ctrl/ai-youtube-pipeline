# chip-production-line: notes (look test 2026-12-31)

`tex/` is written again on every run.

**Shot.** 90 mm, f/8, 560 mm away, 32 degrees off the track, 11.5 degrees above it. Sharp: the front edge of the chip under the head.
Behind: more carriers, a second head four places on, two machine modules with glazed covers and round work lamps, a cable chain.

**Built in geometry** (mm): 62 mm chip package with a stepped lid, 19 contact pads, capacitors; carriers on a 90 mm pitch with a milled pocket,
corner reliefs, guides, bushes and screws; guide rails; bellows cup, rod, spring, body, linear guide, hose; side camera; proximity sensor.
**Drawn:** laser strokes and wear on the lid.

**Motion** (`row(f)`, `head(f)`), three equal steps of 100 frames. Counted from the start of a step: 3-45 the carriers move on one pitch;
37-57 the head comes down, cup gives 0.7 mm, spring 0.9 mm; 58-75 it lifts the chip 18 mm in front of the side camera; 78-94 it sets it back in
the same pocket; 95-113 it rises, overlapping the next step. The second head is 7 frames later. The camera drifts slightly.
The carriers stand nose to tail and are pushed from outside the picture. `--loop-only` checks cup against lid, spring travel and order of events.

## Measured
- 174.6 s for the 1920x1080 frame at 64 samples, 4 threads. Noise textures cost a third of the time, so reflections and bounced light see even
  tones (`FAR_TONE`); against the full version the still differs by 0.42 of 255 on average.
- Frame 1 vs 301 (640x360, 24 samples, 0..255): mean 0.045, largest 13. 300 vs 301: 3.17; 299 vs 300: 2.70.
- Frame 301 alone vs reached from two frames earlier: difference 0.
- Largest step: row 4.01 mm a frame (4.5% of the pitch), head 2.23 mm. `--loop-only`: 0 faults.
- Frames 66-70, hero crop at 1080p and 64 samples (before `FAR_TONE`): resting rail and screws steady, there-and-back change 0.12 on average.
  Not measured on moving parts.

## Still weak
- It is a check by camera: no test socket is shown and nothing on screen says "test".
- The gold runs along every chip, so soft gold lines repeat down the row.
- The bright front edges of the third and fourth lids are soft pale strips; one dim pale strip lies in the machine behind.
- The machines behind read as machinery with lamps, not as a chip factory by themselves.
- The laser strokes are very faint at this low angle. The rubber cup looks a little like grey metal in the warm light.
- The capacitors on the lid's sides are 3 to 4 mm apart, about one step of the moving row: watch them in the motion test.
- `--loop-only` does not check the hose, the guides or the carriers for contact.

## Motion test (960x540, 16 samples, 300 frames)
- Change per frame: mean 3.74, largest 5.93 at 189, loop point 3.20. No lone jumps. Blown at most 0.01%, violet 0.
- There-and-back change 1.03 on average, worst tile 6.58. It is this high because the row and the head really move; it can't tell flicker
  from movement here. Looked at by eye instead: 52-57, 120-123, 168-173 and 186-191 run smoothly, and the capacitors move forward, not backward.
- 40 tile steps, worst 2.46 times its neighbours: the edge of the moving head crossing a tile in front of the dark machine.
