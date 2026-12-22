# phone-assistant-chat: notes (2026-12-22; the founder approved still v5 and its motion test)

The earlier versions named below (`archive_scene_v2.py`, `archive_scene_v3.py`, `out/`) were look tests on the machine
that made them and are not in the repository. `tex/screen_frame_0001.png` is a sample written on each run and is not
committed.

**Motion test (all 300 frames, 960x540, 16 samples):** frame-to-frame difference 0.75 to 4.34 of 255 (mean 1.85);
frame 300 to frame 1 = 1.39. The largest steps (about 4.2) are the ten frames in which each question arrives
(frames 13 to 22 and 185 to 190); the founder saw them in the test and passed it. At most 0.1% of a frame is near
white, so no reflection on the glass is blown.

v5 keeps variant a's shot, light, pen and theme and replaces the text marks. `archive_scene_v3.py` is the v3 scene
(block cells). Variant b is dropped by the founder; its code is still in scene.py behind `--variant b`, unmaintained.

## v5: the text marks
- v3's marks were filled blocks: in the sharp zone they read as a barcode. v5 draws each mark from thin
  round-capped strokes, stroke = x-height / 5.6: narrow stems (plain, tall, hanging, some with a short flag),
  bowls with a counter that are open round one corner, bowls with a spur inside, two stems with a bar off the middle
  that runs on past one stem (one stem may be an ascender or a descender), wide marks of three stems or two bowls.
  Widths run from 0.2 to 1.0 x-height. Words of 1 to 10 marks, 15% of them followed by a stop or a comma.
- Drawn at 4x and reduced with LANCZOS to 1368 x 2936 (x-height 30 texture pixels, 1.5 mm); the image node is Cubic.
- Text at about 87% off-white (198, 198, 192); leading 40 units for an x-height of 15 (about 1.35 em).
- The newest answer's gold edge is 3.4 units instead of 2.6 and a little brighter.
- The answer bubble now opens steadily, one line ahead of the streaming text. The first v5 strip opened a whole line
  in one or two frames each time (frame-to-frame difference jumping from 0.9 to 4.6 every 7 frames); fixed.
- **Texture at 200%** (`out/texture_v5_200pct.png`): an invented script. I saw open hooks and bowls, stems with
  flags, comb-like wide marks, no word. Taken one at a time, a plain stem looks like a capital I or a lower-case l,
  and a few bowls recall a mirrored e, a 6, a G or a J; none is drawn as that letter and no run of marks reads.
- **Render at 100%** (`out/crop_v5_100pct.png`, beside the code clip in `out/crop_v5_vs_code_clip.png`): the last
  three lines of the answer are sharp and read as small type with real stroke contrast; the lines above soften
  progressively. Finer than the code clip's marks, which are small pixel bodies.

## v5 measured (4 cores, machine otherwise idle, no --threads)
- 105.2 s for one 1920x1080 frame at 64 samples. Under the 120 s target.
- about 9.3 s a 960x540 frame at 16 samples (mean of 37).
- Seam, 960x540, 16 samples, mean absolute pixel difference on 0..255: frame 300 vs frame 1 = 1.390, frame 1 vs
  frame 2 = 1.390.
- Strip, frames 62 to 91 (`out/strip_v5.mp4`, 30 frames, 1.0 s): frame-to-frame difference between 1.49 and 1.79
  throughout, no jump. In the five extracted frames: dots in a small bubble; one line and a half of text inside a
  gold-edged bubble; then two, three and four lines, the bubble one line ahead, the chat creeping up evenly.
- Stills 1, 76, 100, 200, 300: no blown reflection on the glass in any of them.

## v5: what is still weak
- Only the last three lines of the answer are truly sharp at f/4; the first lines of the same bubble are already soft.
- While it streams, the bubble carries one empty line below the text.
- The subpixel lattice is still not visible at this magnification.
- The background is still plain leather falling into shadow, no bokeh.
- Single marks can recall I, l, 6, G or J (see above).
- Not rendered: the full 300 frames; the question's arrival (frames 11 to 25) was not looked at in v5.

---
(earlier notes follow)

# phone-assistant-chat: notes (look test v3, 2026-12-22)

v1 and v2 (a high three-quarter view of the whole phone, pill-bar bubbles) were rejected: they read as a CG product
mockup. v3 changes the shot and the screen. `archive_scene_v2.py` is the v2 scene; v1/v2 stills are kept in `out/`.

## The screen (both variants)
`screen_rgb(f)` draws the display with PIL for each frame (layout 684 x 1468 units, drawn at 4x, stored at
1368 x 2936) and pushes it into one Blender image in memory. The chat's text is greeked like the approved contract
page: cells of x-height, ascender or descender size, grouped in words with spaces, dots for stops, wrapped
ragged-right, about 40 "characters" a line at a real chat's text size. No letterform exists; checked at 100%
(`tex/screen_frame_0001.png`). Dark theme: charcoal answers, muted blue questions, off-white text, a thin gold edge
on the newest answer only. Status row, header (chevron, disc, greeked name) and entry field are tiny marks.

