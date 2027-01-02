# layered-hardware-stack

A compute module opened up on an assembly fixture, seen low at its near corner. Bottom to top: machined cooling plate with copper tubes and hoses; black power board (copper bars, chokes, cans); green board with four large processors; slate board with ten upright memory modules; worn steel top frame.

- **What holds it:** four guide rods through flanged bushes; springs between the layers; stop collars on the rods above the frame.
- **What moves:** two lead screws (three-start, 18 mm a turn) pull the top frame down 49 mm and let it up again. The springs share the travel: 8, 13, 15 and 13 mm. Cosine ease, 12 frames of rest at each end. The gold blades and guide pins enter their socket; the six wires bulge. The camera glides and sinks 27 mm with the frame.
- **Speeds:** at most 0.56 mm a frame, 11.2 degrees of screw a frame, thread crest 0.09 of its pitch a frame. `spin()` is derived from the drop, so the thread always moves with its nut.
- **Clearances:** `--loop-only` prints them; every spring stays longer than its solid length.
- **Heights** of the layers are `Z1`..`Z4`, travel is `DROP`. `tex/*.png` is drawn by the script on every run.
- Rows of capacitors are in short groups on purpose: long rows were busy. Keep `adaptive_threshold` at 0.085: 0.055 took 220 s a frame.

**Motion test: passes.** Step between frames: mean 2.34, max 3.43 at 81, seam 1.15 (0..255). Blown 0.01% at most, no violet, no lone jumps, no tile
jumps. The busiest tile is the turning clamp screw. Screw, springs, cables and contacts are clean in neighbouring frames.
Weak: the processors are dark for about 3 s while the stack is closed; no motor is in view; the front rod collar is cut by the top edge when open.
