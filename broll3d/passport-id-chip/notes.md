# passport-id-chip: notes (2026-12-22; the founder approved still v2 and its motion test)

`scene_v1.py`, `meta_v1.json`, `dev/` and `out/` named below were on the machine that made the look tests and are not
in the repository; the notes of v1 are kept at the end of this file. `tex/` is made again on every run and is not
committed.

**Motion test (all 300 frames, 960x540, 16 samples, 4 cores):** frame-to-frame difference 0.79 to 0.95 of 255
(mean 0.87); frame 300 to frame 1 = 0.83; no pixel near white in any frame. 12.7 s a frame on average.

The founder saw v1 (`scene_v1.py`, `notes_v1.md`, `meta_v1.json`, `out/v1/`) and did not reject the look; he asked
for one more pass so the passport reads as a passport. v2 keeps the card, the chip, the type, the materials and the
light mood and changes the arrangement and the lens.

**What it is now:** a closed passport booklet lies on the walnut desk with its spine to the left and a short edge
toward the camera: navy leatherette with a visible pebbled grain, a double gold foil border with rounded corners, a
hinge crease along the spine, a gilt page block, three small gold lozenges as its only device. The identity card
lies flat on the cover and overhangs toward the camera; its gold chip is the sharp hero, right of centre. Super 35
sensor, 50 mm, f/5.6, 19.6 cm from the chip, 30 degrees up, 23 degrees from the left. No pen, no face, no hand, no
crest, no words, no violet.

**Stills (`out/`):** `look_test_v2.jpg` = frame 151, 1920x1080, 64 samples, JPEG q92: 313.4 s with `--threads 2`
while two other jobs ran. `crop_100pct_v2.png` (the chip at 100%), `preview_v2_f001/002/076/151/226/300.png`
(960x540, 16 samples, 23 to 27 s each), `previews_sheet_v2.jpg`, `beside_approved_v2.jpg` (the contract still,
v2, v1), `texture_v2_whole_half.png` and `texture_v2_foot.png` (the card's print without the fixed-pitch lines).

**Seam (previews):** frame 300 vs 1 = 0.83 of 255, frame 1 vs 2 = 0.87 (1 vs 151 = 17.5). **Blown reflections:**
no pixel reaches 225 in all three channels in any of the six previews; in the 1080p frame 3 pixels reach 225 and
none 240. The full 300 frames were not rendered.

**What changed from v1**
1. Arrangement and lens: the card no longer leans on the fore-edge with the cover as a blue blur behind it. The
   booklet is turned 85 degrees so its near left corner (spine end, gilt block, cover corner with the border) sits
   at about the chip's depth, and the cover runs away up the frame. 75 mm f/4 became 50 mm f/5.6 (both outside the
   first brief's 60-100 mm, f/2.8-f/4; the coordinator allowed it for this pass). Elevation 25 to 30 degrees.
2. The pen is out. On a 12 cm frame a 14 cm pen is either cut by the frame or a foreground blur.
3. The chip is 18% of the frame's width in the look test (v1: 19%) and all of it is sharp now. Its gold stays
   gold: the lamp's core is dimmer (0.07 W to 0.02 W) and warmer, as is the shade's glow.
4. The two fixed-pitch lines at the card's foot are gone (they looked like a machine-readable zone); a small line
   and a short entry of ordinary marks stand there. The angle-mark filler is gone with them.
5. The cover: grain twice as coarse and deeper so it shows, the lozenges 1.5 times larger, a pressed hinge crease
   7 mm from the spine, the spine a half-round wrap instead of a box.

**Unchanged:** the chip's geometry, the card's print and hologram, the 20 invented stroke marks (`GLYPH_SEEDS`),
the walnut, the render settings block, the loop's form (arc of +/-2.7 degrees, 1.6 cm push-in, the focus sliding
1.6 mm each way). See the v1 notes below for how those were made and checked.

**Beside the contract still:** it now holds its place: two rich objects, three golds (chip, foil border, gilt
edge), a clear subject. I think it is the better of my two versions and the first that answers "passport and
identity card close-up".

**What is still weak**
- The device on the cover is three soft dots near the top of the frame: legible as "a small gold mark", no more.
- The spine is seen as the booklet's left edge and its hinge crease, not as a rounded back: the camera is above it.
- "Passport" still rests on shape, colour, border and gilt edge, since no crest or word is allowed. A viewer could
  read "a small navy notebook". The card beside it does most of the work of saying "identity document".
- The gilt edge and the nearest stretch of border are a little in front of the focus plane and soft.
- Only a short stretch of the card's type is sharp, and the card runs out of the frame on the right; the hologram
  patch sits at or beyond the right edge of the frame, so I could not see its colour shift in these stills.
- At frames 76 and 226 the booklet's near corner comes within about 10% of the left edge of the frame.
- The chip's gold leans a little toward copper under the warmer core.
- The lower left is empty dark desk with the gilt edge's reflection.
- 313 s a 1080p frame under load: slower than v1 (258 s) and more than twice the approved clips.
- Motion is unseen: six stills only.

---

## The notes of v1 (the first look test)

**What it is:** an ID-1 card of printed polycarbonate leans with its far edge on a closed navy passport booklet on
the walnut desk of `contract-seal-desk`. The hero is the card's gold contact chip. Behind it, out of focus: the
passport's cover (leatherette, a double gold foil border, three tiny lozenges as its only device), its gilt page
edge, and the approved black-and-gold pen resting on the passport's corner. Super 35 sensor (24.89 mm), 75 mm,
f/4, 23 cm from the chip, 25 degrees above the desk. Warm key back left, cool window fill, small warm kicker. No
violet, no face, no hand, no crest, no words.