**Loop:** a turn lasts 150 frames: the question opens out of the entry field, three grey dots appear at frame 22 of
the turn, at frame 48 the dots' bubble becomes the answer and its text streams in over 74 frames, the bubble
opening line by line and the chat stepping up with it; the previous answer loses its gold edge. The pattern is two
turns with long answers (9 and 10 lines), so one pattern is nearly as tall as the chat and no bubble shows twice.
In 300 frames exactly one pattern arrives: frame 301 is frame 1. Frame 1 sits at rest, late in a turn.

**Bug fixed in v2, kept:** with persistent data `image.update()` alone does not reach Cycles after the first frame
of a process; `screen_img.update_tag()` does.

## Variant a, "macro across the glass" (default, the stronger one)
Phone flat on a dark brown leather desk pad, turned 27 degrees. Camera 22 degrees above the pad, 33 cm away, 100 mm
at f/4, looking along the glass from the bottom right corner; only the lower part of the phone is in frame. Focus on
the last lines of the newest answer: its text and gold edge are sharp, the older bubbles recede into soft shapes.
The black lacquer pen with gold trim from contract-seal-desk lies beside the phone, its gold band in the focal
plane. A warm key low from the left, a small cool fill, a warm lamp shade behind that the glass mirrors as a soft
haze over the far end of the screen. Camera: closed ellipse, 4.4 cm lateral, 2.6 cm push-in.

## Variant b, "the screen is the light"
A dim room. Phone 71 degrees upright against two stacked hardbacks, 85 mm at f/2.8 from 1.1 m, camera 14 cm above
the desk. An open notebook with blank cream pages and the pen in front, out of focus; a warm lamp 2 m behind as
bokeh, its reflection in the lacquered walnut. The panel emits 1.0 toward the camera, 1.6 in mirror reflections and
90 as a light on diffuse surfaces (Light Path), which is what makes the notebook pages take its glow.

## Measured (machine shared, `--threads 2`, load average 2 to 3.8)
- a: 242.6 s for one 1920x1080 frame at 64 samples (earlier runs of the same variant: 304.3 and 261.8 s).
- b: 275.9 s for one 1920x1080 frame at 64 samples.
- previews (960x540, 16 samples): 19 to 30 s.
- Not measured on 4 free cores: the 120 s target is neither met nor refuted.
- Seam, variant a, 960x540, 16 samples, mean absolute pixel difference on 0..255: frame 300 vs frame 1 = 1.411,
  frame 1 vs frame 2 = 1.416. (Higher than v2's 0.84 because a macro moves more pixels per frame; the two numbers
  match, which is the point.) Variant b's seam was not measured.

## What is still weak
**a**
- The subpixel lattice (0.14 mm pitch, in the material) is not visible in the 1080p frame, even in the 100% crop:
  at this magnification it is about 2.6 px and the lens blur and denoiser average it away. It costs nothing but
  adds nothing yet; it needs a coarser pitch or a closer camera to show.
- The sharp text is slightly soft at 100%: the texture is 20 px per mm and the camera sees about 16 px per mm at an
  oblique angle; the cells' edges are not crisp.
- The muted blue question bubble is only ever seen blurred, and at frame 1 the whole upper half of the frame is
  soft shapes; the eye has the answer and the pen, nothing else.
- The background is plain leather falling into shadow: the books and the lamp base are modelled behind but do not
  enter the frame. No bokeh highlights.
- The leather grain is one Voronoi bump: fine here, coarse if looked at closely (bottom right of the frame).
- The thin gold edge is discreet; the gold that reads first is the pen's.
- A previous lighting (key at the back left) put a blown rectangle on the glass at frames 76 to 100; the key was
  moved to the side and frames 76 and 100 are clean, but the rest of the 300 frames have not been looked at.
**b**
- The phone is small (about 55% of frame height, 15% of its width) and sharp against a dark room: the screen can
  still read as a graphic pasted on a slab. The chat's text is too small to matter at this size.
- The screen-as-key effect is faint: the notebook pages are grey-blue, the desk shows only a short reflection.
  The 90x diffuse boost is a cheat and still does not make it dramatic.
- The lamp is a plain glowing cone, large and only half-soft; its reflection on the desk is the brightest thing
  in the frame and pulls the eye away from the phone.
- The books are dark boxes; the pen is a silhouette with two gold glints.
**both**
- Only stills were rendered (a: 1, 2, 76, 100, 200, 300 and frame 1 at 1080p; b: 1, 100, 200 and frame 1 at 1080p).
  The streaming text has not been watched in motion in v3; `out/strip.mp4` is the v2 screen and is out of date.
- Phone details (no camera bump, block port and grille) and procedural walnut, as before.
