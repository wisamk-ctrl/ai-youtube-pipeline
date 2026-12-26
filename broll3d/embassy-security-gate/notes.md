# embassy-security-gate: notes (v2; motion test checked 2026-12-26)

**v2 changes.** (1) The orange rust is gone: chips now show an older grey coat and dark bare iron, with only traces of dull brown at joints;
the hammered faces and the chips stay. (2) The camera pans 28 degrees instead of 50, more slowly, easing at both ends; its lens faces the
viewer in all six strip frames. Nothing else was changed.

**Shot.** 80 mm, f/5.6, 1.72 m from the lock, 24 degrees off the gate, slightly from below. Sharp: lock case, brass lever, bolt, intercom,
camera. Soft, 36 m behind: a stone front with a columned porch, steps, a lit open doorway, windows, a balustrade and a plain dark cloth on a pole.

**Built in geometry.** Every bar is swept with uneven forged faces and worn corners; twisted bars, scrolls, rail and rivets; hammered lock
case, keyhole with its hanging cover, bolt and strike; dressed limestone with sunk joints, pits and chips; the whole building.
**In the material:** paint in coats (black, older grey, dark bare iron), nested contours of one noise. No textures, text or marks.

**Light.** A small warm street lamp from the upper left through leaves (out of the picture, shadows only); cool sky from the right and
from behind the bars; the building has its own washers, porch lamp and hall. Gold: the lever and its rose only.

**Motion.** The camera head pans 28 degrees across and back, slowing at each end. Leaf shadows sway (2 to 8 cycles a loop). The cloth
(5 and 8 cycles) and lantern (4 to 6) move softly behind. Viewpoint: closed ellipse, 1.7 degrees each way.

## Measured
- 144 s (v1: 127 s) for the 1920x1080 frame at 64 samples, 4 threads.
- 640x360, 24 samples, 0..255: frame 1 vs 301 mean 0.058 (largest 10). On v1: 300 vs 1 = 1.98; 1 vs 2 = 2.00.
- On v1, preview frames 60 to 69: steps 1.69 to 1.87; second difference 1.1 on average, 5.3 in the worst tile, where the camera head turns.
- Motion test (300 frames, 960x540, 16 samples): steps 1.82 on average (1.31 to 2.43), loop join 1.98, no lone jumps.

## Still weak
- The lamp is strong and its shadows crisp, so the pier can read as late sun, not evening.
- The cloth on the pole is only a dark shape against a window; the lantern is mostly hidden by the bars.
- The chips at the joints now read as pale grey-brown worn patches in the warm light; brown spots are barely visible.
- The pan is quieter than in v1; the leaf shadows carry more of the movement.
- Cameras are usually mounted higher; here it sits just above the intercom.
- The doorway is the largest warm shape behind; at some frames a bar covers part of it.
