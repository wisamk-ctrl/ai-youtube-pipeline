# card-payment-terminal: notes (2026-12-25; the founder approved the motion test)

`tex/` is drawn again on every run.

**v2 changes.** Camera, layout and light as in v1.
- Lights: 3 mm round lenses sunk in the ledge, duller; dark smoked plastic when unlit (were green pills).
- Card: one short line of thin strokes and dots, uneven groups and heights, barely raised (was four groups of four: a number made of ones).
- Screen: a straight cross-fade both ways, never blank. Header and foot are the same in both pictures; amount and card sign stand clear of the tick.
- Left side: a battery-door hairline and one sunk screw.

**Shot.** 85 mm, f/5.6, 575 mm from the aim point, 26 degrees to the left of the terminal, 8 degrees above it. Sharp: the
card's chip and the left of the card. In front: screen and keys. Behind: receipt, a small paper bag, shelves, two lamps, a window.

**Why the card stands.** The terminal is invented: its reader is a face sloping at 61 degrees behind the screen. The card's
lower edge stands in a gutter and its back lies on that face, so nothing floats. It overhangs the left side by 11 mm.

**Marks.** Upright strokes and dots only, on card, keys, screen and receipt. The screen also has a card sign and a tick.

**Light.** Warm key from behind on the right, cool fill from the left. One small lamp lights the chip alone, one the
counter and lead alone (light linking).

**Motion.** Camera: closed ellipse, 2.2 degrees each way, 16 mm push. Lights: on one by one from frame 78 to 132, out together 205 to 231.
Screen: amount cross-fades to the tick (135 to 143) and back (246 to 254). At 26 and 32 frames the three signs stood
side by side for almost a second and the screen looked crowded. Receipt is still.

## Measured
- v2: 134.5 s (v1: 130.5 to 133.6 s) for the 1920x1080 frame at 64 samples, 4 threads; about 10 s a 960x540 preview.
- v1, frames 296 to 302 at preview quality: steps 0.66 to 0.68, no jump at the seam; there-and-back change 0.09 on average, 1.0 in the worst tile (the chip).
- Frame 301 vs 1 (960x540, 24 samples, 0..255): mean 0.023, largest 11 (v2); camera, lights and screen values are identical.
- v1, six frames across the loop: no violet; at most 0.16% of a frame over 180; brightest part of the chip 143 (frame 51) to 196 (frame 251).
- Motion test (all 300 frames, 960x540, 16 samples): steps mean 0.53 (0.33 to 0.71), seam 0.68, no jumps, nothing blown, no violet;
  there-and-back change 0.09 on average, 0.85 in the worst tile.

## Still weak
- Real terminals read a card held near the screen; few have a face to stand it on.
- The lights are now small: at 640 px wide their steps are easy to miss, and the screen carries the payment.
- Halfway through a fade all three signs show at half strength for a few frames.
- The bag and shelves are very soft: they read as a shop, not as named goods.
- The terminal's left side is a large plain surface, broken only by sound slots, a door line, a screw and the parting line.
- The receipt is already printed before the payment goes through.
