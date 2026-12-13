# subsea-cable: notes

What it is: a slow ROV-style track (0.45 m/s, 28 mm, f/3.2, rack focus) along a 97 mm double-armoured subsea fibre
cable half-buried in rippled Gulf carbonate sand with coral rubble and broken stones. A quarter-section cutaway
(stepped: serving, two armour wire layers, PE, copper conductor, steel tube) shows a faint cyan pulse running
along the fibres. Light shafts, fish silhouettes, marine snow, ~7 m visibility. Loops by repeating a 4.5 m tile
(textures use a periodic y embedding, so there are no tile seams); frame 301 == frame 1 (checked frames 1 vs 300 on
a runner: they differ only by one frame of motion).

Render model: water is not a path-traced volume (was 16x over budget). Extinction per colour channel from the
mist pass + graded in-scatter + compositor light shafts. Caustics are evaluated in the sand/rock shaders at the
point where each sun ray meets the surface (no transparent caustic sheet in the shadow rays). Diffuse bounces 0
(the violet sky sun fills shadows instead).

## Speed (honest)
16 spp at 2560x1440 measured 128-148 s on runners, over the 90 s budget; 1080p 50-108 s depending on runner.
Path tracing dominates (~95-125 s), OIDN accurate ~25-33 s. Next cuts if needed: merge rubble+snow into fewer
BVH leaves, drop the copper/steel tube shells outside the window, lower seabed density beyond |x| > 3 m, render
1440p with the sand shader reduced to one noise.

## Still gives it away as CG (biggest first)
1. The cable's outer serving is too clean and uniform: real cables after years on the seabed carry patchy
   sediment, encrusting growth and abrasion that break up the silhouette; ours reads as a smooth black hose
   (the helical yarn rib barely reads at this distance).
2. Rubble stones are still too rounded and evenly scattered, with similar sizes; real coral rubble is denser,
   clumped, angular and partly sand-covered. Coral sticks look too uniform.
3. Marine snow is mostly sub-pixel; real footage has visible drifting particles near lens (would add a few larger,
   defocused specks close to camera, looping).
4. Light shafts are a screen-space compositor effect: they do not parallax with the camera move (subtle at this
   speed, but a trained eye could notice).
5. Fish are rigid bodies with a whole-body yaw wiggle, no tail bend.

Fixed during look-dev: blob-like dark flat rocks (made broken, sand-dusted stones), swimming-pool bright beige
look (murk + teal/indigo water), wiggly hose-like cable path, over-strong pool-net caustics.
