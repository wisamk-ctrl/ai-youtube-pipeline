# lecture-hall-laptop: notes (motion test checked 2026-12-26)

**Built.** Six curved rows (0.90 m deep, 0.33 m up each), one aisle, individual back rests and fold-down seats, a board
wall, lectern and bench, tall windows on the left. The top row is painted once with scratches, pen dents and old ink
(0.2 mm a pixel, made in the script, no texture files). Lens 46 mm at f/4: the place is the subject; 75 mm lost the rows.

**Light.** One real sun (20 degrees up) through real window openings and boughs, so patches and leaf shade are true
shadows. Area lamps stand in for the sky at each window and for light coming back off floor and walls. Two small lamps
are linked to the brass inkwell only.

**Motion (whole cycles or closed curves).** The notebook's free leaf lifts at about 1.6 s and, less, at 6.6 s (pose shape
keys and a ripple). Boughs sway, the sun breathes with thin cloud, the screens breathe 10%, 16 specks of dust drift, the
camera makes one ellipse of 26 mm.

**Learned.** Without a back rest for each seat the rows read as church pews. A laptop turned toward the lens looked like a
product shot; turned away it looks left behind. A row in full sun went pale like stone: boughs now shade it.

**Fixed in the motion test.** The light in the whole room jumped at frames 113 and 263. The screens breathe, and on AUTO Cycles starts or stops
sampling a mesh as a light when its strength crosses a threshold. `emission_sampling = 'FRONT'` is now set on the screens; do not remove it.

**Motion test** (300 frames, 960x540, 16 samples): steps 0.82 on average (0.63 to 1.10), loop join 0.97, no lone jumps. Leaf shadows change a little
unevenly at 16 samples; the patch checked at 64 samples (frames 79 to 82) is even.
