# liquid-cooling: notes

**What it is:** a macro slide (50 mm, f/2.8) along a liquid-cooled server blade, built from nothing and path-traced in Cycles. Each module has:
- a nickel-plated copper cold plate with an acrylic top, chrome retention screws and springs
- brass-and-chrome fittings with glass tubes (real refraction) carrying coolant: cyan for cool supply, amber for warm return
- a DIMM bank with cobalt and magenta anodised heat spreaders, and VRM fins
- a deep-blue PCB with copper traces, gold pads and vias, plus SMD rows

Manifold tubes run along the back. Colour comes from the coolant, the anodising and the lights: white key, magenta rim, azure fill, amber kicker.

**Loop:** the blade is a row of identical modules at pitch 0.22 m. The camera rig (camera plus its four area lights) slides exactly one pitch from frame 1 to frame 301, with linear F-curves and extrapolation, so frame 301 equals frame 1.

## Fixes made after review
- **Procedural PCB was the slowest shader and looked synthetic.** It is now a 1024x2560 trace, pad and via image generated with numpy in memory each run (deterministic, nothing to download). It tiles exactly with the module pitch and drives colour, metallic pads, roughness and bump. It is sharper, more PCB-like and much cheaper.
- **Coolant colour vanished at low bounce counts.** The liquid now tints at each transmission interface (Principled base colour; no volume, because volumes doubled the cost of every glass path), so cyan and amber read even with 4 transmission bounces. The cool tint was moved from teal toward azure-cyan (#45C8FF) because under the blue fill it drifted toward green. Each tube is now one refractive surface; the separate wall is no longer modelled.
- **Too clean.** Fingerprint and wipe roughness on chrome, acrylic and tubing; brushed anisotropic nickel and aluminium; SMD parts in decoupling rows instead of scattered confetti.

## Speed (GitHub runner, 2560x1440)
- 215 s at 16 samples in the first version.
- Cuts: generated PCB image instead of the procedural shader; LEDs not sampled as lights; bounces reduced (max 5, diffuse 1, glossy 2, transmission 4) with Fast GI.
- Final (runner, 16 samples): 54 s per frame at 1920x1080, 140 s at 2560x1440 (over the 90 s budget; 65 s at 8 samples, so the cost is linear in samples: glass, metal and DOF paths). Next things to try: drop anisotropic shading, use fewer SMD bevels, or render 1440 and upscale for the 4K master.

## What I would still improve
- The coolant is static. Small bubbles or a faint flow texture moving through the tubes (looping in 300 frames) would sell "liquid" much better.
- The board has no silkscreen (no text, by rule) and no dust. A faint dust layer on the flat PCB would add realism.
- The background is a dark chassis with the out-of-focus manifold. A blurred rack interior (fans, cables) would make the depth richer.
- Reflections use Blender's bundled `studio.exr`, found via `bpy.__file__` and skipped if missing. On GitHub a CC0 Poly Haven studio HDRI would give richer reflections.
