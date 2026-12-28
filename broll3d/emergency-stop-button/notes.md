# emergency-stop-button: notes (motion test passed 2026-12-28)

**Shot.** 75 mm, f/11, 420 mm away, 16.5 degrees above the panel, which itself slopes 18 degrees, so the lens looks almost level into the
hall. Hero: a 62 mm red mushroom head with an engraved turn-to-release arrow (two on the head, one in view), scratched and nicked at the rim, on a
91 mm muted yellow plate. Around it: grey-green hammer-finish steel, a riser with a brass-rimmed gauge, key switch with a steel key, guarded dull green
push button, knurled knob, gland and armoured conduit. Behind: a six-axis robot at work, presses, tall windows, two warm lamps.
f/11 is outside the usual range: wider, the robot dissolves into blobs.

**Why the button is still.** Nobody is seen, and a real one only moves when a hand hits it. It would look haunted, and a pressed button would
have to stop the robot, which breaks the loop.

**Motion.** Robot: works at one fixture, swings across, works at the second, swings back, once a loop. Its work lamp travels with it, so a
reflection slides over the red dome. The gauge's needle follows the arm 7 frames late and breathes. Camera: closed ellipse, 2.8 degrees each way, 26 mm push.

**Different from its neighbours.** server-power-switch: upright server face, brass lever, fan. padlock-key-cabinet: hanging lock, brass key. Here:
sloping desk panel seen from low, a red hero, no brass on the hero or the key, a working machine in the hall.

**Marks.** One straight row of plain strokes on the plate, faded evenly. Patchy wear was removed: it turned the strokes into something like letters.
The plates by the key switch and on the riser are soft or dark.

**Built.** All geometry from code; tex/ (scratches, strokes, smears) is drawn on every run. Robot joints follow agent-robot-cell, new tool and paint.
The hammer pattern is a 2D lookup: the 3D one was much slower.

**v2 repair.** Hammer finish finer and about 60% shallower, roughness 0.45 to 0.54, no metal in the paint, less dust: painted steel, no foil glare. Housing
paint chipped only on its folds, at the corner and round the two front screws. Plate deeper and duller; gauge rim about half as wide, bronze-gold.
Push button: slightly domed satin plastic, dull green. Button, arrow, robot, camera and lamps unchanged.

## Measured
- 162 s for the 1920x1080 frame at 64 samples, 4 threads (aim 150 s, not met).
- Camera, joints, needle and lamp: frame 301 equals frame 1. Pictures at 640x360, 32 samples: mean 0.033 of 255, largest 9.
- Fizz, bare panel at lower right, frames 88 to 90 (the lamp is moving), 2560x1440, 64 samples, camera shift removed with the panel's own plane: the middle
  frame differs from its neighbours' mean by 0.60 to 0.69 of 255 (v1: 0.99 to 1.08); 99th percentile 2.3 to 3.1 (v1: 4.5 to 5.0).
- Blown 0.02%.

## Still weak
- The robot is soft: it reads by its shape and its swing. At the first fixture it points partly at the lens and is harder to read.
- The hammer pattern is now faint where the light falls, at the lower right; it shows best on the left.
- The chips round the housing's upper screw form a small ring. The push button's top is pale under the sky light.
- The work lamp is a cheat: no lamp is seen on the arm.

**Motion test (960x540, 16 samples, 300 frames):** passed. Average step 1.32, largest 1.98, seam 1.35, no lone jumps, no violet, shimmer 0.13. Three small areas flagged (frames 88, 138, 165) are the sliding reflection and the robot passing. The same frame is identical from two different batch starts.
