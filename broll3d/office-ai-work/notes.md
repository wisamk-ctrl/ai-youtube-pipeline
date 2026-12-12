# office-ai-work: notes

**What is in the shot:** a premium Gulf office at blue hour, seen in a slow elliptical dolly past the nearest desk. The camera is a 50 mm lens at f/2.0, focused on the hero monitor.
- **Hero monitor:** identical cool-blue task tiles stream along a lane and flow off the right edge into a cyan rail. Varied warm tasks (amber, magenta, coral) lift up onto the person's board, where their progress bars fill. Once per loop a gold item grows out of the AI panel and slides onto the board.
- **Background:** three people seen from behind, soft through the depth of field: a woman in abaya and shayla, a man in kandura and ghutra, and a man in a shirt. No faces.
- **Outside:** a procedural skyline beyond floor-to-ceiling glazing with mullions, with lit windows, haze and a blue-hour gradient sky.
- **Interior:** warm pendants and downlights, polished concrete and an oak desk.

**Loop:** the camera, people sway and UI are all exact functions of (frame-1) mod 300. In the render check, frames 1 and 300 nearly match.

**Speed (GitHub runner, 16 spp, adaptive 0.05 / min 8, OIDN with albedo and normal, ACCURATE prefilter):**
- 86 s at 2560x1440 on AMD EPYC 9V45 x4.
- The AMD EPYC 7763 x4 runners are about 2x slower per pixel: the 1080p stills took 107 s there, and 1440p would likely take 150-190 s.

The main speed-ups so far:
- no light-tree emission sampling for the city, ground, diffusers and background screens
- fast GI
- 3/1/1 bounces
- lighter procedural noise
- 6 downlights

## What I would still improve
1. **People:** they work only because they are soft. In sharp focus they would read as simple sculpted forms. Cloth simulation or sculpted folds, hands and hair strands would let them sit closer to the focal plane.
2. **Speed on the slow runner class:** to get under 90 s there too, the next cuts would be:
   - bake the city into an emissive backdrop card (it is fully defocused anyway)
   - drop transparent shadows through the glazing
   - merge the downlights into fewer area lights
3. **Surface wear:** the desk top and floor are clean. Add fingerprints and smudges on the monitor bezel and glossy desk, faint cup rings, and a little dust in the light pools.
4. **Screen realism:** the hero screen has no pixel grid or subtle moire, and no reflection of the pendant in its coating at most angles. A faint anti-glare layer and a pixel-grid normal map would help in close-ups.
5. **Life in the city:** the skyline is static. Very slow traffic streaks on the ground grid (looped) and a few aircraft-warning lights would add life without flashing.
6. **Hero desk:** the plant leaves are simple bent quads, so a few more leaf types would help. The empty chair is also missing at the hero desk.
