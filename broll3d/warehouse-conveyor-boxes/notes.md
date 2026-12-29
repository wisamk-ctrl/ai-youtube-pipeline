# warehouse-conveyor-boxes: notes (look test 2026-12-29)

**Shot.** 76 mm, f/5.6, about 1.8 m from the hero, 345 mm above the rollers, looking along the line. Three kinds of carton in turn (about 430 x 330 x 250 mm):
A label and tape, B two straps with steel seals, C label on the side, one strap. A and C have a full-overlap lid, so the cut flute edge faces the lens. Galvanised
50 mm rollers every 75 mm, green-grey rails rubbed bare on top, a photo-eye on a slotted bracket. The only gold: the brass and amber lamp on the photo-eye.
Behind, soft: pallet racking with real pallets, posts, beams and loads; an open dock door at dusk.

**Motion.** 300 frames move the line exactly three pitches (3 x 733 mm), so each carton ends where the next of its own kind stood. 7.33 mm a frame
(220 mm a second) is a tenth of the roller spacing. No slip: that is 14 whole turns of a roller, 16.8 degrees a frame; smudges and a weld seam show the turning.
The lamp is bright while a carton breaks the beam (171 of 300 frames), 6-frame fades, never fully off. Cartons rock by hundredths of a degree. Small camera ellipse.
Cartons begin and end inside closed housings, unseen.

**Different from parcel-delivery-phone.** That is one parcel with a phone on a desk; this is a running line in a warehouse. Only the idea of the flute edge is shared.

## Measured
- 132.7 s for the 1920x1080 still at 64 samples, 4 threads (122 to 195 s for near-identical versions, depending on how busy the machine was).
- 480x270, 16 samples: frame 262 alone vs reached from 260: difference 0. Frame 301 (from 299) vs frame 1 alone: mean 0.017, at most 4 of 255, not 0.
  Positions agree; other copies of the same cartons fill the places. Most likely rounding, not proven.
- Frames 200 to 202 at 2560x1440, 64 samples, rollers and photo-eye: looked at side by side, no fizz seen. This was before the last small light changes.
- Shutter 0.25 (other clips 0.5), so labels stay sharp while moving.

## Fix after review (2026-12-29)
- Labels: the cloudy dirt, bumps and lifted corner are gone; one even matt grey with a few hairline scuffs and a slightly rubbed edge. Typically 115 to 121 of 255
  where the light is strongest (frames 201 and 251), 131 at the brightest.
- Tape: round blotches replaced by a few long narrow bubbles and creases along the tape; they are faint.
- Key light down from 11.5 to 7.4 W: the hero's lit side went from 180 to 158 of 255 (12 percent); the lamp's glass is about 202.
- Motion and camera untouched. The loop and single-frame checks above were made before this fix and not repeated.

## Still weak
- The label on A's front lies in shade near the lens (66 of 255 in frame 294); the tape on top reflects pale grey.
- For about a third of each pass the nearest carton is large, dark and out of focus on the left and covers part of the sharp one.
- The three kinds repeat every third carton. The dent and corner damage is mild.
- The drive is not visible (motor rollers); round belts were tried and looked like loose wires.
- The end housing at the far right is a plain dark block.

## Motion test (2026-12-29, 960x540, 16 samples, all 300 frames): passed
- Mean step 2.94 of 255, largest 3.45; seam 2.90, the same as any other step; no lone jumps, no violet.
- 15 tile jumps, 14 of them on the rollers behind the photo-eye: smudges and weld seams coming round as the rollers turn 16.8 degrees a frame. It reads as
  turning metal; average brightness there changes by under 1 of 255 from frame to frame.
