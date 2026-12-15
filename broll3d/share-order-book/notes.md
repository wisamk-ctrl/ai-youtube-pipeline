# share-order-book: notes

**What is in the shot.** An empty allocation hall at night, seen in three-quarter view from the front-left corner on a 40 mm lens at f/2.0. The camera makes a slow closed dolly: a 0.55 m sideways drift and a 0.3 m push, while the aim counter-drifts. The result is parallax between the desks, the glass and the bars.
- **The order wall:** 16 x 4.8 m.
  - An LED surface sits 0.30 m behind four 4 m panes of structural glass. Deep bevelled black-steel mullions with pressure caps sit in the gaps between the books, and a deep frame turns the wall into a real niche.
  - Each pane has a slim silicone joint down its middle. The glass carries faint reflections of the desks and the downlights.
  - The LED surface shows four abstract order books with five bold rows each. In each row, an azure demand bar slides in, then a gold allocation bar grows into it with a soft glowing head and settles with a gentle swell. The row holds, then fades to black before its next cycle.
  - Every bar has a soft emissive edge and a faint halo. The LED cabinets (0.5 m) differ by a few % in brightness and show hairline seams.
  - There are no digits, text, axes, dots or lanes.
- **The room:**
  - polished black granite floor with mica flecks, slab joints, dull patches and wipe marks; the gold and azure bars reflect in it in the open floor in front of the wall
  - dark stone surround with warm wall-washer scallops
  - walnut baffle ceiling that leads to the wall
  - right: tall glazing onto an indigo city glow, and two stone columns
  - two rows of trading desks to the right: oak tops, dark monitors on arms, dealer phones, keyboards, PC towers with tiny cyan/amber status LEDs, and mesh chairs at uneven angles
  - a near desk row as a dark, out-of-focus foreground at the bottom right
- **Haze:** an indigo veil from the mist pass, with no volumes.

**Loop:** everything is a function of ph = (f-1)/300.
- The camera uses sin/cos(2*pi*ph).
- Each wall row runs n = 1 or 2 whole cycles per loop: c = fract(ph*n + offset). Its sizes are re-drawn per cycle from hash(row, floor(ph*n + offset) mod n), and they change only while the row is fully dark.
- Zero-length bars are gated off, so no sliver pops in at the start of a cycle.

**Speed (GitHub runner, 16 spp, adaptive 0.06, OIDN albedo+normal ACCURATE, light tree off):** 73 s per frame at 2560x1440 for the final build; 1080p stills took 86-93 s on a slower runner. The runner class varies by about 1.5x. Two changes cut the time by about 40% in local A/B tests with no visible change: turning off the light tree, and simplifying the far walnut, stone and granite shaders (no wave or voronoi, low noise detail, no bump where it cannot be seen).

## Fixed during look-dev / self-review
1. **The wall read as a flat spreadsheet seen straight on (coordinator review).**
   - The camera now looks in three-quarter view, so the wall recedes and the floor reflects it.
   - The glass panes, mullions and recess give the wall depth.
   - The rows are fewer and bolder (5 per book instead of 14), with soft falloff and a halo. The investor dots, lane backgrounds and cell segmentation are gone.
2. **The gold went cream/white under AgX.** It now uses a deeper, more saturated emission at lower strength, so it stays gold.
3. **The desks hid the floor.** The left bank keeps only its near row, so the floor between the camera and the wall stays open for the reflections, and the desks sit to the right.
4. **Row -1 showed as a sliver along the bottom of each book.** The row mask is now strict.
5. **The left columns were a black slab in the foreground.** They are removed.

## What still gives it away / what I would improve
- **The left fifth of the frame is dark stone with washer scallops.** It is calm, but it carries little information; a glass balustrade or a second, smaller display edge-on would add depth there.
- **The wall graphics are still clean vector bars.** A real LED wall at this distance would show slight moire, a faint pixel grid near the camera side, and tiny colour shifts across the viewing angle.
- **The desks are tidy and generic.** They have no cables, papers or cups, and the monitors are simple boxes.
- **Speed:** on the slow runner class the 1440p frame can exceed 90 s. If it is needed, the next cut would be the window glazing (about 3%).
