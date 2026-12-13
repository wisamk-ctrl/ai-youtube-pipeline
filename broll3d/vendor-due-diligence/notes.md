# vendor-due-diligence: notes

**What is in the shot:** a boardroom high in a Gulf tower, late evening. The camera looks over the shoulder of a buyer, who is seen from behind and very soft. It pushes slowly along a lacquered walnut table toward a tabbed contract lying in a hard, warm pool of light.

On the table:
- **The contract:** about 140 sheets with a black binder clip. The top sheet has a lifted corner.
- **Index tabs:** amber, azure and magenta tabs on the right edge, and one gold tab on the far edge. Gold marks the clause that matters.
- **The top page:** greeked "text" made of glyph strokes, with no letterforms, so nothing is readable. It also has an amber highlighter stroke over one clause and blue-black ink marks: an underline, a margin tick, a ring and initials.
- **Next to it:** a black fountain pen with gold trim, folded tortoiseshell reading glasses, and a white porcelain finjan of gahwa.
- **Further along:**
  - a hammered brass dallah and two finjans on a brass tray
  - the vendor's open laptop with an abstract cyan, azure and magenta dashboard (no text)
  - a small black demo device with a cyan ring LED

A colleague sits at the far end, turned to the window, as a silhouette. Beyond the glazing, the city spreads out 200 m below as soft bokeh, with the Gulf coast on the left.

**Camera and loop:** 50 mm at f/2.0, focused on the highlighted clause. Over 10 s the camera eases in about 26 cm and back out, with a slight lateral drift. The camera and the people's sway are exact functions of (frame-1) mod 300.

**Look:**
- AgX Medium High Contrast.
- Indigo haze from the mist pass in the compositor (no volumes).
- Finishing in code: lateral CA, vignette, grain, and an indigo lift in the shadows.

**Speed** (16 spp, adaptive 0.06 / min 8, OIDN with albedo and normal, ACCURATE prefilter, auto-tile off):
- 1440p: 86 s on EPYC 9V45.
- 1080p: 71 s on Xeon 8573C.

The main speed-ups:
- the city is a pre-blurred HDR backdrop (numpy disc blur) on a cylinder with no emission sampling
- max 2 bounces with Fast GI replace
- thin-wall lens glass
- 4 lights plus emissive panels
- object motion blur only on the camera

On the slow EPYC 7763 class, 1440p is still likely over 90 s, at an estimated 120-140 s.

## What I would still improve
1. **People:** the buyer reads as a soft dark or warm mass rather than clearly as a person in kandura and ghutra, and the colleague is a stiff silhouette. Sculpted cloth folds, a visible ghutra edge with a rim light, and a natural hand on the table would sell "two people in a meeting".
2. **City:** it is a 2D painted backdrop, so it has no parallax. The bokeh band is fairly uniform orange, and the sea reads as a dark wedge. A few nearer towers as geometry, more colour variety (white LED, cyan), and slow traffic streaks would help.
3. **Table:** the right half is clean and empty. Add a leather folder or notebook, faint fingerprints in the light pool, and a water glass with condensation.
4. **Contract stack edge:** it reads as a block. Separate a few slightly offset sheets and give the tabs a little curl.
5. **Speed on the slow runner class:** the next cuts would be to bake the laptop spill into an emissive card, and to drop the coat lobe on the table in favour of a single tuned specular.
