# sending-customer-file: notes (look test 2026-12-27)

**Shot.** 55 mm, f/5.2, 1 m away, lens 27 cm above the desk. Wider than the usual 75 mm so folder, screen and office fit together.
Sharp: the folder. Slightly soft: the laptop. Behind: desk phone, letter trays, benches, chairs, binders, blinds.

**Built.** Helpers and `Kit` from `shop-counter-tablet`, the laptop from `laptop-model-test` (lid now leans back, `LID = 72`).
The folder is one sheet of card (open cover, gusset, leaning cover with tab); the laptop is placed so its lid edge meets the
folder's top edge. No texture files.

**Screen.** One shader, three keyed values (slide, line, visible). `emission_sampling = 'FRONT'`: do not remove.

**Motion.** Two sends a loop, 114 frames each; the next folder shows within 8 frames. The sheet corner uses shape keys and lifts
about 5 cm, then about 4 cm. The sun bands come from a blind that is never seen; it moves 21 mm each way.

**Learned.** Stacked sheets need the same waviness and a growing curl, or a lower one pokes through the top one.

## Measured
- 144 s for the 1920x1080 frame at 64 samples, 4 threads (133 s on an earlier run).
- 640x360, 24 samples, frame 1 vs 301: mean 0.021 of 255, largest 6. No violet; background at most about 155 of 255.

## Still weak
- The leaning contact is hidden behind the folder's top left corner.
- The open cover fills the lower right and is plain.
- The far screens show soft streaks, not pages.
- Motion test (300 frames, 960x540, 16 samples): passed first time. Steps: mean 0.94, max 1.79, seam 1.24, no lone jumps, no violet, nothing
  blown. The progress line empties in one frame at 132 and 282, and no folder is on the screen for about a second in each half.
