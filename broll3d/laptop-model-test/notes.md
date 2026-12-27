# laptop-model-test: notes (look test 2026-12-27)

**Built.** A grey laptop seen low from the front left, 76 mm at f/6.7, on dark desk linoleum. Squared notebook with pencil
sketches, brass mechanical pencil (the knurl is real geometry), stoneware mug, braided charger cable, enamelled lamp with a
frosted bulb, books and a plant on the sill, offices over the road at blue hour. No texture files.

**Screen.** Maps are painted once: what is always there, what arrives, and when each part arrives. One clock value drives
them, so there are no per-frame images. Left block = expected (always lit, so no frame is empty), right block = actual.
`emission_sampling = 'FRONT'`; do not remove it.

**Loop.** Cells and line arrive on frames 4 to 286, hold, clear on 292 to 300. The clock jumps back only while the clear value is 0
(frames 300 and 1), so motion blur cannot catch a ghost. The keys are linear for the same reason.

**Light.** A point light in the shade lights the notebook and mug. The lid would shade the keys, so `lamp_reach` (same colour,
same side) carries the lamp's light to them. One small card is linked to the pencil only.

**Learned.** From higher up the laptop read as a product shot; lower and closer fixed it. Glass colours varied per channel gave
violet windows: vary one factor for all three.

**Motion test, 2026-12-27.** 300 frames at 960x540, 16 samples: mean step 0.37 of 255, last to first frame 0.29, no lone jump, no violet.
