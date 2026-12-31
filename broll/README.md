# B-roll library

The show's own clips, made entirely in code (an HTML page drawn with Canvas 2D, SVG or WebGL, rendered frame by
frame by headless Chromium and ffmpeg), plus the earlier HeyGen clips. Every future video (weekly episodes,
explainers, breaking Shorts) can use them. No stock footage, no downloaded pictures. AI-generated clips are allowed only
one by one, when the founder has seen the clip and said yes (founder 2026-12-30; they are `origin: ltx`).

- `broll/<slug>/`: one clip's source: `clip.html`, any extra `.js`, `meta.json` (its maker's notes) and
  `package.json` (the npm packages the page loads from its own `node_modules`; never commit `node_modules`).
  `clip.v1.html`, where present, is the first-pass page the 1080p master was made from.
- `broll/catalog.yaml`: the one catalogue, every clip old and new. `config/clip_library.yaml` (the `key: url` list
  the pipeline reads) is generated from it by `python scripts/broll_catalog.py`.
- `broll3d/<slug>/scene.py`: the production clips (v3), Blender scenes rendered with Cycles on GitHub in parallel
  chunks (`.github/workflows/broll-blender.yml`); masters on `broll-v3`, `origin: blender` in the catalogue. See
  `broll3d/README.md`.
