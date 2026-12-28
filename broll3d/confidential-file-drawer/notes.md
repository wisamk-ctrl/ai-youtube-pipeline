# confidential-file-drawer: notes (motion test passed 2026-12-28)
Top drawer of an enamelled steel cabinet, 34 folders, about 1.3 m from an 80 mm lens at f/7.1. Still: frame 142.

**Motion** (all functions of the frame number): drawer rolls out 20 cm (frames 9 to 129), rests, rolls back (159 to 279), rests; quintic
ease at both ends. Camera follows 60% of it, so folders cross the frame at about 2.6 px a frame, plus one small ellipse. Each folder is a
damped swing driven by the drawer's acceleration, 1.55 frames later than the one in front; swing 6.7 to 11.3 degrees in all, exaggerated
against real physics. A folder's top always stays behind the one in front (kept in `leans`). The slide's stops knock the hanging key: at
most 8.8 degrees at 2.4 swings a second. 46 dust motes on closed paths.

**Checked:** neighbouring 1080p, 64-sample crops of the folders while rolling (54-57 at the first, faster timing; 66-69 at this timing): no moire by eye.
Labels: plain strokes and dots, about 100 of 255; tabs under about 125; paper about 170 at most.

**Weak**
- 153 s a 1080p frame, just over the 150 s aim.
- The window and the lamp are partly cut off by the top edge while the drawer is in (about frames 250 to 50).
- The dog-eared corners are hard to recognise from the side; one tip may touch the folder in front.
- The folders' lean and the key's swing are larger than a drawer this slow would cause.
- Dust is very faint. The tied stack is out of focus, so "stack of paper documents" rests mostly on the drawer itself.

Not run: the full motion test. Frame 1 vs 301 at 640x360, 24 samples: mean 0.052 of 255, largest 24.

**Motion test (960x540, 16 samples, 300 frames):** passed. Average step 3.87, largest 6.79 while the drawer rolls, seam 1.70, no lone jumps, no violet. Close-ups of the paper edges, the string, the key and the tab row show no shimmer. That test stored positions only for the frames of each batch; the scene now stores the whole loop, which changes a frame by 0.04 of 255 on average.
