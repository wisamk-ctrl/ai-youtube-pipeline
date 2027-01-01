# ai-model-lattice: notes (look test, 2027-01-01)

**Shot.** 80 mm, f/8, about 410 mm from the gold joint, just above the bench. The sphere is 172 mm across, cut by the top and left of the
frame; its right and lower outline, the clamp, the turntable and the motor base stay in view. Behind: a reel of copper wire, feed wires,
a dusk window.

**Built in geometry** (mm). Three nested layers of 34, 15 and 7 joints. Bars bent to the sphere (2.5 steel, 2.1 copper, 1.7 steel), some left
out so that it is a network and not a dome; copper links between layers; a core on a hollow spindle that carries the feed wires. Joint: turned
drum, sleeves with clamp screws, uneven solder, screw collar. Bulb: a closed glass shell, glass stem, two supports, a coiled filament. Cotton-covered
wire tied to about half the outer bars with copper binding.

**Motion.** Three waves a loop, inner layer to outer, 27 frames a layer. Warm-up 18 frames, cooling 42, never below 0.16 of full heat; cooler is
more orange. The sphere turns 3.2 degrees each way; the camera runs a closed ellipse. Turn and camera are keyed for frames -4 to 307; lamp levels
are set from the frame number just before each render.

**Measured.**
- 172.9 s for 1920x1080, 64 samples, 4 threads.
- Frame 301 vs 1 (960x540, 16 samples, 0..255): mean 0.041, largest 46, 0.007% of pixels over 8.
- Frame 142 alone vs rendered from 140: difference 0.
- Neighbouring frames at 1920x1080, 64 samples, three crops (four or five frames each): no moire or twinkle seen. There-and-back change 0.7 to 1.2
  on average, worst 40 px tile 5.7.

**Lessons.** A glint on a far, blurred bulb broke into moving grains after denoising: direct light is clamped at 8 and the glass of the
inner and far bulbs is rougher (0.14). Glass inner and outer walls must be one closed mesh, or the bulb acts as a solid lens.

**Still weak.** The top of the sphere is out of frame; blurred bulb cores reach about 220 of 255; only the gold joint and its neighbours
are truly sharp; the window and bench are plain.

**After the first motion test.** The step into frames 190, 278 and 300 was about 1.5 times its neighbours (at 64 and at 256 samples too): the light
tree was regrouped as the lamps changed. Tried: lamp levels in the lamp shader (the three steps went, a smaller one came at 299, from the turning);
no light tree with direct clamp 8 (no step, but flat metal); no light tree with direct clamp 400 (no step at 188-191, look kept): used. 132 s per
1920x1080 frame instead of 173 s. The lines above on time and on the clamp describe the version before this.

**Second motion test (light tree off, direct clamp 400): passes.** Mean 1.72, max 2.05 at 202, seam 1.92, no lone jumps; 190, 278 and 300 are level with their neighbours.
In the 16-sample preview small window glints on blurred bulbs blink (165 to 166, 256 to 258). At 2560x1440 and 64 samples they are lit in every frame (162 to 170, 255 to 260).
