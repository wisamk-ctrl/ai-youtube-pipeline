# control-room-gauges: notes (look test v2, 2026-12-31)

**Shot.** 52 mm, f/11, 715 mm from the hero, level with it, 24 degrees off its axis. Shorter and further stopped down than usual: with 75 mm at f/5.6 the
room dissolves, and the room is the subject. Hero: a 166 mm panel gauge in a crackle-enamel case on a cast foot, about a fifth of the frame. Around it: a folded
hammer-finish console with three rotary selectors, two guarded toggles, three glass lamps, two small gauges, a strip-chart recorder. Behind: a row
of consoles, two monitors, a wall mimic board (busbars, breakers, transformer rings).

**Motion, one cause.** A breaker on the board closes at frame 52 (its two lamps change over within 8 frames), the load climbs, it opens at 188 and the load drops.
Needles are damped springs pulled by that load (hero: 32-frame period, small overshoot; the others follow later, or the other way round). The recorder's pen, its
trace and the monitors' lines use the same values. Paper: 60 mm a loop, 0.03 of a grid space a frame. No switch, knob or toggle moves.

**Gold once.** The amber lamp. The needle is black: on an ivory face it is easier to follow, and a gold one would compete. A printed ivory face lit too warm turned
ochre and looked like a second gold, so the face and the key lamp are kept nearer neutral.

**Traps met.** The Fresnel node treats the inside of a thin pane as solid glass and shuts the lamp out (black gauge): it is used on the outside only. A mirror arc on
the scale read as a fat blue bar.

**Per-frame work.** Chart, trend lines and board lamps are set in the render loop (`set_chart`, `set_screens`, `set_lamps`), not keyed: they have no motion blur.

**v2, background only** (gauge, console, lamps and switches untouched).
- Chair gone. A low, dark leather back was tried first: cut off by the gauge and the recorder it was a brown lump, and it hid two dials of the row behind.
- Middle monitor gone too. The board now shows in the gap: a tie with a breaker and junction dots, a feeder with its transformer. No lamp was added.
- Trend lines: about 5 pixels wide at half height (v1 about 15) and dimmer. The lens spreads any line at that distance over 15 pixels, so traces and grid are
  drawn on a copy of the screen shrunk toward the lens (`near_plane`): same place in the picture, but close to the focus. The parent follows the camera on every frame.
- The board's green and blue lines are half as wide and darker, the pale ones a quarter thinner. Recorder paper 54 to 78 of 255 (gauge 161).

## Measured (v2)
- 147.5 s for the 1920x1080 frame at 64 samples, 4 threads.
- Frame 1 vs 301, 640x360, 24 samples: mean 0.017 of 255, largest 36 on a few pixels. Camera, needles and breaker: exactly equal.
- Frame 82 alone vs reached from frame 80: difference 0. Hero needle: 0.22 to 0.77 of the scale, fastest 6.1 degrees a frame.
- Frames 96 to 98, upper right with the monitor, 1080p, 64 samples: middle frame differs from its neighbours' mean by 0.38 of 255, 0.44 on the monitor: no fizz.
- Blown 0.02%, no violet.
- Full motion test (300 frames, 960x540, 16 samples): no lone jumps, no tile jumps, step 300 to 1 is 0.69 against a mean of 0.71.

## Still weak
- The board's rings and squares are soft; its upper edge is cut by the frame and its right end falls into the dark.
- The traces are sharper than the monitor's own frame, which a real lens would not do. It shows only when looked for.
- Without the chair nothing says "nobody at it"; the room is simply empty.
- Pale round dials in the row behind are the brightest soft shapes left. They read as gauges.
- Smears on the hero glass are faint. The console's front row is cut by the frame's lower edge.

`also` leaves out "operator monitoring screens in a control room": the scripts use it for a line about a person who watches and can step in, and nobody is seen.
