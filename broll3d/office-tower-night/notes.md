# office-tower-night: notes (look test v1, 2026-12-28)

**Built.** One tower front, bays 1.5 m, floors 3.9 m: bars, pressed panels, sun blades, vents. Every pane is its own sheet, slightly
tilted and pillowed, and mirrors its own piece of dusk and of a second set of towers behind the lens. Rooms are real, 4.7 to 8.6 m deep.
102 mm lens from 62 m, level, with vertical shift, so uprights stay upright. The aperture is a cheat (f/0.9): it only softens the city.
The nearest tower has set-back windows; those behind it reuse the shader of `telecom-tower-dusk`.

**Motion.** 24 light banks, each off within 3 frames, 4 frames apart: top floor from frame 18, then floor 2 (counted from the bottom),
then 1, then 3; all dark but two rooms from about 124 to 194; back on in another order, done by about 291. Off means 2e-4 of full power.
Blind: 3 sways a loop (3.3 s, right for strips 2.6 m long). Red roof light: 3 swells. Camera: 3 m sideways, 1.8 m in.

**Glass.** Mirroring is Schlick by hand: the Fresnel node treats the back of a sheet as inside glass and mirrored everything beyond 35 degrees.
Panel materials use emission_sampling NONE; hidden area lights do the lighting. Adaptive threshold 0.10, for speed.

**Measured.** 127.5 s for the 1080p still. Frame 1 vs 301 at 640x360, 24 samples: 0. Frame 85 alone vs rendered from 82: 0 (done before the
last small changes to the blind's swing, a plant and the roof light). Three neighbouring frames, 1080p, 64 samples: there-and-back change 0.11 on ceilings, desks and
bars, 0.16 on the blind; no moire. Violet 0 in 13 frames, nothing blown out.

**Weak.** The brass lamp is small in the frame. The dark lower floor shows mostly reflections, its desks only just. The lounge plant hides the sofa.

**Motion test (300 frames, 960x540, 2026-12-29):** passed. The jump check flags the light banks going off and on, which is meant. The strip blind shimmers
very slightly at that size; look at it again in the 4K master.