**Stills (`out/`):** `look_test.jpg` = frame 76, 1920x1080, 64 samples, JPEG q92, 257.9 s with `--threads 2` while
two other jobs ran. `crop_100pct.png` = the chip and the type beside it at 100%. `preview_f001/002/076/151/226/300.png`
(960x540, 16 samples, 22 to 23 s each), `previews_sheet.jpg`, `beside_approved.jpg` (contract, this, code),
`texture_200pct_fields.png` and `texture_200pct_foot.png` (the card's print at 200%).

**Loop:** nothing moves but the camera and its focus, keyed on every frame from ph = 2*pi*(f-1)/300: an arc of
+/-2.7 degrees around the chip, 1.6 cm of push-in, 1.6 degrees of height; the focus slides 1.6 mm each way across
the chip. Seam on the previews: frame 300 vs 1 = 0.67 of 255, frame 1 vs 2 = 0.68 (1 vs 151 = 13.6). The full 300
frames were not rendered: pace and the glint's travel are judged from five stills only.

**The chip:** real geometry, a height field of one vertex per pixel of `tex/chip.png` (630 x 570, 50 px/mm): a
12.6 x 11.4 mm module, two columns of contact pads, a centre pad joined to the top right one, two small pads at
the foot, grooves 0.19 mm wide and 55 microns deep, a slight crown and unevenness. Gold with a fine rolled grain
(stretched noise in roughness 0.08 to 0.19, a little anisotropy); the grooves show a dark carrier.

**The glint:** a 2.2 cm disc (the lamp's core) sits where the chip mirrors it into the lens at frame 37; the camera's
drift moves it over the pads (frame 76: lower pads; 151: upper centre; 226: centre pad). A dim 36 x 26 cm "shade"
behind it gives the gold something to mirror elsewhere. Both light only the card and chip (light linking).

**The card's print** (`tex/card.png`, 3424 x 2159 = 40 px/mm, drawn at twice that and scaled down): a pearl ground
(cool left, warm lower right), hairline waves, a woven teal band, an ochre rosette, a small rosette, a scalloped
border; a heading, eight label-and-entry fields, a number, two fixed-pitch lines at the foot, two lines of 0.36 mm
type along the edges; an empty frosted photo window. `tex/card_mask.png` carries the entries' relief (bump under
the laminate), the window's frost and the hologram (a rosette over the window's corner, waves top right, faint
waves over the whole laminate). The hologram is a second, half-metallic layer whose colour is a ramp (sky blue,
cyan, pale gold, amber) driven by the view direction, so it changes as the camera drifts.

**The marks that stand for type:** 20 invented stroke marks (thin round-capped strokes on a 3 x 3 anchor grid,
x-height, ascender, descender), drawn by `glyph_strokes(seed)`; the seeds are fixed in `GLYPH_SEEDS`. Picked from
160 candidates in three passes at 200% (`dev/glyph_candidates.py` draws the sheet and scores each against four
system fonts; the score was noisy and the choice was made by eye). Thrown out: everything that looked like or
came near a Latin letter or digit (an x under a bar, a u-like cup, a w, n- and h-like arches, a broken z, a
P-like flag, a square c, a k-like pair, a lambda-like hook). What is left reads as an unknown script. Not excluded:
resemblance to a sign of some other writing system; two marks contain an angle like "<" or ">", one looks like a
small arrow. The filler of the fixed-pitch lines is a plain angle mark, as the brief allowed.

**Found while making it**
- The lamp, placed in the mirror direction, veiled the whole card and desk: the key is now off that direction
  (back left, 49 degrees up) and only a small core is mirrored.
- The laminate at IOR 1.58 washed the print out at this angle: coat IOR is 1.42.
- The lamp's core and the key were mirrored in the pen's lacquer as a fat white streak in the top left corner:
  the pen is excluded from both and has its own smaller, dimmer lamp and a front card for its clip (satin gold).
- The gilt fore-edge faces the lens and mirrored a dark room: it has a dim warm card of its own.
- Closer than 23 cm the depth of field no longer holds the chip.
- No pixel reaches 240 in all channels in any of the six previews or the 1080p frame.

**Beside the approved clips:** in the same family as the contract still (low, close, one sharp gold thing, type
you cannot resolve, the pen). The chip is smaller in frame than the seal (19% of the width against 24%) and a
flatter object, so the gold has less relief to show.

**What is still weak**
- The passport reads as "a navy booklet with gilt edges", not unmistakably a passport: the cover fills the top of
  the frame out of focus and its grain is lost; the three lozenges are a faint smudge at the top.
- Only a band through the chip is tack sharp; its top edge and the pads' far corners are slightly soft at f/4.
- The chip turns pale (champagne) where the glint sits; it is not clipped, but the gold is richest at frame 226.
- The hologram is faint and near the right edge, out of focus; its change over the loop is small in the stills.
- The pen is cut by the top left corner and is mostly lacquer; its gold is a satin clip, not the rings.
- The lower third is out-of-focus card (the fixed-pitch lines as soft dots) and a dark strip of desk.
- The lighting uses light linking (four linked lights): more contrived than the contract scene's three lamps.
- 258 s a 1080p frame under load is about twice the approved clips; not measured on free cores.
- `tex/card.png` (about 9 s to draw) and the other textures are made again on every run.
