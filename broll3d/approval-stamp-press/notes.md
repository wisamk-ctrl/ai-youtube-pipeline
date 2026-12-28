# approval-stamp-press: notes (motion test passed 2026-12-28)

**What it is:** an old cast-iron lever seal press embosses a blind (inkless) round seal into a cream certificate. 85 mm, f/9, 53 cm away, focused on the seal.
One warm lamp low on the left rakes across the sheet; cool window fill. Gold once: the brass die ring.

**Unlike contract-seal-desk:** the machine is the hero, no pen, no signature, no gold foil; the seal is bare relief in the paper, on a steel bed that leans 15 degrees, with a room behind.

**Loop:** 1-34 the seal rests in view; 34-156 that sheet runs out to the left and a plain one comes in; 165-188 the lever falls and the ram presses; 200-230 it lifts;
238-274 the sheet moves on 58 mm; the new seal stands where the old one stood. Sheets one pitch (310 mm) apart do it, so no sheet ever turns plain again.
Two more sheets wait out of frame, because the steel mirrors them: without them frame 301 differed from frame 1 (largest difference 173 of 255; now 24).

**Mechanism:** the lever turns on a pivot 35 mm behind the ram and drives it through a slotted link pin; the return spring shortens; knurled wheels turn with the feed.

**Relief:** geometry, 0.13 mm grid, switched on by a shape key in the 3 frames in which the die covers it. The sheet stands 1.5 mm off the bed, goes flat under the die and springs back (20-frame cycle).

**Rebuild:** scene.py is the whole scene; `tex/certificate.png` is written again on every run.

**Measured:** 132 s a 1080p frame at 64 samples, 4 threads (145 s an earlier run). Frame 1 vs 301 at 640x360, 24 samples: mean 0.055, largest 24 (before a paint chip was removed; nothing else changed since).
The paper beside the seal is about 183 of 255.

**Still weak:** at rest the lever's handle is above the frame and comes in only for the press; the dark counter is hardly seen (the steel bed fills its place);
ledgers and ink pad are very soft; nothing visible drives the lever.

**Motion test (960x540, 16 samples, 300 frames):** passed. Average step 1.94, seam 0.57, no lone jumps, no violet. The largest step (8.98, frame 188) is the die landing and stopping.
Close-ups of the moving text rows, the fine border, the new seal and the soft background show no crawl or flicker.
