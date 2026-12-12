# mena-orbit-night: notes

## What it is
Earth at night over the Middle East, seen from orbit at about 2,350 km altitude. The camera is above the western
Black Sea and looks south-south-east. In frame: Türkiye in the foreground (Istanbul, Ankara, Izmir), the eastern
Mediterranean with Cyprus and a soft moon glint, the Levant coast, the Nile delta and valley as a bright ribbon,
the Red Sea, the Arabian Peninsula (Riyadh, Jeddah/Mecca, Medina) and the Gulf coast cities near the horizon. The
dawn limb glows azure on the left (east), with a thin cyan airglow line along the night limb. There are no borders
and no labels. The camera drifts on a closed path (about 0.4 deg lat/lon), so frame 301 equals frame 1.

## Geography: data sources (PyPI only)
- Land and ocean: `global-land-mask` (GLOBE 30-arcsecond mask).
- Lakes (Nasser, Van, Dead Sea, Caspian...): GSHHS high-res polygons from `basemap-data` / `basemap-data-hires`.
- Nile, Tigris and Euphrates courses: WDB II rivers from `basemap-data`. Used to place the irrigated band and the
  villages along the rivers.
- Terrain detail: luminance high-pass of `basemap-data`'s Natural Earth shaded relief (`shadedrelief.jpg`).
- City lights: real city coordinates with approximate metro populations, listed in `geo_textures.py`. Gas flares
  sit on real oil and gas fields.
- Everything is baked by `geo_textures.py` into 4 files, 4.75 MB in total, every file under 2 MB:
  `tex/albedo_{reg,wide}.jpg` (q92, 4:4:4) and `tex/data_{reg,wide}.png` (RGBA: sqrt light intensity, LED-white
  fraction, cloud cover, land mask). `scene.py` only reads those files, so the runner needs just bpy, numpy and PIL.
  Repacking from the earlier 16 MB PNG set changed frame 150 by a mean of 0.06/255.

## Look decisions
- The atmosphere is analytic (an emissive and transparent shell computed from the ray's impact parameter). There is
  no volume, so it is fast and has no noise. The back faces of the shell skip the whole graph.
- Clouds are folded into the surface shader, since 7 km of parallax is under a pixel from orbit. City lights under
  clouds are pre-diffused in the texture.
- All lighting is direct: sun, moon, emissive lights and the analytic sky. Bounces are 0 and transparent bounces 6.
- The grade lifts the deepest shadows toward indigo, adds slight lateral CA, a vignette and fine grain.

## Still to improve
- Settlement lights are still built from round point clusters. Real VIIRS night imagery has road-shaped sprawl,
  ring roads and industrial hot spots. A street-graph generator per city would read more photographic.
- The moon glint is a smooth GGX lobe. A real glint breaks up into wind-streak texture and sun-glitter sparkles.
- Clouds are a 2D coverage layer with tonal shading only (no bump, for speed). Raked moonlight on cloud tops and
  lights scattering inside thin cloud would help.
- The dawn shows only on the limb and the hazy far ground. A sunlit sliver of land at the terminator would
  sell "dawn approaching" more strongly. It needs the sun moved a few degrees west, but then the Gulf cities fade.
- At 2,350 km altitude the horizon curves strongly. ISS footage (400 km) is flatter, but it cannot hold Istanbul,
  Cairo and the Gulf in one frame.
