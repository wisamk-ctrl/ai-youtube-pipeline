# data-center-corridor: notes (look test 2026-12-31)

`f 7.1, 45 mm`: wider than the usual 75 to 100 mm, because the place is the subject and must read as a corridor. Lens 0.66 m up, about 0.9 m from the lock.

**Built.** One leaf (300 mm) of a split rack door, 34 degrees open: a punched sheet with real holes (6 mm, 8 mm pitch, rolled rims), folded stiles, swing
handle and key cylinder as height fields, lift-off hinge, amber "door open" lamp. Paint is worn to steel at the edges. Aisle 1.2 m wide, 21 racks a side:
split doors left; on the right single doors and six open racks with servers, rails and leads. Worn 600 mm tiles, ten or so pierced; a ladder tray crosses the aisle.
The far doors' perforation is an average colour, not holes: finer than the lens resolves there, so it cannot shimmer.

**Light.** Six sections, each a pair of area lights the camera never sees, washing the opposite row. The warm key and a cool fill are light-linked to the hero only.

**Motion** (`level`, `cam_at`). Sections rise from the far end towards the lens, 12 frames apart, 20-frame ramps (frames 3 to 83), and fall the same way
(204 to 290, 26-frame ramps). Standby level 20%, never 0. Camera: closed ellipse, 34 mm sideways, 30 mm along.
A hole moves about 1.3 px a frame against a 22 px pitch.

## Measured
- 1920x1080, 64 samples, 4 threads: 154.0 and 190.3 s (nearly the same scene; shared machine).
- 640x360, 24 samples, of 255: frame 301 vs 1 mean 0.0135 (largest 28, hole rims); 300 vs 1: 1.53; 299 vs 300: 1.53. Frame 301 alone vs reached from 299: 0.
  Measured before the last small changes to lamp colour, rim wear and the far doors' stripes.
- Five neighbouring frames at 1080p, 64 samples, of door holes, floor grilles, right row (during a ramp): worst 40 px tile departs 0.77 from its neighbours' mean.
- No violet pixels; 0.7% of the still is over 180.

## Still weak
- The leaf takes about a third of the frame.
- The left row is plain doors only and reads a little like lockers; the servers are on the right.
- The hole rims near the middle are bright and thin: the first place to look for twinkle at 16 samples.
- The warm key has no visible source.

## Motion test (960x540, 16 samples, 300 frames)
- Change per frame: mean 1.73, largest 2.28 at 175, loop point 1.29. No lone jumps. Blown 0, violet 0.
- There-and-back change 0.225 on average, worst tile 0.85, on the door holes. One tile step, 1.45 times its neighbours, at 191.
- Door holes looked at by eye at 38-42, 118-122, 173-177, 238-242 and across the loop: they slide evenly, no crawling pattern; a few rims glint for a frame.
