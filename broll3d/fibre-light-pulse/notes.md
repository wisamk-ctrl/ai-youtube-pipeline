# fibre-light-pulse: notes (v1; motion test approved by the founder 2026-12-26)

**The cheat.** A real jacketed fibre shows nothing: the light stays in a core thinner than a hair, is usually infrared, and
crosses this distance in under a billionth of a second. The visible, slow, gold light is a picture of a request, not physics.
Do not run it under a line that says you can see the light.

**Shot.** 85 mm, f/9, 175 to 186 mm away, 31 degrees off the panel, 15 degrees above. Sharp: the plug, its boot, the end of the
lead. f/9, not f/2.8 to f/5.6: at this distance f/5.6 leaves only one or two millimetres sharp.

**Built in geometry** (mm): a single-fibre LC plug (4.5 square body, sprung latch, guard clip, crimp, slotted boot) in the nose of a
one-fibre transceiver with a wire bail; steel cages with sprung leaves, two rows at 16.25 pitch; rubber dust plugs; 3 mm lead.
No text or labels; four moulded grip ribs on the plug. All materials are procedural, no image files.

**The light.** Emission in the jacket's shader by distance along the lead: 2.6 mm soft front, 5.2 mm tail, brightest mid-width,
uneven where the yarn lies. In the boot it shows only through the slots. Two small hidden lamps ride with it for the spill.

**Motion** (all functions of the frame). Light: 1.13 mm a frame, constant; in the picture about frames 31 to 80 and 181 to 230.
The status light above the port answers at about 84 (5 frames up, 22 held, 14 down) and again at 234. About 50 calm frames follow each
answer. Camera: closed ellipse, 2.3 degrees each way, 11 mm push. At frames 1 and 301 no light is on the lead.

## Measured
- 156.6 s for the 1920x1080 frame at 64 samples, 4 threads. About 25 s for 960x540 at 32 samples.
- Frame 301 vs 1 (960x540, 32 samples, 0..255): mean 0.033, largest 21, 0.001% of pixels over 8. Camera and light values are identical.
- Still, frame 68: middle of the light about (218, 161, 89), brighter part (233, 181, 117): paler than #F2AC3E on top, where the
  warm key lands, and purer below. No violet; 0.03% of pixels have every channel over 180.

## Still weak
- The small blurred highlights along the top twitch a little at 16 samples; the worst (frame 267) is gone at 64.
- With the light outside the frame the picture is quiet: only the camera and the status light move.
- The status light is small and turns nearly white at its peak.
- The leads behind are very soft; their plugs read as shapes, not as named parts.
- The dust plugs at the right are simple blocks. The strokes printed on the lead are lost in the blur.
- The lead's front end is well out of focus, so the light enters as a soft patch and only sharpens near the boot.

## Motion test (300 frames, 960x540, 16 samples)
- First run: the grain of the whole picture shifted at frames 79 and 229 (step 1.04 against 0.62), because the lamp that rides
  with the light was hidden there. It now stays on at 1e-5 of its power. Do not hide it or set it to 0.
- After the fix: steps mean 0.80 (0.62 to 1.00), seam 0.84, no lone jumps, no violet.
