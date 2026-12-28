# server-service-cart: notes (motion test passed 2026-12-28)

`tex/scratch.png` is written again on every run.

**Shot.** 85 mm, f/7.1, 930 mm away, 31 degrees off the server's front, 12 degrees above. A server drawn out of its rack, lid off, front corner
near the lens: five 60 mm fan modules in zinc-plated sheet steel, side wall with slide rail, heat sinks, memory, ribbon and braided cables.
On the steel cart: a test meter on its leg, a dish of screws, a screwdriver, a folded cloth. Behind, soft: the rack and its dark slot, a side aisle.

**Gold once.** The brass earth terminal on the front corner; the black clip grips its neck. The red clip grips a steel power stud.

**Motion.** Fans: 9 whole turns a loop, 10.8 degrees a frame against a blade pitch of 51.4. Trace: scrolls left; every 5 s it jumps, rings and
settles. Leads: sway up to about 3 mm (13 and 16 swings a loop). Ten status lights: 35 to 100%, never dark. Camera: closed ellipse, 1.9 degrees each way, 26 mm push.
All changing glow has emission_sampling NONE. Leads and trace are meshes rewritten each frame, so persistent data is off.

**Measured.** 163.1 s for the 1080p frame, 64 samples. 960x540, 16 samples, 0..255: 1 vs 301 mean 0.127 (largest 36, 0.04% of pixels over 8);
300 vs 1 = 2.66, steps over 298 to 302: 2.64 to 2.66. Still: 0.08% blown, violet 0.

**Still weak.** The meter stands on the cart, not on the server's edge: there it hid the inside. The memory sticks are low and soft, mostly top edges.
The aisle reads as blue-grey depth, not as a clear corridor. The red lead is the strongest colour after the brass. The lit fan blade in each fan may
flicker as blades pass. The dial's plain strokes have no scale. The cloth is cut by the frame.

**Motion test (960x540, 16 samples, 300 frames).** Steps mean 2.64, largest 2.86, seam 2.67, no lone jumps, violet 0. The fans read as turning, no strobing;
a lit blade passes about 6 times a second. A soft reflection top right changes shape a little from frame to frame at 16 samples.
