# planning-notes-glass-wall: notes (look test, 2026-12-29)

**Shot.** 60 mm, f/9, 27.5 degrees off the glass, about 0.5 m from the amber note. 60 mm, not 75-100: a longer lens lost the row of notes running away.

**Built.** 25 paper notes (76 mm, two of 101 mm), held by their top 17 mm, bent below, soft folds. Marker lines are ribbons with denser edges
and dry streaks. The glass is two faces 7.5 mm apart (how deep 12 mm looks), each mirroring by angle, so every note has a double reflection.
A thin film of dust and wiping catches shadow and light. Mirroring at right angles is set at 7.5%, not the real 4%, so the reflections read.
Behind it: a table, eight chairs, sideboard and lamp, pendants, slatted wall, windows with blinds, a drawn city.

**Motion.** Air from a vent passes along the glass from frames 66 and 212, about 1.1 m/s; flutter cycles are 15-20 frames. A car's headlights outside
sweep from the far end toward the lens, frames 61-146 (about 121 at the amber note). Never at 0 (1e-5 of the power). Camera: one closed ellipse, 12 mm each way.

**Measured.** Loop: frame 301 vs 1 at 640x360, 16 samples: mean 0.027, largest 4 of 255. Frame 122 alone vs reached from 120: difference 0.
Still: brightest channel 209 of 255. 197 s a 1080p frame (238 s before the glass was simplified for rays other than the lens's).

**To check in the motion test.** The film's faint streaks during the sweep, flutter speed on the near notes, grain in the dark corners.
Marks on the notes are upright strokes and dots, drawn in the script; no texture files are written.

**Motion test 1 (2026-12-29): failed on one spot.** The tumbler on the table twinkled: roughness 0.12 mirrored the pendant as a point too small to sample evenly,
so its brightness jumped at about ten frames. Glassware roughness is now 0.5. On that patch, the largest pixel step fell from 75 to 18 of 255 (frames 97-101, 196-200).

**Motion test 2 (2026-12-29, 960x540, 16 samples, all 300 frames): passed.** Mean step 0.81 of 255, largest 2.39 (frame 107, the headlight sweep), seam 0.56.
No lone jumps, no tile jumps (12 before), no violet. Brightest point of the glassware: jumps of at most 3 of 255 from frame to frame, 53 before.
