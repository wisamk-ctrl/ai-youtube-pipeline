# solar-power-ai: notes

## What it is
A low drone pass (9 m, 12 m/s, 40 mm, f/2.8) heading east over a desert solar farm at late afternoon. Single-axis trackers
(1P portrait, 2.38 m chord, 6 m pitch, 58.7 m trackers) in backtracking tilt, dusty AR glass with half-cut cells,
aluminium frames, torque tubes, H-piles, slew drives. Gravel maintenance tracks every 60 m, an east-west service road with
inverter/MV skids, and a 132 kV double-circuit lattice line (twin-bundle conductors, glass insulator strings) running
toward a low data-centre campus on the horizon (halls with plant bays, generator yards, substation, NOC building, mast).
About 6,500 trackers are instanced with geometry nodes.

## Loop
The drone covers exactly 120 m per 10 s loop. The near world is periodic in x with that period (2 tracker blocks, one
pylon span). Its textures use 4D noise with x wrapped onto a circle, or hashes of the periodic module identity. The
campus, dunes and haze ride with the camera (at 1.7 km+, the true parallax over 120 m is about 1 px). The farthest pylon
fades in over the loop at about 1.4 km. Camera sway is a whole sine cycle per loop. Check: frame 1 vs frame 300 at
640x360 matches apart from one frame of forward motion.

## Render budget (on the GitHub runner, 16 spp)
- 1920x1080: 33-34 s per frame. 2560x1440: 83 s (63 s on a faster runner of the same class). Runner speed varies by about
  1.5x between runs.
- The volume haze cost too much. Aerial perspective now comes from a second 3-sample render of per-pixel transmittance
  (material override), which is blended in post. The haze colour is sampled from the sky just above the horizon.
- Other cuts: bounces max 1, diffuse 1, glossy 0 (the glass still reflects the sky through MIS world sampling; the glossy bounce alone was roughly 40% of the time), adaptive threshold 0.05, OIDN (albedo+normal, accurate), and cheap periodic noises. The
  distant emissive fixtures are not sampled as lights, and the light tree is off.
- Post: heat shimmer in a band under the horizon (periodic in time), slight lateral CA, vignette, violet shadow lift,
  and grain.

## What I would still improve
- Biggest remaining CG giveaways:
  1. The inverter skids read as plain white boxes at mid distance. They need visible corrugation, doors, vents, cable
     trays and a fence.
  2. The field is too perfect and uniform: every block is identical, the ground between rows is clean, and nothing is
     moving. A cleaning robot on a row, a parked pickup, wind-blown sand drifts against piles, cable trenches and
     combiner boxes at row ends would sell it.
- The sky is a clean gradient. A thin high cirrus layer and a stronger dust glow toward the sun side would add mood.
- The campus is a camera-locked plate, so it never grows. That is fine at 1.7 km but limits a longer push-in.
- The fog is applied in display space from the transmittance pass. A true linear EXR pipeline would be more exact.
- The near ground in tracker shadow drifts slightly teal. It is warmed and the grade is violet, but bounce from the
  sunlit sand (diffuse bounces = 1) is limited.
