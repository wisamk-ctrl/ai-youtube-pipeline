# steel-shield-test: notes (look test, 2026-12-27)

**A metaphor, and it should be used as one.** Attacks keep coming, the shield turns them away. No screen, code or real attack is shown.

**Shot.** 85 mm, f/5.6, 1140 mm away, 4 degrees above. Hero: a forged steel shield, 303 mm, tilted 45 degrees, held by two bolted jaws in an iron fork; the
arm strap and its buckle hang below the rim. Behind, soft: window, anvil, tool rail, bench with drawers, a glass-bulb lamp.

**Face.** Hammer flats are geometry; dents, scratches and tarnish are one map drawn in numbers at start (no files). Permanent dents mark most hit
points on the plate, so no new mark has to appear. Gold: the half-round ring round the boss only.

**Motion.** Time runs 5.5 times slower than life (`SLOW`); at real speed a ball would cross the picture in a few frames. Eight 22 mm balls, 330 mm drop,
hits at frames 14, 48, 88, 130, 158, 196, 232, 268. Paths are exact parabolas; bounce 0.66, sliding speed cut to 5/7. Contacts fall on whole
frames, with keys there, so motion blur bends at the bounce. Each ball has its own 300-frame period and jumps back to the top between frames, far
outside the picture. Shiver: up to about 1 degree and 0.8 mm, 12 Hz in real time with a softened start, damped. Camera: closed ellipse, 1.5 degrees each way.

**Path check** (`--check`): smallest gap ball to face 0.00 mm, -0.07 mm with the shiver added (not visible); rivets 15 mm, jaws 17 mm. Longest stretch
without a whole ball in the picture: 26 frames (0.9 s).

**Why the first balls looked like foil.** Not the mesh: seven room lamps each made a bright patch on a small sphere, and motion blur smeared them together;
scuffs in the material added to it. Now the material is plain, the room lamps are unlinked from the balls, one lamp gives one highlight, and a smooth
sky gradient by mirror direction (in the ball's material, seen by nothing as a light) gives the grey top. The shield and stand are still truly mirrored.
A plain sphere shows no spin, so none is keyed. Shutter 0.4 (was 0.5).

**Measured.** 152.7 s per 1080p frame. 480x270, 16 samples, 0..255: 1 vs 301 mean 0.005 (largest 12); 300 vs 1 = 0.99, its neighbours 0.78 and 0.85.
Frames right after a hit: steps of 1.4 to 3.6, the shiver.

**Still weak.** Two balls are in the picture at once for about 25 frames. Balls that leave towards the lens go soft before they are out. The shadow falls beside
the ball, on the side away from the warm lamp, and is hard to see on the dark upper face. The filament blurs to a warm blob.

**Motion test** (300 frames, 960x540, 16 samples): passed on the second try. The first shiver (26 Hz, a cycle of about 6 frames) read as a
stutter; at 12 Hz with a softened start it reads as a ring. Steps: mean 1.50, max 3.56, seam 0.67, no lone jumps, no violet, 0.01% blown.
