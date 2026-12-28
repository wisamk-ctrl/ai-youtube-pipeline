# data-centre-cooling-fans: notes (motion test passed 2026-12-28)

**Shot.** On top of the air-cooled chillers of an invented data centre, blue hour. 28 mm, f/2.2, 0.8 m above the hero fan's guard: a longer lens at an
angle steep enough to show the blades loses the sky. Hero: 0.9 m fan, wire guard (two shallow dents), motor hung from the guard with its cable, five swept
blades, dusty cowl. Behind: 54 more fans on four machines, finned coils, clad pipes with gate valves, plant room, one bulkhead lamp. Gold: brass ball valve.
Unlike `data-centre-exterior-night`: roof not yard, dry not wet, dusk sky not night, fans face up, no vapour.

**Motion.** Hero 10 turns a loop: 12 degrees a frame against a blade spacing of 72 (one sixth). Others 7 to 11 turns (8.4 to 13.2 degrees), random phase.
Cycles motion blur, shutter 0.5. (A red cloth strip on the guard was tried and removed: it read as a loose wire.)
Camera: ellipse 4.5 cm, push 5 cm. No light changes.

**Measured.** 154 s at 1920x1080, 64 samples. Motion blur cost: none measurable (1280x720: 32 s with, 35 s without).
960x540, 16 samples: frame 1 vs 301 = 0.15 mean of 255; neighbouring frames 5.5 to 5.8.
Frames 100..107: the hero measures 9 to 11.5 degrees forward every frame, the fan behind it 8 to 10. No moire on guard, blades or fins.
1080p, 64 samples, three neighbouring frames of the hero (before the last small changes to light): clean.

**Weak.** The far fans are too soft and dim to measure their turning; it shows only faintly.
The sky's brightest corner is about 180. The key light on the hero comes from out of frame, not from the visible lamp. The hills are plain.

**Motion test (960x540, 16 samples, 300 frames):** passed. Average step 5.75, largest 6.36, seam 5.98, no lone jumps, no violet. The blades turn steadily forward: every sixth frame repeats their pattern, so tile checks flag each passing blade. Outside the fans the there-and-back change stays under 1.6 of 255, fins included. The same frame is identical from two different batch starts.
