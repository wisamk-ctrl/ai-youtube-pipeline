# chip-family-bench: notes

## What it is
Four chip packages lie on a black anodised optical breadboard (M6 holes on a 25 mm grid), left to right:
- a desktop CPU (40 mm LGA package, nickel heat spreader with eight notches showing decoupling caps)
- a GPU module (110 x 76 mm black board, bare die and six HBM stacks inside a stiffener, VRM inductors on both sides)
- a TPU-style accelerator card (deep-blue board, package with a nickel lid, two memory packages, a mezzanine
  connector, gold edge fingers)
- a phone logic-board fragment with a flip-chip SoC whose die holds the NPU array, a stainless shield frame
  and dense 0201 parts

The camera is a 100 mm macro at f/5.6 on a slider. It moves laterally on a cosine over 10 s (period 300) and racks
focus to whichever package sits under the centre of the frame. Cyan and azure light the scene from rim lights
and softboxes. A snooted gold spot and a gold softbox reflected in the die make the GPU the gold accent. The
shadows have an indigo ambient. There is no text or logo anywhere.

## Speed (measured on the GitHub runner)
- Look-dev showed a 22 s scene build, caused by BGA balls built one at a time in bmesh. Now they are tiled with
  numpy, and the build takes 1 s.
- The compositor vignette (a 300 px Gaussian blur) cost about 80 s per frame at 1440p. The vignette is now a
  numpy pass on the saved PNG.
- Final: 16 spp, adaptive threshold 0.05, OIDN (albedo+normal, ACCURATE), 3 bounces total, clamp indirect 3.
  See meta.json for the timings.

## Self-review (fixed)
1. The bench read pale cyan and grey. Two causes: the rim lights had a narrow `spread` that concentrated them
   into a strong sheen, and the bench was too metallic and glossy. The rims are back to full spread and lower,
   and the bench is darker and satin. It now reads as black anodised aluminium with a blue sheen.
2. The CPU heat spreader read as a flat painted teal plate. The softbox was moved so its soft edge falls across
   the heat spreader, and the nickel is slightly rougher. It now shows a metal gradient.
Earlier fixes: the bench had scratch bands that read as glitch streaks, so they were removed. Thin-film
colours on the dies were too strong (red HBM), so they were reduced to near-neutral. The gold spill on the bench
was tightened. Mould-compound tops were too glossy and read as flat blue panels, so they are now matte.

## What I would still improve
- Everything is too clean and too exact: no dust or fibres on the parts, no fingerprint on the nickel lid, all
  caps aligned perfectly. A few scattered specks, a slightly tilted package and a stray solder ball would help.
- The board artwork (traces under the mask) barely shows. A second copper layer and silkscreen-free pad
  outlines would add scale-correct detail. Inductors are bevelled boxes, and real ones have softer moulded
  tops and visible terminations.
- The tweezers in the background are a simple tapered bar and only work because they are out of focus.
- The TPU lid smudge pattern is a little cloudy. A real lid shows lapping marks plus one or two fingerprints.
- The frames at the left end of the slide (around frames 1 and 300) have more empty bench than the rest.
