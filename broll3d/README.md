# Production B-roll in Blender Cycles (v3)

The founder rejected the code-drawn clips (`broll/`) as not realistic enough: "I need them to be production level"
(2026-12-12). These clips are the next level: each one a Blender scene built entirely by our own Python and rendered
with Cycles. The bar is a high-end product or tech commercial: a viewer should believe it is filmed footage or
premium CG. No HeyGen, ElevenLabs, stock footage, AI image or video generators, downloads or paid services.

- `broll3d/<slug>/scene.py`: the scene (the contract below). Beside it `meta.json` (its maker's notes), `notes.md`
  (what its maker would still improve) and any texture images the scene generated with numpy/PIL (small). Never
  rendered frames or stills: those live on the machine that made them, and the masters on the release.
- `broll3d/requirements.txt`: the Blender build every render uses (`bpy==5.3.1`, Blender as a Python module,
  Python 3.13).
- Masters: the `broll-v3` GitHub release, `<slug>.mp4` (public, as the repository is). They join the one catalogue,
  `broll/catalog.yaml`, as `origin: blender`, `version: 3`, and from there `config/clip_library.yaml`, so the
  pipeline offers them exactly like the other library clips (see `broll/README.md`). A scene with the slug of a
  code-drawn clip (`broll/<slug>/`) is that subject's production version: its entry becomes `origin: blender`, the
  url points at the v3 master and the old 4K link is kept as `url_v2`.

## The scene contract

```
python broll3d/<slug>/scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
```

- Builds the whole scene from nothing each run (factory settings, no .blend file), then renders frames N..M
  (1-based, inclusive) as PNG to `DIR/frame_####.png`. Deterministic: the same frame gives the same pixels, on any
  machine, in any chunk, because the frames of one clip are rendered by many separate jobs and joined.
- 30 fps, 10 s = 300 frames, a seamless loop: frame 301 would equal frame 1. Camera moves and animated elements
  complete whole cycles (cyclic F-curve modifiers, or math on the frame number).
- Cycles on CPU, adaptive sampling, OpenImageDenoise, persistent data, motion blur (shutter 0.5), depth of field
  from a real camera, AgX or Filmic, a gentle grade; light paths tuned for speed.
- Assets only what the script models or generates: procedural materials, images it makes with numpy/PIL into its
  own folder, Blender's Sky Texture. Nothing downloaded.
- Colour as light, not paint: practical lights, LEDs, emissive strips, sky and reflections in cyan `#22D3EE`, azure
  `#3B82F6`, magenta `#D946EF`, amber `#F59E0B` and warm white, gold `#D9B13B` for the one thing that matters.
  Surfaces keep believable real-world colours (no green PCBs: black or deep-blue solder mask). No pure red or green,
  no neon bloom, no lens flares.
- No text, logos, readable labels, brand marks, flags or faces. People, if any, from behind, out of focus or as
  silhouettes. The outer 8% of the frame holds nothing essential. A calm, deliberate camera; nothing flashes.
- `meta.json`: `slug`, `key` (5 to 10 plain words for what is SEEN, unique in the catalogue), `says`, `topics`,
  `avoid`, `seconds` 10, `fps` 30, `loop` true, `samples`, `sec_per_frame_1080` (measured for one 1920x1080 frame at
  the final samples), `version` 3, `colours`. The catalogue takes `key`, `says`, `topics`, `avoid` and `colours`
  from it when the master is recorded.

## Rendering on GitHub

Run the `broll-blender` workflow (Actions, Run workflow). Inputs:

| input | default | meaning |
|---|---|---|
| `slugs` | `all` | slugs from `broll3d/`, separated by spaces or commas, or `all` |
| `res` | `2560x1440` | the size Cycles renders |
| `samples` | `64` | samples per pixel (adaptive sampling and the denoiser are on) |
| `chunks` | `15` | frames per render job: 300 / 15 = 20 jobs a clip |
| `upscale_to` | `3840x2160` | the master's size, scaled with lanczos; empty keeps the render size |
| `max_parallel` | `12` | render jobs at a time (at most 20) |

Jobs: **plan** (the matrix of `(slug, start, end)`; it also makes the `broll-v3` release when missing) →
**render**, one job per chunk (`pip install` of bpy from the pip cache, the scene renders its frames, ffmpeg encodes
them into a near-lossless segment: x264 crf 10, yuv420p, 30 fps; artifact `seg-<slug>-<start>`) → **assemble**, one
job per clip (joins the segments in frame order, checks they cover frames 1..300 exactly once, scales to
`upscale_to`, encodes the master with x264 crf 16 preset slow, yuv420p, faststart; checks that it lasts 10 s and how
far frame 300 is from frame 1, the loop seam; draws an 8-frame contact sheet; puts `<slug>.mp4` on `broll-v3`,
replacing the one there; artifact `check-<slug>` with the sheet and the checks) → **record**, once (the catalogue on
main: `python scripts/broll_publish.py --from-release v3`, then `scripts/broll_catalog.py`).

**Why 12 at a time.** The account runs at most 20 jobs at once across all its workflows. The show's own scheduled
workflows (the news watch, social posting, the release, the Sunday weekly render) must still find runners while a
clip renders, so the default leaves them 8. Raise it only when nothing else is due.

**Jobs and time.** Six clips at the defaults make 1 plan + 120 render + 6 assemble + 1 record = 128 jobs. The render
jobs run 12 at a time, so 10 waves. One job takes about 5 minutes of setup (runner, apt, bpy from the cache, building
the scene) plus 15 frames x the scene's seconds per frame at 2560x1440, which is about 1.8 x its
`sec_per_frame_1080` at the same samples. A scene at 60 s a 1080p frame: 15 x 107 s + 5 min = about 32 minutes a
job, 10 waves = about 5.5 hours, then about 10 minutes to assemble and record. A job may run 300 minutes, so a
chunk of 15 frames allows about 18 minutes a 1440p frame; slower scenes need smaller `chunks`. GitHub allows at most
256 jobs in one matrix: when a run would pass that (13 or more clips at 15 frames), the plan makes the chunks larger
and says so.

A failed chunk fails only its own clip's assembly (the missing frames are named); the other clips are still
published. Run the workflow again for that clip.

## Rendering on a machine

The machine shares 4 CPU cores with everyone: every render goes through the shared lock, one at a time, and never a
full clip there for look-development (the contract's machine discipline). A GitHub runner (4 vCPU) and that machine
are about equally fast, so a machine adds roughly one runner's worth of chunks. To give it a share:

```bash
python scripts/broll3d_local.py <slug> --start 286 --end 300 --upload      # waits for the lock, renders, encodes
```

It renders through the lock (`flock /home/user/broll3d/cycles.lock`, or `BROLL3D_LOCK`), encodes the same segment
format as a render job, and with `--upload` puts it on the `broll-v3-parts` release as
`seg-<slug>-0286-0300-2560x1440-s64.mp4`. A workflow run started afterwards with the same `res` and `samples` does
not render those frames again and joins the segment into the master. So: let the machine take a clip's last chunks,
upload them, then start the workflow for the rest.
