# bank-branch-after-hours: notes

**What is in the shot.** A modern Gulf banking hall at night. The camera makes a slow, breathing push-in on a 32 mm lens at f/2.4, focused on the one self-service terminal that is still awake.
- **The terminal:** brushed steel with a granite ledge, a keypad, a card reader with a cyan LED, vent slots and panel seams. Its portrait screen shows abstract shapes only: an azure orb, a breathing gold ring, four blank tiles and no text. A cyan ripple leaves the orb three times per loop.
- **The pulses:** each ripple matches a pulse that leaves the terminal. The pulse runs along a recessed, steel-trimmed floor channel to the glazed back office, and a small cyan point light rides with it, so the pulse throws a pool on the marble.
- **The back office:** behind bronze-framed glass with a frosted privacy band. One rack's status LEDs breathe there, at whole-number rates per loop, and swell slightly as each pulse arrives.
- **The hall:**
  - polished marble floor with worn walkways and scuffs
  - four stone-clad columns
  - warm downlight pools, and scalloped wall-washers on the travertine back wall
  - a coffered ceiling
  - a dark teller counter with glass screens and stanchions on the left
  - tan leather lounge benches by tall finned windows on the right, with indigo city glow outside
- **Haze:** an indigo veil from the mist pass in the compositor, with no volumes.

**Loop:** all motion is a function of (f-1)/300 with whole-number rates. At 640x360, frames 1 and 300 differ by a mean of 2.9/255.

**Speed (GitHub runner, 16 spp):** 87 s per frame at 2560x1440. 1080p took 75-105 s, depending on the runner class.

## Fixed during self-review
1. The floor channel read as a bright continuous blue line, a glitch streak. The base glow is now almost off, so the pulses carry it, and the trims are dark steel.
2. The upper half of the frame was a flat, dark, empty wall. Warm wall-washers now throw scallops on the travertine and are reflected in the marble. Their power and aim vary slightly.
3. The lit downlights were placed off the coffer grid. Spots and cans now sit at the coffer centres.
4. The terminal was a wide plain box with a big flat black front. It is now slimmer, with a bevelled shell, a door seam, vents, a receipt window and side seams. The gold ring is thicker so it reads at distance.

## What still gives it away / what I would improve
- **Regular, sparse room.** The scallops repeat at even spacing, and the hall has no clutter at all: no leaflet stand, no pen chain, no queue-ticket dispenser, no chair left a little askew at the counter. Real branches at night are tidy, but not this tidy.
- **The terminal is still a box-modelled object.** A real one has a moulded shell with compound curves, a hood with a soft radius, small fixing screws, and glass that catches the downlight pool more strongly. The screen has no visible pixel grid at close range.
- **Weak counter and seating.** The counter and seating barely read in the dark sides. A low warm under-counter strip, or one more pool on the lounge, would make the room legible.
- **Over-perfect marble.** The marble veins are now subtle; a real stone floor has more slab-to-slab character, and a few slabs with lippage would add life.
- **Speed.** At 87 s/frame at 1440p, the scene is under budget only on the faster runner class. If the overnight job lands on the slower class, the next cuts would be:
  - drop the transparent glazing on the far partition (it is defocused anyway)
  - merge the six wall-washers into fewer area lights
