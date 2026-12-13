# rag-retrieval-shuttle: notes

What it shows: looking down a tall, narrow storage aisle (16 levels of galvanised shelving, sheet-steel bins with blank
label cards). A shuttle on worn steel rails at the third level reaches into the left rack with telescopic arms and
fingers, draws out one bin full of gilded cartridges glowing gold, carries it toward camera (focus pulls with it),
pauses, returns and pushes it back. Background shuttles shift on other levels. Loops at 10 s (every animated value
is a function of t mod 10, keyed on every frame).

Light: cyan linear LED fixtures under the beams (levels 3 and 9), a cool-white overhead line, a violet ambient cove
and a violet mist pass in the compositor (volumetrics were too slow), amber/cyan status LEDs on the shuttles, an amber
lamp over the end door, gold from inside the one bin.

## Self-review (fixed)
1. Gold too weak to be the hero, and later spilling beige over half the frame: contents raised to just below the
   rim, saturated gold emission, small point light inside the bin.
2. Image monochrome cyan / grey and slow: replaced the volume haze with a violet mist pass, moved the violet fill
   over the aisle, cut cyan power; label sleeves were mirror-like "screens", now matte.
Speed (GitHub runner): 960x540 went from 40 s to 23 s on the runner (fewer, unshadowed long lights; light tree off; 1 diffuse /
1 glossy bounce; no costly bumps; vignette in numpy instead of a compositor blur).

## Still to improve
- Bins are too uniform and clean: one bin mesh, so no dents, no varied wear, every label holder identical. A few
  dented / differently worn variants would remove most of the "CG array" look.
- The gold bin's outer walls blow out near white when it is closest (cyan strip above + gold light inside).
- The shuttle is simple box work; real ones show cable chains, sensors, fasteners, warning labels (no text).
- Racks are perfectly straight and aligned; real installations have slight tolerances and dust on the top of bins.
- With unshadowed fill lights, the undersides of shelves are a little too evenly lit.
- 1440p cost on the runner is 106-110 s at 16 spp, above the 90 s target. Tried and reverted: unshadowing the overhead
  line light and a shorter aisle (flatter, greyer image and no measurable gain). Next levers: a cheaper bin mesh for
  the far half of the aisle, or dropping the compositor lens-distortion node.
