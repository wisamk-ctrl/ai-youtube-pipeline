# parcel-delivery-phone: notes (2026-12-23; the founder approved the motion test)

`tex/` (17 MB) is made again on every run and is not committed; `dev/` and `out/` named below were on the machine that
made the look tests.

**Motion test (all 300 frames, 960x540, 16 samples, 4 cores for most of it):** frame-to-frame difference 0.38 to 0.59 of
255 (mean 0.50); frame 300 to frame 1 = 0.50; no lone jump in the frame or in any 60-pixel tile; nothing near white.
The dot travels for about 7 s, fades at the destination by frame 240 and a new one sets off from about 250.

v1 (`dev/scene_v1.py`, `out/look_test.jpg`, `out/strip_v1.mp4`) kept the whole width of the phone in frame with a sharp,
bright, coloured map: a mockup. v2 keeps the parcel, its light and the window shadow, and changes the phone.

- **Framing:** 90 mm from 30 cm (was 38). The phone leaves by the right and bottom edges. Share of its width in frame:
  53 to 65% along its top row, 36 to 48% 30 mm down, 18 to 31% 50 mm down. The top row is over 60% near the loop's ends.
  The dot's centre stays at 79 to 90% of the width and 45 to 70% of the height.
- **Focus:** f/3.2 (was 4.5), the phone at 53 degrees (was 74), standing on a flat mailer below the frame. The dent was
  moved 11 mm along the edge and the route runs along a line of nearly equal depth, so dent and dot are within 4 mm and
  2.5 mm of the focal plane over the loop; the map softens away from the dot.
- **Screen:** no park, river, callout or status text; a few faint footprints; warm-grey streets, darker ground, emission
  0.62 (was 0.78). A mirrored two-pane window lies across the upper right of the glass; smears show only inside it.
- **Phone body:** darker metal, no antenna band.
- **Cost:** Cycles' light tree off: 26% less CPU time on the same frame (640x360, 64 samples: 70.6 s to 52.4 s), mean error
  against a 400-sample reference 0.92 instead of 0.71 of 255, no difference I could see. Linear instead of cubic lookup on
  the board textures: about 5%. Fewer bounces and no mesh-light sampling saved nothing, so they were left alone.

## v2 measured (machine shared, --threads 2)
- 245.4 s for the 1920x1080 frame at 64 samples (v1: 291.8 s). 18 to 23 s a 960x540 preview at 16 samples.
- Seam, 960x540: frame 300 vs 1 = 0.498, frame 1 vs 2 = 0.510. During the dot's fade, frame 225 vs 226 = 0.518.
- Screen image: frame 301 identical to frame 1; largest step over frames 190 to 301 is 0.134.
- Frame 226 as the 2nd frame of a process is pixel-identical to frame 226 alone.
- No pixel near white in any of the 7 previews looked at (1, 76, 151, 205, 226, 250, 300).

## v2: still weak
- The dot sits at the right of the frame, 80 to 90% across; the middle is plain kraft.
- The route is short (about 25 mm of glass), so the dot moves slowly.
- Streets near the dot are still crisp vector lines; there is no pixel structure in the display.
- Two parallel streets beside the route sit close together and look like a double line.
- Label and tape are softer than in v1; the bars still read as a label.
- The desk is not recognisable. The mirrored window is a card placed close to the glass, a cheat.
- No motion strip of v2 was rendered. The full loop has not been watched.

---
(v1 notes follow)

# parcel-delivery-phone: notes (look test, 2026-12-23)

**Shot.** A full-overlap carton, 230 x 180 x 151 mm. Its outer flap ends at the front edge, so the cut board faces the
lens. 90 mm at f/4.5, 38 cm away, 8.5 degrees above, 38 degrees off the face. Focus on the middle of the route; the tape,
label and near corner go soft in front, a window and a lamp are soft behind. The phone leans on the box; its lower half
is below the frame.

**Built in geometry:** two liners and a sine-wave medium (6.6 mm pitch, 3.2 mm board) with a ragged cut; a knock on the
top edge that bends the flap, the wave and the panel together; a crushed near corner; tape folded over the flap's end
with a serrated tear. **Generated images:** kraft fibres, specks and washboarding, tape, label, map.

**Light.** Small warm key low from the left through a window-frame gobo (the diagonal shadow on the label), cool fill from
above, a warm rim, and a mirrored window that puts a faint soft veil on the right of the glass.

**Motion.** The gold dot leaves its start at frame 262, arrives at 198, rests with a slightly larger halo, fades out
220 to 240, and a new dot fades in at the start 242 to 260. Camera: closed ellipse, 2.4 degrees of arc each way, 3 cm push.

## Measured (machine shared with another render, --threads 2)
- 291.8 s for the 1920x1080 frame at 64 samples (an earlier version of the scene: 247.9 s). Not measured on 4 free cores.
- 20 to 28 s a 960x540 preview frame at 16 samples.
- Seam, 960x540, mean absolute difference on 0..255: frame 300 vs 1 = 0.654, frame 1 vs 2 = 0.667.
- Strip, frames 218 to 247: steps 0.421 to 0.480, no jump.
- Screen image alone, all 300 frames: frame 301 is identical to frame 1; largest step 0.157, mean 0.098.
- Frame 226 rendered 9th in a process is pixel-identical to frame 226 rendered alone (the update_tag() fix holds).
- Near-white pixels in stills 1, 76, 151, 226, 300: at most 0.027%.

## Still weak
- The phone's whole width is in frame and the map is a clean, flat graphic: the part closest to a mockup.
- The tape is only sharp at its right edge; its sheen and reinforcing yarns hardly show.
- The crushed near corner is out of frame or fully blurred. The visible damage is the second dent.
- The desk is hardly visible: a brown blur behind the box. No walnut grain is seen.
- The glass veil is so soft that the screen looks a little matte.
- The board's cut edge is clean; real board shows more torn fibre.
- Single marks on the callout recall H, l, n or a Cyrillic letter, as in the approved chat clip. No word reads.
- The bars were drawn to encode nothing; no scanner was tried on them.
- Only the strip (30 frames), 6 other previews and one final frame were rendered with the final scene. The full
  loop has not been watched.
