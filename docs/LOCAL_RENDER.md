# The 4K final on your Mac

*Founder decision 2026-12-11. This is for the 14-inch MacBook Pro (M2 Pro, 16 GB). GitHub stays the backup.*

The Mac renders the week's 4K final. GitHub still does the parts that cost money, because the keys stay on GitHub
and none go on the laptop. GitHub also publishes the video, so the release time, the announcement and the Shorts work
exactly as before.

**Each week**
1. **GitHub prepares the week.** It voices the week and buys the face clips, and renders nothing. See "Each week" below.
2. **The Mac renders it.** One command.
3. **You watch the file on the Mac.**
4. **You publish it.** Another one-line command.

---

## One-time setup (about 30–45 minutes, most of it downloads)

Open **Terminal**: press Cmd+Space, type `Terminal`, press Enter. Paste each block, press Enter, and wait for it to
finish before you paste the next one. When Terminal asks for your password, type your Mac login password. It shows
nothing while you type.

**1. Homebrew** (the installer for the tools; skip if you already have it):

```
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

When it finishes, it prints two lines under "Next steps". Paste those too. They usually look like this:

```
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
eval "$(/opt/homebrew/bin/brew shellenv)"
```

**2. Sign in to GitHub** (a browser window opens; sign in with the account that owns the channel's repository):

```
brew install gh git
gh auth login -h github.com -p https -w
gh auth setup-git
```

**3. Download the project** (to a folder called `ai-youtube-pipeline` in your home folder):

```
git clone --filter=blob:none https://github.com/wisamk-ctrl/ai-youtube-pipeline.git ~/ai-youtube-pipeline
```

**4. Install everything the render needs, then test it.** This step installs ffmpeg, Python 3.12, the fonts,
Chromium and the caption models, then makes a 6-second test video:

```
cd ~/ai-youtube-pipeline && bash scripts/setup_local_mac.sh
```

It ends with **"All set."** and **"Ready."** If it prints **PROBLEM:** instead, send that line to Claude.

You can run step 4 again at any time. It only does what is missing.

---

## Each week

### A. On GitHub: prepare the week (a few minutes)

Do this once you have approved the script (the words are final).

Go to **Actions → weekly-roundup → Run workflow**, then set:
- **phase:** `prepare`
- **week:** the week's folder, for example `2026-W50` or `2026-W50-en`

Then press **Run workflow**.

The run voices any line that is not voiced yet. It buys the face clips, which may cost a few dollars on HeyGen.
`heygen_ok` approves a run over the limit, as for any render. The run saves everything on the week's `voice-<week>`
release and renders nothing. When it is green, the review issue says **"Ready for the Mac"**.

If you change the script after this, run `prepare` again. The Mac refuses a script that `prepare` has not seen.

### B. On the Mac: render (about 1 hour, an estimate; see "Not checked yet")

Open Terminal and paste the line below, with your week in place of `2026-W50`:

```
cd ~/ai-youtube-pipeline && .venv/bin/python scripts/render_local.py 2026-W50
```

Leave the Mac plugged in. It stays awake by itself while the command runs, even with the lid open and the screen
off. Don't close the lid.

The command does the rest in order:
1. It updates the project from GitHub.
2. It downloads the week's kit, a few MB.
3. It renders the 4K video.
4. It uploads the video to a private draft on GitHub. Only you can see it there.

When it finishes, it prints **NEXT:**.

- **If it stops** with **"Local render stopped: … would have to be bought"**, the week needs something only GitHub
  can buy. Run step A again, then the same command.
- **If it stops in the middle** (network, sleep): paste the same command again. Everything it made is kept.
- **If the upload failed** and the video is finished, upload it again without re-rendering:

  ```
  .venv/bin/python scripts/render_local.py 2026-W50 --upload-only
  ```

The video is at `~/ai-youtube-pipeline/output/2026-W50/final_subtitled.mp4`. Open it in Finder and watch it.

**The Mac's final is not visually checked on the Mac.** On GitHub a model looks at a frame of every shot beside its
line (the visual check). That check costs money and needs a key, and the Mac holds none (the command also drops any
key your shell has, the model's key included), so on the Mac it is written down as "did not run" and nothing is
flagged. Your own watching in this step is the only check of the picture before it is published.

### C. Publish (after you have watched it)

```
cd ~/ai-youtube-pipeline && .venv/bin/python scripts/render_local.py 2026-W50 --publish
```

GitHub then publishes your Mac's video with the usual steps: the YouTube upload at the release time in `meta.yaml`,
the chapters check, the LinkedIn and Facebook posts, and the Shorts. Watch it under **Actions**. The run is named
**"publish week=2026-W50 local"**.

Run step C **at least 1 hour before the slot** (GitHub's publish run downloads the video and uploads it to YouTube),
and start step B early enough for the render and its upload to finish before that. Do not also reply `publish` on
the review issue for this week: that reply starts GitHub's own 4K render.

---

## GitHub as the backup

If the Mac is off, broken or too slow, everything works as before. Reply `publish` on the review issue, or run
`assemble` with `final4k`, and GitHub renders the 4K itself and publishes it.

**One episode is published once.** Whichever of the two publishes first wins. The second publish run stops with
**"Refusing to publish … again"**, which you can see on the review issue. Neither the Mac's command nor GitHub's
chain uploads a week that `data/releases.json` already lists.

To upload a corrected episode on purpose, run `publish` with **publish_again**, as before. The earlier video stays as
it is.

## A draft on the Mac

To render a quick 1280x720 draft with voice and pictures but no face clips:

```
.venv/bin/python scripts/render_local.py 2026-W50 --draft
```

The draft is not uploaded.

## What is the same as GitHub, and what is not

**The same:**
- **Code and settings.** It is the same code and the same assemble path as GitHub's `final4k`.
- **Encoder.** The same encoder (libx264) with the same preset and quality settings.
- **Purchases.** The same voice, face clips and director's shots: the ones bought on GitHub.
- **Stock clips.** The same stock answers, recorded by `prepare`.
- **Caption model.** The same caption model sizes.

**Not byte-identical:**
- **Tool versions.** ffmpeg, x264 and Chromium are other builds on macOS than on GitHub's Linux machine.
- **Fonts.** The fonts are the same families from Google's font repository. They are not the exact files of
  GitHub's render image.
- **Captions.** The caption model runs on a different processor, so a caption's timing can differ by a fraction of
  a second.

The picture should look the same. That has not been compared side by side yet (see below).

There is no Apple hardware encoder option. It was measured on this Mac on 2026-11-30: slower than libx264 at 4K,
and lower quality.

## Not checked yet

The first real run will show these:
- the setup on the Mac itself;
- the render time;
- the upload time;
- a side-by-side comparison with GitHub's 4K of the same week.

Until that comparison is done, keep GitHub's 4K as the default for a week that matters. Try the Mac on a week with
time to spare.
