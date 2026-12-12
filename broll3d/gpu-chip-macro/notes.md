# gpu-chip-macro: notes

Real-scale model in metres: a 65 mm package on a deep-blue solder-mask board. The die is 24 x 30 mm, with six HBM
stacks, a mould compound, an underfill fillet and a brushed nickel stiffener frame. It has 0402 capacitors with
gold terminations, gold lands, BGA balls, and board-level inductors and MLCCs. The PCB traces are a numpy/PIL
texture generated each run (tex_pcb_preview.png is a preview only). The die floorplan texture only drives a subtle
thin-film variation. Lens: 100 mm at f/7.1, about 17 cm from the die, AgX Medium High Contrast. The compositor adds
mist haze, slight dispersion, a vignette and a gentle grade.

## Self-review (overnight quality gate)
Fixed. These were the two biggest CG giveaways:
1. The die read as a flat matte lavender panel. Now it is a mirror (roughness about 0.03) with oxide thin film,
   and narrow camera-invisible studio strips (cyan to magenta, plus a cool-white strip) sweep across it as the
   camera moves. It reads as polished silicon.
2. Magenta washed over the frame and there was no gold accent. The rim and cards are pulled down so the cyan/azure
   key leads, and the indigo ambient stays. The amber kicker is raised and the 0402 terminations are gold, so a
   row of gold glints catches the light.
Also fixed: the scene took 37 s to build (sphere creation was quadratic) and 1440p took 270 s. It now takes
60 s at 1440p and 16 spp, with emissive meshes not sampled, no light tree, 3 bounces and OIDN BALANCED quality
(albedo+normal, ACCURATE prefilter).

Checks: no glitch streaks, no text or logos, the shadows stay indigo rather than grey, and there was no denoiser
blotching at 1:1. Loop check (640x360, frames 1 vs 300): mean absolute difference 2.6/255, only at the edges, from
one frame of camera motion.

## What I would still improve
- The data pulses along the traces are there (cyan, travelling into the package, 3 per loop) but almost invisible
  at this framing, because the board sits in deep bokeh. A lower angle or a wider second shot would show them.
- The die backside has no visible fine structure up close. A real ground die shows faint grind swirls and edge
  chipping. The grind normal is very weak on purpose, to avoid moiré.
- The substrate band between the interposer and the frame is a little uniform. It could use fiducials, a second
  capacitor size and slight solder fillets on the caps.
- The stiffener top could use a machined chamfer highlight and a few handling marks.
