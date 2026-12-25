# log-lines-monitor: notes (2026-12-24; the founder approved the motion test)

**v2:** v1's invented letters read as mirrored Latin or runes and were rejected. The marks are now one plain upright
stroke per character cell, varied in height and width, as in `code-line-flagged`. Rows are 27% smaller, the title line is
gone, the focus sits on the gold row.

**What it is:** the upper left corner of a 15-inch rack console screen, 85 mm, f/4.5, 0.52 m away, 36 degrees off the
glass, 8 degrees below, 2.5 degrees of roll. Worn painted steel bezel, screws, a louvred case; a server rack 0.46 m
behind, soft, with four lights. Unlike `code-line-flagged`: bezel and case are in the picture, the lens is on the
other side, the text is a table (time, mark, level, source, message) under quiet column heads, and it scrolls.

**Loop:** a ring of 24 rows (`ROWS`) goes round once per loop in eight eased bursts (`BURSTS`: 1, 4, 1, 3, 6, 5, 1, 3 rows; at
most 0.21 row a frame, about 7 pixels at 1080p; 98 frames at rest). At most 23.9 rows fit in the frame, so no row is
seen twice, and some of the gold row is always in the frame: as it slides under the heads it comes in at the bottom,
where for a moment only a sliver shows. The margin is thin: after changing the camera, `ROWS`, `HEAD` or `BURSTS`, run
`--check` (loop differences, rows in view, frames without gold).

**Screen:** 1600x1200. The shader looks the log up once per panel pixel, then lays the red-green-blue stripes over it
(`GRID` 0.40). Cycles does not blur a moving texture, so five lookups across the shutter are averaged (`TAPS`).

**Letter check:** looked at the finished still at 200% round the gold row. No mark looks like a letter or digit there. A
hollow ring in the status column could be taken for an "o" and became a solid dot. Lone thin strokes are bars.

**Measured** (960x540, 16 samples, of 255): frame 301 vs 1 = 0.03 (inputs identical, render noise); 300 vs 1 = 1.82;
1 vs 2 = 1.75. Fast burst, 166 to 173: 11.5 to 11.7 a frame, level. 1080p at 64 samples: 163 s.

**Motion test** (all 300 frames, 960x540, 16 samples): steps mean 5.21, lowest 0.83 at rest, highest 11.79 in the fast burst; seam
1.82 beside steps of 1.6 to 1.7. No lone jumps, no violet, nothing blown. There-and-back change 0.66 on average, 2.0 in the
worst tile. The step rises and falls evenly through all eight bursts.

**Weak**
- Messages are soft, and in the far right their strokes merge into a grey run.
- Preview, fast burst: there-and-back change 1.8 of 255 (v1 1.4), most of it in the message column.
- The gold row is low or at the very edge of the frame from about 172 to 215; cut on frames 1 to 170 for the gold.
- The pixel stripes only soften the type; they do not show as a grid.
- Dust is one to three pixels wide and may twinkle in the 16-sample preview.
