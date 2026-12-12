# gulf-relief-map: notes

## Geography (PyPI data only)
- Coastline / land mask: `global-land-mask` 1.0.0 (GLOBE 1 km).
- Country borders: `basemap-data-hires` 2.0.0, `countries_h.dat` (WDB II), rasterised as 0.9 mm engraved grooves, land only.
- Relief: `basemap-data` 2.0.0 `etopo1.jpg` (ETOPO1 hypsometric tint). Elevation is *estimated* from the tint
  colour, calibrated on known points (Kuwait 50 m, Riyadh 600 m, Hejaz 2000 m, Asir 3000 m), smoothed to hide JPEG
  blocks. This gives approximate relief only: Hejaz/Asir escarpment, Yemen highlands, Hajar, Zagros, Tuwaiq read correctly.
- City positions: true lat/lon of Riyadh, Kuwait City, Manama, Doha, Abu Dhabi, Dubai, Muscat (equirectangular, cos 22 deg).
- `build_geo.py` regenerates `geo/` (needs those pip packages + scipy). `scene.py` only reads the baked `geo/` files
  (numpy + Blender image loading), so the GitHub runner needs no geography package. `geo/` is 2.0 MB, every file
  < 2 MB: grids.npz (mesh-resolution land uint8 + elevation uint16, compressed), detail.png (1024 wide, the source
  hillshade's native ~810 px), borders.png, seadist.png. The shader's height texture is built from the grid in memory.
  Check after the size cut: frame 150 at 1080p differs from the earlier still by 0.11/255 on average.

## Self-review against the contract lessons
- Fixed: lights were aimed away from the model (inverted yaw), then the first lit pass was blown out and pale;
  re-balanced to a raking warm-white museum key from the NW, a dim indigo fill for violet shadows, and a dimmed
  reflection softbox so the resin reads dark blue instead of grey-white.
- Fixed: relief "crunch" from over-strong hillshade bump; sand colour moved from pink/lavender to warm sand.
- Fixed: tiny UAE shoals and the resin meniscus bump made dark "mushroom" specks and sparkly coast teeth; coast now
  uses a 3x3-smoothed land fraction (sub-2 mm shoals stay under the resin) and the meniscus bump is off.
- Loop: frame 1 vs 300 at 640x360 differ by 0.46/255 mean (drift + pulse are pure functions of the frame).
- Speed: 313 s -> 83 s per 1440p frame on the runner (48 -> 16 spp, linear texture filtering, no resin coat lobe,
  bounces 3/1/1, arc filaments excluded from light sampling, fewer noise octaves inside the bump graph).
  scene.py prints render phases with elapsed time to the log for profiling.

## What I would still improve
- Relief is from a colour-tint proxy, not a real DEM: big mountains are right, but plateaus are soft and slightly
  "pillowy" (Iran especially). A PyPI-installable DEM would make the terrain truly scale-correct.
- Resin is a flat opaque plane: real poured resin shows depth (bathymetry under a tinted clear layer) and small
  dust/bubble imperfections. Would add a clear coat over a shallow bathymetry layer if the render budget allows.
- No dust or handling wear on the model surface itself; the bronze tray is clean. Add faint dust in crevices.
- Tiny UAE islands read as dark specks in the resin; correct geography, but could get a lighter sand rim.
