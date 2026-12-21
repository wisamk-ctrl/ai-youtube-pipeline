# contract-seal-desk: notes (2026-12-21; the founder approved the look test as it is)

**What it is:** three A4 sheets on a lacquered dark walnut desk, the top one signed (an ink flourish that spells
nothing) and sealed with a gold foil seal; a capped black lacquer pen with gold trim lies across the lower edge.
60 mm at f/4, focused between the seal and the signature. One warm key (a desk lamp, back left), a cool window
fill from the camera's right, a small warm kicker. No violet anywhere.

**Loop:** the camera runs a closed ellipse (lateral drift of about 11 cm with a 6 cm push-in), keyed on every frame
as a function of ph = 2*pi*(f-1)/300, so frame 301 equals frame 1 and motion blur is real. The lamp breathes by 3%.
Nothing else moves: a pen writing with no hand read as fake in the code-drawn version.

**Page:** `tex/page.png` is made by PIL each run: words of glyph-sized blocks (x-height, ascender, descender), a
heading, numbered clauses, two signature lines. No letterform exists, so nothing is readable at any distance.

**Seal:** real geometry, a 720 x 120 polar grid: scalloped rim, radial ridges, three raised rings, a shallow dome.
No emblem.

**Measured (4 CPU cores):** 105 to 112 s a 1920x1080 frame at 64 samples with OpenImageDenoise; about 8 to 11 s a
960x540 frame at 16 samples. 300 frames on one machine at 1080p: about 9 hours.

**Found while making it**
- Sheets 0.2 mm apart with 0.35 mm of waviness: a lower blank sheet showed through the top page and erased a band
  of type. They are now 0.85 mm apart.
- At this low angle a paper with sheen mirrored the lamp and washed the type out: specular is down to 0.06.

**What I would still improve**
- The bottom third of frame 1 is empty desk: a soft foreground object (a folder edge was tried and read as a pale
  block) or a tighter start would help.
- The background never comes into frame: the brass lamp base, the books and the tumbler are modelled but the
  camera looks down past them. A lower, longer move would bring their bokeh in.
- The pen crosses in front of part of the signature from frame 1 to about frame 120.
- The walnut is procedural noise: fine out of focus, less convincing if the camera ever focused on it.
- Only stills and a 25-frame strip were rendered: the full 300-frame loop and its seam are not checked.
- `tex/page.png` (1.6 MB) is made again on every run and is not committed.
