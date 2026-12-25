# substation-insulators: notes (2026-12-25; the founder approved the motion test)

**v2 changes.** The lens is 3.7 m from the front bushing (was 7) and just above the lid (was below), 85 mm, f/2.4 (was f/1.5).
Phases stand 1.6 m apart (was 1.2) and the bushings have 9 sheds (was 15). Clamp a third from the top, duller tarnished brass.
Drum darker, streaked, cropped by the frame behind the third bushing. Radiators and fan moved to the left, whole in the frame.
Glaze has a clear coat; rain beads stand on the sheds as well as hang from them.

**Light.** A warm work lamp 2 m to the left, so the light falls off toward the sisters; a weaker one over the lid behind;
cool sky from behind on the right rims the sheds. Two far lamps, soft and pale. Sky darker, with cloud bands.

**Built** in metres, all geometry; no texture files, no marks. Distance haze is emission by ray length, not a volume.

**Motion.** Camera: closed ellipse, 13 cm each way, 12 cm push, 4 cm rise; focus stays on the front bushing.
Fan: 3 turns a loop, 3.6 degrees a frame, blade pitch 72.

## Measured
- 148.1 s for the 1920x1080 frame at 64 samples, 4 threads (120.4 s for a near-identical version).
- 640x360, 24 samples, mean difference on 0..255: frame 1 vs 301 = 0.034 (largest 35); 300 vs 1 = 1.656; 299 vs 300 = 1.664; 1 vs 2 = 1.706. Camera and fan values are identical at 1 and 301.
- Shimmer (there-and-back change), preview frames 100 to 107 only: 0.28 mean, 1.47 in the worst tile (rain beads on the front sheds). v1 had 0.13 and 0.63.
- Motion test (all 300 frames, 960x540, 16 samples): steps mean 1.39 (0.89 to 1.74), seam 1.61, no lone jumps, no violet; there-and-back
  change 0.28 on average, 1.1 in the worst tile. One soft tile on the second bushing jumped at frame 260 (3.43 beside 1.47 and 1.42);
  at 64 samples it does not (1.03 beside 1.41 and 1.17), and the change at the rain beads falls from 2.2 to 1.5.

## Weak
- The rain beads keep a faint sparkle at 64 samples.
- The fan overlaps the front bushing in part of the loop (about frames 1 to 150) and its guard is lost in the blur.
- The small bright reflections on the second and third bushings are regular rows.
- The gantries and pylon are dark and very soft: less plain than in v1. The tank shows as its lid only, not its side.
- The brown porcelain is still a second warm colour. The clamp's flat ear with two bolts faces the lens.
