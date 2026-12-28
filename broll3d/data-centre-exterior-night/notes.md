# data-centre-exterior-night: notes (motion test passed 2026-12-28)

**Shot.** 40 mm (shorter than the usual 75-100 mm, because the place is the subject), f/2.8, 0.8 m above the ground. Forced-draught
coolers in a row along an invented data centre: side fan behind a wire guard, coil fins, open top. Brass gate valve on the near one (the gold).
Behind: ribbed wall on a concrete foot, window onto racks, service door, wall lamps, insulated pipes, cable tray, two generators, fence.

**Motion.** Hero fan 6 turns a loop: 7.2 degrees a frame, blade pitch 60, so no strobing. Row fans 7, 5, 6 turns.
Vapour: 9 flat sheets, a 4D noise wrapped round a cylinder (closes exactly), emission only, never sampled as light.
Four drop sites, periods 75 or 100 or 150 frames; rings are wave packets in the ground's bump. Water noise moves on closed circles.
Camera: ellipse 13 cm, push 20 cm. No light changes in the loop. Shader values are set per frame in place(f), not keyed.

**Measured.** 209 s at 1920x1080, 64 samples (252 s before fewer bounces and adaptive threshold 0.07).
640x360, 24 samples, 0..255: frame 1 vs 301 = 0.24 mean (grain, spread evenly); 300 vs 1 = 2.75.

**Changed after motion test 1 (2026-12-28).** The wet asphalt fizzed even at 64 samples (match between neighbouring frames 0.65 to 0.78 after
tracking the camera). Stone bump 6 mm to 2.2 mm, dry roughness 0.22..0.46 to 0.34..0.54, standing-water noise 3.4 to 2.2 mm: leftover change on the
asphalt down 70 to 85%.

**Weak.** Drops are small and have no motion blur.
The fence is only at the right edge. The brass has a faint grain up close.

**Motion test 2 (960x540, 16 samples, 300 frames).** Steps mean 2.74, largest 3.11, seam 2.73, no lone jumps, violet 0, blown 0.01%. Fan, vapour and rings
move cleanly; the asphalt no longer fizzes.