- AI-generated clips (`origin: ltx`): made with LTX-2.3, an open model, on a rented GPU; masters on `broll-ltx`,
  1280x720, 24 fps, no sound, not loops. The first seven run 15 s; later ones are cut to 12 s (a shot's limit) or
  less, before anything warps. Each sits beside the Blender clip of the nearest subject and has its own key, so a
  script that names the Blender clip still gets it. Softer than the 4K clips, so prefer a Blender clip for a long
  full-screen shot. A new one is watched start to end first: no people, readable text, logos or misshapen objects.
  Uploads to YouTube, Instagram, Facebook and TikTok already carry the platform's AI label. Before adding one, run the
  searches in past scripts against the library with and without it: the first wording of the assembly-line clip's key
  took 25 searches for a chip or a padlock on a circuit board (2026-12-31).
- Masters are GitHub release assets, never git: `broll-v2` (3840x2160), `broll-v1` (1920x1080 first pass),
  `broll-heygen` (our copies of the HeyGen clips). The repository is public, so they are public files.

## How the pipeline uses them
- A stock shot whose search names one of these clips' subjects takes the clip before any stock search, each clip at
  most once an episode (`library_pick` in `pipeline/post/visual_assets.py`). A pinned clip, or the clip the last
  render gave that shot, stays. The director sees every key and may ask for one: `[Visual: stock <its key>]`.
- Clips marked `retired: true` (founder 2026-12-22: every clip made in code on the violet ground and every HeyGen
  clip) stay catalogued and on their releases, and are left out of `config/clip_library.yaml`: nothing picks them.
- Clips marked `by_key_only` (they show one event: an outage, a breach) are used only when asked for by key.
- A light theme (the explainers' `paper`) plays every dark clip as a full-screen shot, never framed on the page:
  - the clips made on the house violet ground (`ground: violet`, founder 2026-12-13, option C);
  - from 2026-12-16 (founder), also every clip whose measured brightness (`luma`, 0-255) is under 70. That covers the
    Blender and HeyGen night scenes: 57 of 72 clips, up from 17.
  The director's library menu marks these "(Dark clip: plays full-screen.)". `luma` is measured when a master is
  recorded (`broll_publish.py`), or with `python scripts/broll_catalog.py --measure-luma`.
- A breaking or explainer Short picks clips by key from `config/clip_library.yaml`, as before.
- `best_window` notes the seconds to cut from, where the clip's maker noted them (not yet used automatically).

## Adding a clip (the brief's rules)
A clip sits under the presenter's voice for 5 to 12 seconds, in English and Arabic episodes alike, for months.
- **Subject first.** One clear subject a viewer recognises in a second as the topic, with depth (foreground,
  subject, background), a slow deliberate camera move, easing on every motion, layered detail. Not a screensaver
  (random dots and lines), not flat clip-art, no sci-fi HUD clutter, no matrix rain.
- **Format.** Layout 1920x1080, 30 fps, exactly 12 s, a seamless loop (the frame at t=12 equals the frame at t=0),
  H.264 yuv420p, no audio. The 4K master draws the same page at devicePixelRatio 2: size every canvas by
  `window.devicePixelRatio` (2D: `canvas.width = 1920*dpr`, `ctx.setTransform(dpr,0,0,dpr,0,0)`; three.js:
  `renderer.setPixelRatio(devicePixelRatio)`; WebGL: the drawing buffer and `gl.viewport` at the scaled size).
- **Deterministic.** `window.draw(t, T)` draws the frame for time t and is a pure function of t: seeded random only,
  no clock; periodic motion completes a whole number of cycles in 12 s. Optional `window.ready` (a Promise) for
  fonts, data, shaders.
- **Colour.** Grounds stay dark violet or indigo (`#0B0A2A`, `#1E0A47`, `#2C0F66`, `#0B1D5C`); at least three distinct
  hues in every frame from cyan `#22D3EE`, azure `#3B82F6`, cobalt `#1D4ED8`, magenta `#D946EF`, hot pink `#FF4FA3`,
  amber `#F59E0B`, coral `#FF7A45`, lilac `#B9A9DD`, white; gold `#D9B13B` (foil `#F3E2A0`→`#B8892B`) for the thing
  that matters. Never pure red or pure green, rainbows, heavy neon bloom or lens flares: light looks like real light.
- **Nothing to read.** No text, letters, digits, labels, UI, logos, flags (unless letterforms are the subject), no
  recognisable people or faces, no real company's product or building. Keep the outer 8% free of anything
  essential (captions and name plates sit there). Nothing flashes or strobes.
- **Notes.** `meta.json`: `key` (5 to 10 plain words for what is SEEN, unique in the catalogue), `says` (the idea, one
  sentence), `topics`, `avoid` (lines it must not go under, and the seconds to avoid), `colours`, `seconds`,
  `loop_score`, `tools`. Then add its entry to `broll/catalog.yaml`: `episodes` are reviewed/ folder names
  (e.g. `2026-s1e05-ai-agents`, `2026-W50`), `best_window` the seconds to cut from, if any.

## Rendering
```bash
cd broll/<slug> && npm ci && npm run build --if-present && cd -     # only when it has a package.json
python scripts/broll_render.py <slug> --preview    # 480x270, 10 fps: check the motion; look at broll/out/<slug>.sheet.jpg
python scripts/broll_render.py <slug> --uhd        # the 3840x2160 master in broll/out/<slug>.mp4 (git-ignored)
```
Chromium: `CHROMIUM_PATH`, else Playwright's (`python -m playwright install chromium`). Two renders run at a time on
one machine (`BROLL_SLOTS`); a 4K master takes 7 to 25 minutes. The loop score printed at the end must be under 1.0.
The contact sheet is written last: a sheet beside the mp4 means the master is finished.

On GitHub: run the `broll-render` workflow with the slugs (or `all`): one job per clip, side by side; each master
replaces `<slug>.mp4` on `broll-v2`, then the catalogue on main is updated. `copy_heygen` also copies the HeyGen
clips to `broll-heygen`.

## Publishing masters made on a machine
```bash
python scripts/broll_publish.py --version v2 --out <folder of masters> --clips <folder of clip sources>
python scripts/broll_publish.py --version v1 --out <folder of 1080p masters>
python scripts/broll_publish.py --heygen           # copy the HeyGen clips; an expired link is reported
python scripts/broll_publish.py --from-release v2  # record what the release already holds
python scripts/broll_catalog.py --check-urls       # every key unique, every url answers
```
Each run uploads only what the release lacks, and only finished masters (a contact sheet, no render still writing).
