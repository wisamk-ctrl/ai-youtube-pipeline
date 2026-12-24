# wafer-inspection-light: notes (2026-12-24; the founder approved the motion test)

`tex/` is written again on every run and is not committed; `dev/` and `out/` were on the machine that made the look test.

**Motion test (all 300 frames, 960x540, 16 samples, 4 threads):** frame-to-frame difference 0.56 to 1.09 of 255 (mean
0.77); frame 300 to frame 1 = 0.61; no lone jump in the frame or in any 60-pixel tile; nothing near white; no violet
pixel in any frame. There-and-back change (shimmer) is faint: at most 0.62 in a tile, on the dies at the near edge.
 `out/look_test.jpg` is frame 104.

**Shot.** 90 mm, f/5.6, 0.24 m from the notch of a 300 mm wafer, 60 mm above it (about 14.6 degrees), 3 degrees of roll.
Sharp: the notch, its gold pin and the first row of dies. The die grid recedes to the far rim; the room is blur only.

**Built in geometry:** wafer 300 x 0.775 mm, rounded rim, 1 mm V notch; graphite-grey silicon-carbide robot blade,
two PEEK pads, sliding steel carriage with two black hex screws, a 3 mm pin with a titanium-nitride (gold) coat.
**Drawn:** a 13 x 16.5 mm processor die (memory macros, logic, interfaces, coils), a drop-in test die used for a few hashed
positions, scribe lanes with test pads, a 2.2 mm edge exclusion that cuts the outer dies. No letters or digits.

**Film colours.** Not a wave simulation. The colour is a ring of steel, teal, green and straw, closed through grey, so no
input can give violet. Its position comes from the block, exposure field, a slow bullseye, the view angle and the
arrival angle of the line's light. The glow beside the line and its mirror image are computed in the shader; a real
narrow area light on the same path lights the pin, rim and blade.

**Loop.** The line crosses once at constant speed (0.6 mm a frame), dark for the first and last 7% while it jumps back.
The camera makes a closed drift: 1.8 degrees each way, 10 mm push. Everything is keyed from the frame number.

**Measured**
- 1920x1080, 64 samples, 4 threads: 117.3 and 116.4 s (frame 104). 960x540, 16 samples: about 9.5 s.
- Frame 301 vs 1 (960x540, 0..255): mean 0.028, max 7 in 28 pixels. First version was 0.118: the keys ended at the loop's
  ends and the curves differed there; they now run past both ends. Frame 1 rendered twice is identical.
- 300 vs 1 = 0.606; 1 vs 2 = 0.597. Frame 101 alone and second in a run: identical.
- Violet (hue 245 to 335, saturation and value over 0.10): 0 pixels in the still and in frames 1, 51, 101, 151, 201, 251.
- Near-white: none.

**Still weak**
- The room is only soft panels; nothing says "cleanroom" by itself.
- The blade is a plain grey surface; the screw heads and carriage are soft.
- The pin hides most of the notch.
- From about frame 200 the line is in the blurred far part and the sharp dies are quiet.
- The pale amber window at the upper left is a second warm tone, and straw shows in the films.
- The fine die lines have not been checked for shimmer: only single frames were rendered, not the motion test.
