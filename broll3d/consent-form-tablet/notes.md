# consent-form-tablet: notes (2026-12-22; the founder approved the still and its motion test)

`tex/form.png` (0.7 MB) is made again on every run and is not committed; `out/` named below was on the machine
that made the look test.

**Motion test (all 300 frames, 960x540, 16 samples):** frame-to-frame difference 0.68 to 1.15 of 255 (mean 0.92)
with no spike; frame 300 to frame 1 = 1.01. At most 0.014% of a frame is near white. The pen's cap leaves the frame
at the far point of the camera's swing; its gold ring stays in.

**What it is:** an 11-inch tablet lying on the lacquered walnut desk of `contract-seal-desk`, showing a consent form
in a light theme: a heading, two short paragraphs, four ticked checkbox rows, a signature field with an ink flourish,
two controls. The last row is the one gold accent (a pale gold band, a gold box with a white tick). The approved
black-and-gold pen lies on the glass across the right end of the signature field. 90 mm at f/4, 0.43 m away, 30
degrees above the glass, from over the tablet's bottom left corner; only the lower two thirds of the tablet is seen.

**Focus:** the tablet is turned 20 degrees, so the plane of focus draws a slanted line on the glass. It is pinned
to the gold checkbox and crosses the signature further right and the pen at its gold ring: three sharp things on
one line, everything above and below soft. As the camera swings, that line sweeps about 4 cm along the signature;
that is the focus slide.

**The type** (`tex/form.png`, 2624x3712, 16 px a millimetre, drawn at three times that with PIL and reduced with
Lanczos): an invented alphabet of 16 stroke glyphs (stems, arches, loops, bars, dots; two ascender and two descender
forms; five of them enlarged as capitals), set in words of 1 to 10 glyphs with full stops and commas. Stroke 0.13 of
the x-height. Checked `tex/specimen.png` and a 200% crop of the gold row (`out/texture_200pct.png`): it reads as a
small sans in an unknown script; no Latin letter or digit is formed. Two honest caveats: the full stop, the comma
and the tick are real marks, and some glyphs resemble shapes from other scripts (the loop on a stem is close to an
archaic Greek koppa, the angular ones are a little Hangul-like). In the sharp zone the x-height of the row labels
is about 15 px at 1920x1080 (`out/crop_100pct.png`).

**Glass:** one surface: the picture as emission (1.25 for white, dimming to 72% at grazing) under polished glass
(IOR 1.5) with smear patches in the roughness and sparse dust. It mirrors the pen, a small warm lamp shade 1.2 m
behind the tablet (the warm glow near the top of the frame, far out of focus) and the cool window panes.

**Loop:** nothing on the screen moves (a caret in a signature pad would not be real, and a tick drawing itself
cannot return to unticked without a pop). The camera runs a closed ellipse (6 cm of lateral drift, 4.5 cm push-in,
1.2 cm of height); the key lamp breathes 3%, twice. All keyed per frame from ph = 2*pi*(f-1)/300.
Seam on 960x540 previews at 16 samples: frame 300 vs 1 = 1.01 of 255, frame 1 vs 2 = 1.05 (1 vs 76 = 21.5).

**Measured (`--threads 2`, two other render jobs on the machine):** 239.4 s for 1920x1080 at 64 samples (frame
226, `out/look_test.jpg`); 22 to 31 s for a 960x540 preview. Pixels at 250 or more in all channels: 0.007% to
0.012% of each of the five previews (glints on the pen's gold), so no reflection is blown.

**Found while making it**
- A lamp higher above the desk shows LOWER in the glass. At 0.665 m its glow sat on the checkboxes and turned the
  navy boxes brown; at 0.505 m it stays above the gold row through the whole loop.
- Focusing on the midpoint between the gold box and the signature left the box soft whenever the camera swung
  left (the line turns with the camera). Pinning the plane to the box fixed it.
- A pen lying along the bottom edge is 4 cm nearer than the focus and only a blur. Laid diagonally it crosses the
  plane of focus, and its ring and clip are sharp.

**Beside the approved clips (`out/beside_approved.jpg`):** it holds as footage: the depth of field, the pen's
reflection in the glass and the lamp glow do the work, and the type reads as type you cannot quite resolve, like the
contract page. It is the highest-key of the three (most of the frame is a white screen).

**What is still weak**
- Only the first two words of the gold row's label are tack sharp; the row's right half and the three rows above
  are soft. That is f/4 at this magnification.
- The gold is a UI colour on a screen, not a gold object: quieter than the contract's seal. The pen carries the
  real gold.
- The pen covers the right end of the signature field and most of the dark confirm control.
- The tablet's left side edge is a pale warm band in the bottom left corner, out of focus.
- The smears and dust on the glass are in the shader but I cannot point to them in the stills.
- The background is never seen directly, only as reflections.
- The lamp's reflection is a soft glow, not a shape: a viewer may read it as glare rather than as a lamp.
- At frame 151 (closest) the pen's cap leaves the frame at the top right and the gold band starts about 7% in from
  the left edge, inside the outer 8% (the box itself is further in).
- Motion is untested: frames 1, 2, 76, 151, 226, 300 as previews and one 1080p frame. No strip was rendered.
- `tex/form.png` (0.7 MB) is made again on every run.
