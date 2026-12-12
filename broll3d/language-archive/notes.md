# language-archive: notes

S1.2 "What is an LLM". The camera makes a slow dolly down the central aisle of an endless archive hall. Tall
walnut shelving on both sides holds leather and cloth bindings, tied paper bundles and archive boxes. Brass rolling
ladders hang from a brass rail. Brass pendants hang over the aisle, and indigo haze fills the space. Under-shelf LED
channels glow a dim warm white. Soft cyan pulses travel along them, away from camera, toward one gold point far down
the aisle. Nothing on the spines can be read: there is no text anywhere.

## How the loop works
- The hall repeats every 3.6 m: 4 shelf sections per repeat, with 8 unique section prototypes (4 per side). The
  floor, ceiling, rail, ladder and pendant form one instanced "bay". The camera travels exactly 3.6 m from frame 1 to
  frame 301, keyed on every frame from a function of the frame number.
- The pulses are a function of world Y and t. Their period is 10.8 m, and they move 14.4 m per loop, so the offset
  at the loop point is exactly one period.
- The strips stop at about 65 m. Their emission fades out by camera distance between 44 and 58 m, so the end never
  shows.
- The gold point and its glow shell move with the camera.

## Speed decisions (GitHub runner, 2560x1440)
- The aisle haze is a mist pass mixed toward indigo in the compositor. There is no volume: an earlier volumetric
  version cost about 3x more.
- The gold glow is a camera-only shell: emission falls off toward the rim over a transparent mix.
- Diffuse bounces are 0 and glossy bounces 1. Noise textures use few octaves, and books, pages and floor have no
  micro bump.
- The LED emitters are one quad per shelf section, so the light tree can pick the ones nearby.

## What I would still improve
- Book spines are boxes with bevels. Real spines are rounded, have head caps and sag slightly. Rounded spine
  geometry and frayed headbands would sell the near shelves.
- There is no dust in the air and no light shafts, because the mist pass replaces real haze. A cheap
  sparse-particle dust layer near the camera would add depth.
- The pendants' light cones are not visible for the same reason.
- The repeat every 4 sections can be noticed on the nearest shelf if you look for it. 6-8 sections per repeat would
  hide it but makes the dolly faster.
- Diffuse bounce is off for speed, so the shadows between books are slightly too dark and clean.

## Overnight-gate self-review (stills at 1920x1080, 16 spp)
Fixed during review:
1. The image was grey and violet, and every binding looked the same. The warm under-shelf base went up and the
   violet cove light came down, so the leather and cloth colours read again and cyan and gold are accents.
2. The gold point was a hard-edged sphere of volume that read as a fake ball. It is now a soft rim-fading glow
   shell.
3. Dark rectangular holes in the floor came from skipped short plank pieces. Fixed.
4. Large light-tree and NEE noise came from one 100 m emitter per shelf row. The emitters are now one quad per
   section.

The two biggest remaining CG giveaways:
1. Every shelf board has an evenly lit front edge. Hundreds of identical clean light lines converge on the
   vanishing point, too regular and too clean. Real strip lighting has hot spots, dust and missing segments.
2. The books read as clean boxes. They have no rounded spines, head caps, sag or torn and faded spines, and the
   4-section repeat is visible on the nearest shelf. Paired with flat mist (no volumetric shafts or dust), the
   depth reads as fog rather than air.

Speed: on the slow runner class, 1440p is 174 s per frame at the 16 spp floor, which is over the 90 s budget.
Already cut: volume replaced by mist, light tree off, diffuse bounces 0, cheap noise, single tile. The next cuts
would be glossy bounces 0 (about 25%, but it kills the floor reflections) or dropping the bevels (about 20%, but
the edges get hard). I did not make either cut because both cost visible realism.
