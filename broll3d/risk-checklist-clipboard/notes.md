# risk-checklist-clipboard: notes (motion test passed 2026-12-28)
A worn hardboard clipboard leans at 24 degrees on four bound, tabbed reports. 85 mm, f/9, 985 mm away, 10.5 degrees above the desk. Still: frame 85.
`tex/` is written again on every run.

**Built:** pressed steel lever with a rolled thumb end, coil spring on a hinge rod in its slot, riveted base plate, brass roller on the paper; six sheets
(212 x 279 mm); a steel clutch pencil on the reports; an archive rack with boxes behind. **Drawn:** the form (strokes and dots at one height, weight and pitch) and
eight pen ticks, each a different curve; the ninth box is the first empty one.

**Motion** (all functions of the frame number): a draught lifts the lower right corner of the top three sheets (frames 24 to 156, 60 mm at most), then a weaker one
(176 to 268, about 37 mm). The sheets bend round one straight line, so lengths in the paper stay true. The lower sheets follow 2 and 4 frames later and lift less;
computed over all frames, none passes through another. Flutter: 20 frames a cycle. Fastest point 2.6 mm a frame (about 12 px at 1080p). Camera: one closed ellipse.

**Checked:** frame 1 vs 301 at 640x360, 24 samples: mean 0.029 of 255, largest 7. Clip and form at 1080p, 64 samples, frames 135 to 137 (light slightly different from the final):
there-and-back change 0.06 on average, 0.8 in the worst tile (the spring). No violet. 2.6% of the still is over 180 (99.9th percentile 197).

**Weak**
- 169 s a 1080p frame, over the 150 s aim.
- Nothing but the camera moves in frames 1 to 24, 156 to 176 and 268 to 300.
- The clip is slightly soft, and its cool reflections are a little cloudy.
- The right side of the desk is plain. The two reports there are dark and simple.
- The board's lower left corner is outside the frame. The lamp is never seen, only its light.
- The brass roller is small, and yellow rather than bright.

**Motion test (960x540, 16 samples, 300 frames):** passed. Average step 0.60, largest 0.88, seam 0.46, no lone jumps, no violet, shimmer 0.07. The same frame is identical from two different batch starts.
