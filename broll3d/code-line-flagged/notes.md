# code-line-flagged: notes (2026-12-22; the founder approved still v4 and its motion test)

The earlier versions named below (`scene_v1.py` to `scene_v3.py`, `tex_v2/`, `out/`) were look tests on the machine that
made them and are not in the repository. The look test was called `code-monitors-audit`; the slug changed because
the picture is one screen, not three.

**Motion test (all 300 frames, 960x540, 16 samples, 4 cores):** frame-to-frame difference 0.43 to 0.87 of 255
(mean 0.69) with no spike; frame 300 to frame 1 = 0.84. 7.6 s a frame on average, 9.8 s at worst.

v1 and v2 (three monitors of coloured bars) were rejected as "AI slop"; they are kept as `scene_v1.py`,
`scene_v2.py`, `notes_v2.md`, `meta_v2.json`, `tex_v2/` and the v1/v2 files in `out/`. v3 is a different picture,
built on what made the contract clip work: type you cannot quite resolve, one sharp detail, everything else soft.

**v4 = v3 with a bigger gold mark** (the founder's one request; shot, theme, glyphs and light are unchanged; v3 is
kept as `scene_v3.py`, `notes_v3.md`, `meta_v3.json`, `tex_v3/`, `out/*v3*`). The whole flagged statement (48 cells,
about 4 times the old underline) now has its glyphs tinted warm gold and a thicker squiggle (6-pixel zigzag, 3 deep,
2 thick) under all of it; the current-line band is a soft gold across the editor's width; the gutter mark is a
12-pixel dot left of the line number; the scrollbar has a gold tick (it is outside this frame). The camera aims
12 mm higher, so the line sits just above the frame's middle. Checked at 480x270 (`out/thumb_v4.jpg`): the gold
line is the first thing the eye finds. Seam on previews: frame 300 vs 1 = 0.84 of 255, 1 vs 2 = 0.86 (1 vs 100 =
17.5). 1920x1080 at 64 samples, `--threads 2`, machine shared: 134.6 s.
Still weak in v4: only the middle third of the flagged line is tack sharp (the focus plane crosses the panel at 38
degrees; both ends of the line are soft); the gold band, blurred, widens toward the right edge of the frame and
can read as a faint beam; the gutter dot is far out of focus; the scrollbar tick is never seen.
The numbers and the "finding is small" remark in the sections below are v3's.

**What it is:** a close, off-axis look at ONE monitor of code at night. 90 mm, f/2.8, about 38 degrees to the
panel, 0.6 m away, a little below the marked line. A vertical band of text through the mark is sharp; toward both
sides of the frame it falls out of focus. One line carries the finding: a gold squiggle under one expression, a
gold dot in the gutter, a faint band, a soft block cursor at its end. Left of the monitor's edge (aluminium,
catching a warm practical) there is only bokeh: a second screen as a blue-grey slab and a few amber discs.

**The picture on the panel** (`tex/editor.png`, 2560x1440, drawn pixel for pixel by numpy, sampled "Closest" so
every panel pixel is a square): a restrained dark theme (#0d1117 ground, #c9d1d9 text, muted blue, teal, sand),
72 lines on an 8x20 monospace cell, a gutter of line numbers, indent guides, a scrollbar, comments as dimmer runs.
Each character is a glyph cell: an x-height, ascender, descender or cap-height body 4 to 6 pixels wide with
rounded corners, sometimes a one-pixel hole or nick; brackets and quotes are thin tall cells, plus dots, commas,
colons and dashes. Looked at the texture at 200%: it reads as a small bitmap font in an unknown script. No letter
or digit is drawn; some bodies with a hole resemble an "o" or "a" shape in isolation, and the dash, dot, colon and
double dash are real punctuation shapes.

**Panel surface:** emission behind matte glass (roughness varied by a fine noise = the anti-glare sparkle, 10% in
brightness too), a lifted black, dimming at grazing angles, sparse dust in the shader, and each pixel's RGB stripes
and black matrix at half strength (`GRID = 0.5`). Tested at full strength on a crop of the sharp zone: a fine mesh
shows inside the glyphs at 2560x1440, nothing visible at 1920x1080, no colour moire at either size; four
consecutive frames of that crop differ by a steady 1.6 of 255 (no crawl seen in stills).

**Loop:** the text is static. The camera runs a closed ellipse (about 2 degrees of arc around the mark, 3.5 cm
push-in, 1 cm of height), the focus slides 6 mm each way along the line, the cursor fades 6 whole times; all keyed
per frame from ph = 2*pi*(f-1)/300. Seam on 960x540 previews, 16 samples: frame 300 vs 1 = 0.94 of 255, frame 1
vs 2 = 0.96 (1 vs 100 = 20.6).

**Measured (`--threads 2`, other renders on the other cores):** 163 s and 170 s for 1920x1080 at 64 samples;
about 16 s for a 960x540 preview. Not measured on 4 cores.

**Found while making it**
- A lamp raking matte glass puts a warm veil over the whole panel (the light's specular factor did not remove
  it): the panel's specular level is down to 0.13, which keeps a gradient near the lit edge and the blacks elsewhere.
- Small bright emitters gave dotted, noisy bokeh discs: the points are now 2 to 3 cm wide and dim.

**Beside the approved contract clip (`out/beside_approved_v3.jpg`):** it holds as footage of a monitor: depth of
field, the lit edge and the bokeh do the work. It is weaker as a picture: the contract has a big gold object as its
hero, here the gold is a 130-pixel squiggle.

**What I would still improve**
- The finding is small. At thumbnail size "one line is marked" can be missed; a slightly wider band or a tighter
  frame would trade realism for legibility.
- In the sharp band the glyph cells are resolved (about 10 px wide at 1080p). They read as a tiny bitmap font,
  but a viewer who stops the frame sees blocks, not letters. That is the cost of the no-text rule at this distance.
- The right third of the frame is empty out-of-focus panel (code lines are short there).
- Dust and the pixel structure are in the shader but do not show at 1080p; nothing proves them at this size.
- The background is three or four discs and a slab: enough for a still, thin if the eye rests on it.
- Motion is untested: only frames 1, 2, 100, 200, 300 as previews, 100 at 1080p and four consecutive crops.
  The cursor fade, the focus breathing and the camera's pace have not been seen as a strip.
- The clip no longer shows several monitors or scrolling: `meta.json` drops those two search phrases.
