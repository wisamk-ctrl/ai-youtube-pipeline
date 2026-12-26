# telecom-tower-dusk: notes (v2; motion test approved by the founder 2026-12-26)

Camera, layout and skyline are as in v1.

**v2 changes.**
- **Brass bar:** 14 mm thick (was 9) with rounded edges; brushed along its length; gentle waves in the metal break up what it mirrors;
  tarnish round the bolts and edges; a few scratches. Its card light is narrower and paler: a warm one made it look like varnished wood.
- **Red lamp:** two walls of dark red ribbed glass (a coloured transparent filter, no refraction) round a small bulb with a filament; dusty
  metal cap, wire guard. Nearly dark at the loop seam; peaks at frames 76 and 226. Transparent bounces 10 (was 2).
- **Left antenna:** dark grey, a joint with screws, rivets down the edge, rain streaks, chips. Mean 88 of 255 (was 104).
- **Dish cover:** dirty runs, one rub mark, slightly uneven surface. **Slack cable:** sway 10 cm (was 6), scaled by the sine sum.

**Shot.** 100 mm, f/4.5, 7.6 m from the mast, just below its top. Lattice mast 0.58 m square, bolted angles and gussets;
0.6 m microwave dish with a weathered cover; two sector antennas; cable run with clamps; brass earthing bar (the gold);
red warning lamp; wind vane and cup anemometer. All geometry, no texture files, no marks.

**City.** About 95 invented buildings from 430 m to 3.6 km, placed by where they stand in the picture. The wall grid, the
lit rooms and the paler left faces are one shader; distance haze is emission by ray length. A city drawn as haze only
looked like cardboard: the wall grid and the two-tone faces fixed that, and f/4.5 (was f/3.4) keeps them readable.

**Motion.** Camera ellipse 15 cm each way, 22 cm push. Cups 5 turns a loop. Vane and slack cable: sums of whole sine waves.
Red lamp: two slow swells. All keyed past both loop ends.

## v2 measured
- 142.1 s for the 1920x1080 frame at 64 samples, 4 threads.
- 640x360, 24 samples, mean difference on 0..255: frame 1 vs 301 = 0.033 (largest 38); 300 vs 1 = 1.328; 299 vs 300 = 1.353.
- Shimmer (there-and-back change), preview frames 60 to 67 only: 0.23 mean, 1.22 in the worst tile, at the brass bar.
- Violet test 0.005% of the still; nothing visibly blown out.

## v2: still weak
- The brushing on the brass sparkles faintly: there-and-back change about 3.0 at 16 samples, 2.2 at 64 (frame 65).
- The dish's dark runs are strong enough to be noticed; they can be halved in `specks` (the 0.6 in `rn`).
- The antenna is dark but turns brownish in the warm lamp. The skyline sliding behind the mast is still most of the movement.

## Motion test (300 frames, 960x540, 16 samples)
- Steps mean 1.22 (0.90 to 1.45), seam 1.33, no lone jumps, no violet, nothing blown out.
