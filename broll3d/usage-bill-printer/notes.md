# usage-bill-printer: notes

## What it is
Macro, 75 mm f/3.2. A charcoal thermal receipt printer sits on a galvanised shelf bolted to the end panel of a server
rack. A blank 80 mm receipt strip (faint grey ruled blocks only, no glyphs) curls up out of the slot over a serrated
tear bar, hangs about a metre in a gentle S and lies down into a loose pile of curls and flat lengths on raised-floor
tiles. Every 2 s a soft cyan pulse runs down the light bar on the rack's front edge to printer height, washes the
printer with cyan light, the printer's gold status lamp brightens and the strip feeds 6 cm with a small push-and-settle
sway. The camera is a slow crane: printer and paper curl at the top (frame 1), down the falling strip, to the pile on
the floor (frame 150), and back up. Focus follows the crane.

## Loop
Feed = scroll of the paper texture along the hanging strip only; 5 feeds x 6 cm = 30 cm = one texture period, so frame
301 equals frame 1. The pile is static; the seam between the scrolling strip and the static pile sits in the bend where
the strip lies down, out of focus for most of the loop. Sway is a shape key that is zero inside the slot and at the
join. Camera, pulse, lamp and feed are periodic functions of time keyed on frames -2..304.
Loop check (640x360, frames 1 vs 300): mean abs diff 1.75/255.

## Speed (GitHub runner, 16 spp, adaptive 0.09, OIDN accurate albedo+normal, auto-tile off, bounces 2/1/1/1)
- 1080p: 74-86 s render (run 49074173107, slow runner).
- 1440p: 78 s (printer frames) to 104 s (pile frames) render, run 49074790162. Over 90 s on the pile half of the loop.
- Runner speed varies ~1.55x: the same scene file took 107 s and 166 s on two runs (control run 49073845613).

## Biggest remaining CG giveaways
1. The printer reads as a clean generic box: proportions are right but it has no moulded detail (no lid hinge, no
   cover-open lever, no paper-low window, no rubber platen visible in the slot), and the lid's dust/texture pattern is
   a little uniform. A real unit has small screws, a label recess, cable strain relief and finger grime on the lid front.
2. The paper pile is too tidy and too bright: every piece is a clean ribbon with straight cut ends and identical
   brightness. Real thermal paper has torn serrated ends, crease lines, slight yellowing and some curls crushed flat
   where they were stepped on. The lying-down strip in the bottom foreground is a large out-of-focus white mass.
Also: the mid-crane frames (around 60-110 and 190-240) are mostly the white strip against a dark rack; the cyan bar
and a few LED bokeh carry them but they are the plainest part of the loop. The pile frames are over the 90 s budget.
