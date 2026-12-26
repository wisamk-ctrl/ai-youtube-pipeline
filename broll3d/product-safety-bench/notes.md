# product-safety-bench: notes (motion test checked 2026-12-26)

**Shot.** 85 mm, f/5.6, 735 mm away, 24 degrees off the car's side, 9 degrees above. Hero: a painted wooden toy car held between a rubber-faced
stop and a screw clamp on a slotted steel plate, a force gauge above it with its brass tip on the roof. Right: the opened carton,
torn paper tape, crumpled packing paper, address label. Behind, soft: a bench lamp, boxed products, a kettle, a stacking toy.

**Built in geometry**, millimetres: single-wall board with a sine medium, cut thread, knurls, crumpled paper as creased facets. Drawn (tex/, written
again on every run): kraft, paper, label. The label holds rows of equal upright strokes. The dial has plain ticks only.

**Motion.** Two presses a loop, 5 s each: down 1.7 s, held 0.7 s, up 1.7 s, up at rest 0.8 s. The tip stops on the roof, the head goes on, the
plunger slides 7 mm into the gauge, the needle turns 208 degrees in proportion, the car settles 0.5 mm. Camera: closed ellipse, 1.9 degrees each way, 12 mm push.

**Do not switch persistent data on.** With it, the gauge was lit wrongly (dark dial) in still frames after the first one of a run: 1 vs 301 was 1.51.
Off, it is 0.038. It costs about 4 s a frame.

**Measured.** 161.2 s per 1080p frame. 960x540, 16 samples, 0..255: 1 vs 301 mean 0.038 (largest 15); 300 vs 1 = 0.90, steps over 298 to 303
0.89 to 0.91; steps over 29 to 34 (coming down, around contact) 1.77 to 1.91. Largest there-and-back change in a 60 px tile: 5.4, at the brass tip as it meets the roof
(its knurl moves there); 2.2 on the clamp's knob over the seam. Still: blown 0.03%, violet 0. 
**Motion test** (300 frames, 960x540, 16 samples): steps 1.23 on average (0.74 to 1.94), loop join 0.90, no lone jumps. The blurred kettle behind
twitches in a few frames; the strongest (frame 108) is gone at 64 samples.

**Still weak.** The knurl may sparkle at 16 samples. The dial's top edge touches the frame's top when the head is up. The lamp's bulb is a plain soft disc. Beech wheels
and kraft are warm too, so the brass is the brightest warm thing, not the only one. The car's 0.5 mm give is barely visible; the needle carries the story.
The tip mirrors the teal roof and turns slightly olive underneath. The stand has a cable but no visible motor.
