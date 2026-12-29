# call-centre-headset, look test v2 (v1 is kept in v1/)
- **Shot:** 85 mm, f/13, lens 7 cm above the desk, about 60 cm from the near cup. Near cup, boom and microphone sharp; headband out of frame; amber lamp on the desk amplifier at the lower right; phone and keyboard soft.
- **Headset:** cups a third slimmer and 13% smaller than v1, narrower steel band and pad, boom nearly level so the microphone stands clear in front.
- **Light:** one small warm key from the left rakes the leatherette and steel; cool fill and rim far below it; a small card lifts the microphone's near side; office about a step darker than v1.
- **Desk:** dark worn wood veneer in place of the grey-green top. The stand's foot is plain dark paint, no worn rim.
- **Screens:** thin plain strokes only; the wall board is one dim irregular line. No bars.
- **Motion:** call from frame 20 to 272. Seven lamp pulses of 36 frames, never below 3.5% power. Monitor, its light on the headset, and the phone display change in 8 frames. Small camera ellipse. The rocking is gone: nobody has touched the headset.
- `scene.py` stands alone; `parts/`, `mk.sh`, `r.sh`, `t.sh` are only how it was put together.

## Measured, with the final light
- 119 s for 1920x1080 at 64 samples, 4 threads.
- 640x360, 24 samples, mean difference of 255: frame 1 vs 301 = 0.017 (largest 10); 300 vs 1 = 0.54.
- Frame 24 alone vs reached from 22: 0.
- Frames 34, 35, 36 of leather and microphone tip, 2560x1440, 64 samples: no fizz; frame 35 differs from the mean of its neighbours by 0.24, steps 0.33.
- Frames 14 to 60: a background patch changes by at most 0.48 a frame while lamp and screens switch.

## Still weak
- The office is dark and very soft: desks and a wall board can be made out, but the call card and phone say "call centre" more than the room does.
- The far cup looks brown rather than black in the warm key and lamp light.
- The steel arms are pale at the top edge. The phone display is mostly out of frame.
- With the rocking gone, only light, screens and a slow camera move.

## Motion test (960x540, 16 samples, 300 frames)
Passed 2026-12-29. Average step 0.57, largest 1.33 when the call arrives, seam 0.48, no lone jumps, no violet. A quiet clip: best in short cuts.
