# network-lines-globe: notes (look test 2026-12-31)

**Shot.** 80 mm, f/5.6, 2.35 m from the middle of a 1.2 m display globe, lens 7 degrees below its middle. Globe cut by the left, top and bottom of the
frame. Sharp: Arabia, the Gulf, Iran. Behind: a tall window with bars at dusk, a few lit rooms outside.

**Data** (`build_geo.py`, needs shapely, scipy, pillow; writes `geo/`). Coasts and lakes: Natural Earth 1:10m, public domain. Heights: AWS open
Terrain Tiles, zoom 4 (SRTM, GMTED2010, ETOPO1; the set asks for a credit). Exaggerated and smoothed. No borders, names or letters. `geo_src/` is only
the download; `scene.py` needs only `geo/globe.npz` and `geo/coast.png`.

**Built in geometry** (mm). Land: plates 4.6 thick with a rounded cast edge plus up to about 9 of relief, 1.9 million triangles. Wires 2.9 thick (gold 4.0), up to
38 above the pins. 31 turned pins at real hub cities, 6 with a glass lamp. Rivets at the crossings of a 15-degree engraved net. Fixed meridian ring with a stroke a degree.
**In the shader:** patina, rubbed heights and edges, dust at the foot of the coasts, turned grain of the steel.

**Motion.** Globe: 12 degrees each way and back, eased, at most 2.6 mm a frame. The key lamp is fixed, so shadows travel. Lamps: 24 frames apart, 14 frames up,
40 down, never off. Camera: small closed ellipse.

## Measured
- 169.6 s for the 1920x1080 frame at 64 samples, 4 threads (203.7 s for the version before).
- 640x360, 24 samples, of 255: frame 301 vs 1 mean 0.020, largest 32; 300 vs 1 1.02; 299 vs 300 0.82. Frame 301 alone vs from two frames earlier: 0.
- There-and-back change after following the motion (crop at 1920x1080, 64 samples, frames 74-77, before the last light and lamp changes): mean 1.41, worst 40 px
  tile 3.8, on mountain and coast edges. Side by side the crops look steady.
- Final still: 8.7% of pixels over 180, 1.6% over 230 (the Mediterranean and the land at the top left).

## Still weak
- The steel sea at the top left and the land at the top are the brightest areas, brighter than the gold.
- The lamps are about 20 px wide: their change is a detail.
- The mountains look a little pitted close up; the wires are clean and even, with little wear.
- The south of Africa side falls to near black. The window can read as an office front.
- The globe reverses twice a loop; it never makes a full turn.

`geo/globe.npz` is packed (whole numbers, differences, xz), and `trim_geo.py` drops the land the camera never sees: 1.9 million triangles to 0.73 million, 4.9 MB to 1.45 MB
(the repo allows 2 MB a file). Run `build_geo.py`, then `trim_geo.py`. Trimmed against the tested clip, frames 1, 80, 150, 225 at 960x540, 16 samples: mean 0.05 of 255, no 60 px tile over 0.4.
**A camera or globe move that shows other land needs both scripts run again.**
**Credit** (heights): Terrain Tiles on AWS Open Data (Mapzen/Tilezen), from SRTM, GMTED2010 and ETOPO1.

## Motion test (2027-01-01, 960x540, 16 samples, 300 frames): pass
- Frame steps of 255: mean 6.06, smallest 0.61, largest 9.01 at 80; loop point 1.02. Blown 0.02% at most, violet 0. No lone jumps, no tile jumps.
- There-and-back 1.183, worst tiles 4.9 and 4.1 on coast and mountain edges at the top left: the whole globe moves. Five frames side by side at six spots: steady.
- Frames 110-195: light patches come and go on the plain south of the mountains. It is the key lamp through the gaps between the peaks, and it fades smoothly.
