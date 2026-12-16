# share-order-book: notes (v2, refinement pass)

**What is in the shot.** An allocation hall at night, seen in three-quarter view from the front-left corner on a 40 mm lens at f/1.8. The camera makes a slow closed dolly: a 0.55 m sideways drift and a 0.3 m push, while the aim counter-drifts. The result is parallax between the pendants, the mezzanine, the desks, the glass and the bars.

- **The order wall:** 16 x 4.8 m.
  - An LED surface sits 0.30 m behind four 4 m panes of structural glass. Deep bevelled black-steel mullions with pressure caps, a deep frame, and a silicone joint in each pane give it real depth.
  - It shows four abstract order books with four bold rows each. In each row:
    1. An azure demand bar slides in.
    2. A gold stream of light enters at the book's left edge. Its dashes travel right, along the row's centre line, into the growing bar.
    3. The stream pools as a glow at the fill head, and the gold bar fills.
    4. The bar settles with a brief warm swell, holds, then fades before its next cycle.
  - It reads as a physical screen:
    - a 16 mm LED pixel grid, a faint moiré on camera
    - 0.5 m cabinets with a few % brightness mismatch and hairline seams
    - LEDs that turn slightly cooler and dimmer at grazing angles (Layer Weight facing), so the far books are a touch bluer than the near ones
  - There are no digits, text, axes or labels.
- **The room:**
  - fluted warm stone either side of the wall, with wall-washer scallops
  - a walnut baffle ceiling over a softly glowing warm soffit, so the slats read with depth
  - a left mezzanine:
    - stone slab with a bronze fascia, a frameless glass balustrade with joints, and a bronze handrail
    - bronze columns and puck downlights that pool on the granite
    - two warm floor-standing practicals behind the glass
  - two globe pendants on long drops close to the lens: soft out-of-focus warm light that fills the left fifth of the frame
  - polished black granite that reflects the bars
  - two rows of desks to the right:
    - dark monitors with 6 mm bezel lips
    - cables from the monitor poles, the keyboards and under the desk
    - closed laptops, glass tumblers, loose papers with no text, closed notebooks, dealer phones, and PC towers with tiny status LEDs
  - a loose chair close to the lens as a soft foreground
- **Haze and glow:** the indigo mist veil is stronger than in v1, and the post pass adds a faint wide scatter of the bright parts.

**Loop:** everything is a function of ph = (f-1)/300.
- The camera uses sin/cos(2*pi*ph).
- Each row runs n = 1 or 2 whole cycles per loop: c = fract(ph*n + offset). Its sizes are re-drawn per cycle only while the row is dark.
- The stream dashes move at exactly 36 wavelengths per loop (cos((x/0.42 - 36*ph)*2*pi)), so they are seamless too.
- Every row uses the same model and colours, so no instance changes look at the seam.

**Speed:** see meta.json (GitHub runner, 16 spp, adaptive 0.06, OIDN albedo+normal ACCURATE, light tree off, simplified far shaders).

## Changed in this pass (founder feedback via the coordinator)
1. **Too dim and sparse:**
   - added the lit soffit, the fluted stone with washers, the mezzanine with its glass balustrade, pucks and practicals, the pendants and more haze
   - exposure goes from 0.85 to 1.0, and the shadows stay indigo
   - the left fifth now carries the mezzanine, its columns and the pendants instead of dark stone
2. **Read as a bar chart:**
   - the gold energy stream with a pooled head and a settle glow
   - the pixel grid, moiré and off-axis colour shift
   - 4 rows per book instead of 5, and taller bars (0.40 m)
3. **Too clean:** the desk props, the monitor bezels, the cables, and the foreground chair.

## What still gives it away / what I would improve
- **The desk props read only partly.** The right bank is dark and far, so the papers, glasses and cables are mostly lost at 1080p; only the laptop and phones read clearly. One more warm pool directly on a near station would show them, at the cost of another light.
- **The stream dashes are evenly spaced.** They read a little like a dashed line. A real energy stream would vary its density and brightness along its length (noise-modulated dash spacing).
- **The near pendant globe is soft but large and simple.** A real one would show a visible glass wall, a filament or LED core, and a slightly brighter rim.
- **Moiré.** The 16 mm grid gives a faint moiré that may crawl a little with the dolly at 1440p. That is intended (it is how a filmed LED wall looks), but it is worth one look in the final clip.
