# pitch-room-panel: notes (look test, 2026-12-27)

**Built.** The judges' table runs away to the right; the near microphone is about 0.7 m from the lens (40 mm, f/8): the place is
the subject, a longer lens lost either the table or the stage. Its grille is real woven wire. All microphones share
one set of meshes; only the near one has the brass ring. Sheets, cards and slides are drawn in the script.

**Light.** One real spotlight on the floor mark; its beam is a cone that glows by viewing angle (no volume, no noise). A warm lamp
for the table, dusk from the left, a low house light on the curtain, one small lamp on the stand. The projection does not light
the room (`emission_sampling` NONE, no diffuse rays); a steady area lamp stands in for it, so a slide change cannot jump the room.

**Motion.** Line draws (frames 8-96), next slide (146-154), its line (156-236), first slide back (292-300). Sheet corner lifts at
about 62 and, less, 212. Spotlight breathes about 24% and shifts in colour, never near nil. Haze and 46 faint motes drift, water trembles,
the camera makes one ellipse.

**Learned.** A post with shelves read as a side table: a stand needs a front panel. A roof line with even steps outside
the window read as a castle wall. A diagonal tape cross, seen this flat, became a bow tie: turn it upright.

**Second round (background only).** Lines on the slides are a third as thick with square ends. At f/5 the blur made any thin
line fat again, so the lens is stopped down to f/8. The spotlight hangs just above the frame, so its cone visibly narrows upward.
The screen is smaller and higher, clear of the second microphone. The prototype is an open frame with a bare board, a heat sink and wires.

**Grille, frames 1-12 (fastest drift), 960x540.** No moire bands. At 16 samples single wires sparkle from frame to frame
(softened brightness steps 4.6 of 255 on average, 29 at worst); at 64 samples it is calmer (2.8 and 15). Judge the grille at 64 samples.

**To check in the motion test.** The water's reflections for sparkle at 16 samples, the 8-frame slide changes.

**Motion test** (300 frames, 960x540, 16 samples): passed on the second try. In the first, the near glass flickered: ripples 0.42 mm high with cycles
of 10 and 7 frames broke the window's reflection into rings that changed on every frame. Now 0.035 mm, with cycles of 33 and 23 frames. Steps: mean 0.92,
max 1.11, seam 0.93, no jumps, no violet, 0.01% blown. The microphone's mesh holds steady.
