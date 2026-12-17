# Status history: 26 Oct to 17 Dec 2026

> Moved here on 2026-12-17, unchanged, when `docs/STATUS.md` became a short current page. Sections are in the
> order they were written, not by date; some describe things since replaced (the corner circle, the manual HeyGen
> route). For what is true now, read `docs/STATUS.md`.

> Newest first: read "Own-voice route" at the end and `docs/LESSONS.md` §8–9. The corner circle and
> the HeyGen render notes below are history; the founder reads the script himself (2026-11-08).

**Open test (founder 2026-12-16): S2E6 "AI rules in the Gulf" opens differently on purpose.** Both editions go hook →
first fact → welcome, so the first story starts at about 0:12 instead of about 0:40 (half the viewers had left by 0:36
on four episodes, `data/dashboard/first_minute.md`). The opening check and the critic will flag the welcome's place:
leave it. Compare its row in `first_minute.md` with the earlier episodes once it has 30 views, then decide the rule.

Where the channel stands, so any new session (cloud or on the founder's computer) picks up
here. Standards live in `CLAUDE.md`, `config/style_guide.md` and `config/visual_standard.md`.

## Done and working
- **Review panel on every episode script** (2026-12-13, `pipeline/scripting/council.py`, `council.md`, verdict on
  the review issue). Open for the founder: add `OPENAI_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY` (gh secret
  set) and then each provider's model id in `scripting.council.*_model`; until then those three show "not run".
  The x10 pass on drafts: `docs/X10_REVIEW.md`.
- **Pipeline end to end on GitHub Actions** (repo is public, so Actions minutes are free):
  ingest → plan → Jordanian script → critic → source map → director → (HeyGen render) →
  import → edit → cue cards → script-exact subtitles → preview.
- **Language:** Jordanian colloquial (urban Ammani); the critic enforces it.
- **Look:** face full-frame 10–20 %, tech/AI animation the house look, presenter in the corner
  circle for presence; Pixabay animations first, generated network animation as fallback.
- **Sourcing:** the source map checks the full article text the writer saw (the 1,500-character
  false alarm is fixed).
- **Presenter (2026-11-07):** the landscape look "Professional in blue shirt" (`1df5311275d0482cbe916ab841005526`,
  a photo look, 2752×1536) replaces the portrait twin "Sam -- 1" (`dd64d6001c4e41c5a91b2fb9eead42a6`). Jordanian voice
  clone `4c810d9c9906445f81dfd4f7d32259e0`, both in `config/settings.yaml`.
- **Secrets on the repo:** ANTHROPIC_API_KEY, YOUTUBE_API_KEY, HEYGEN_API_KEY, PIXABAY_API_KEY.
- **Render route:** manual (HeyGen web app on the monthly plan; API credits not bought).

## First full episode — 2026-W45 (2026-11-07)
- Rendered through the HeyGen connector from this chat: look "Professional in blue shirt",
  voice clone, Avatar III, 1080p, 8 min 57 s, 63 credits (`94712b9100228d97e2a8736f5bee467e`).
- Imported and edited (run 42393605088): transcript matches the approved script at 0.94,
  face 10 %, 82 shots, every visual made, 46 Pixabay clips. 1080p master `final_subtitled.mp4`
  in the `week-2026-W45` artifact; 720p preview on the `previews` branch.
- Founder review: lip sync off, words mispronounced or said twice, the corner circle looks wrong.
  The inspect report (issue #15) traced the speech faults to the written script: names written in
  both scripts were read twice, bracketed English glosses were read aloud, vowel marks were misread
  («بُعد» → «بوعد»), and G42 / Claude / HUMAIN were mispronounced.
- Fixed (2026-11-07): `speakable()` in `pipeline/script_format.py` now shapes the voice text only
  (paste pack and API): a name followed by its English spelling is said once, bracketed English is
  dropped, harakat except shadda are stripped, and `config/pronunciation.yaml` respells hard
  names. Subtitles keep the full written script. The corner circle is switched off.
- Lip sync: the edit takes video and audio from the same HeyGen file, frame-exact, so the drift is
  most likely the Avatar III photo-avatar engine. Compare the raw HeyGen render to confirm.
- Next: re-render W45 with the fixed voice text when credits allow, then upload.
- 2026-11-07 six-specialist review and ranked plan: `docs/REVIEW_2026-11-07.md`.
- W45 repair in progress: circle off, minimal face, re-voiced phrases and the Tencent correction
  (`reviewed/2026-W45/repairs.yaml`), on the existing render.

## Voice-first render — founder go-ahead 2026-11-07, measured the same day
- Speech (connector `create_speech`, voice clone): 20.6 s → 1 credit; 58.8 s → 3 credits ≈ **3 credits/min**,
  1 credit minimum per call. Word timestamps come back with the audio (no Whisper needed for timing).
- Avatar IV driven by our audio (`create_video_from_avatar` + `audioUrl`, photo look, 1080p): 20.6 s →
  **7 credits** ≈ 21/min (test video `ed4c026aba096782e42305365f197a08`).
- Per 9-min episode: narration ≈ 27 + face at open/sign-off only (~16 s) on Avatar IV ≈ 6 → **≈ 33 credits**,
  vs 63 for today's full Avatar III render, with better lip sync where the face shows.
- Repairs: batch every phrase into ONE speech call and cut it by the returned timestamps (`url#t=a,b`).
- **How to run it (built 2026-11-07, `pipeline/video/voicefirst.py`):**
  1. `output/<week>/voice_pack.md` (+ `.json`) comes with every script/score/polish/direct run, or run phase
     `voicepack` (it posts the pack on the review issue): ordered chunks `NN-face` / `NN-voice`; face chunks are the
     opening and sign-off, capped to `visuals.face_keep_seconds`; voice chunks ≤ `video.voicefirst.max_chars`.
  2. From chat (HeyGen connector): `create_speech` per chunk with the voice clone, text exactly as given (break tags
     kept); for face chunks also `create_video_from_avatar` with that `audioUrl`, Avatar IV, 1080p.
  3. Commit `reviewed/<week>/voice.yaml` (`<id>: {audio: <url>, duration: <s>, video: <url>}`; a voice chunk may be
     just its URL; ids must match the pack exactly), then run weekly-roundup phase `assemble`, this week: it joins
     the speech (0.25 s gaps) into `narration.wav`, builds `talking_head.mp4` with the face videos at their chunks
     (`face_spans.json`), and runs post-production with the face only on those spans.
- Founder decisions the same day: audience = enterprise leaders + broad audience + IT people/techies;
  repo stays public for now; music only if not licensed (we generate our own).

## English version: how to run (built 2026-11-07, `pipeline/scripting/translate.py`)
Same sources and shot plan as the Arabic week; only the words, voice, captions and on-screen text change.
A week folder ending in `-en` is English everywhere (`pipeline/language.py`): the English voice clone
`video.heygen.voice_id_en` (`e1412c88…`), Whisper in English, English pace (`words_per_minute_en`).
1. **translate** — weekly-roundup phase `translate`, week = the *Arabic* week (its script must be directed:
   run `direct` first if it has no shot markers). Writes `output/<week>-en/`: `script.md` (every marker kept in
   place and order — checked, one retry, else the phase fails), `plan.json` (English title / description /
   thumbnail), `items.json`, `critique.json` (one round, `config/critic_rubric_en.md`), `source_map.md`
   (gates assemble/import like the Arabic one), `heygen_paste.md`, `shotlist.md`; artifact `week-<week>-en`.
   Read `script.md` and `source_map.md` before going on; a hand-edited copy goes in `reviewed/<week>-en/script.md`.
2. **voicepack** — phase `voicepack`, week `<week>-en` → `voice_pack.md` with the English clone's id.
3. **From chat (HeyGen connector):** `create_speech` per chunk with the English clone; face chunks also
   `create_video_from_avatar` with that `audioUrl`; commit `reviewed/<week>-en/voice.yaml`.
4. **assemble** — phase `assemble`, week `<week>-en` → `talking_head.mp4`, then post (English captions).
5. **post** (re-run only if needed) → **preview** workflow with week `<week>-en`.
- Not covered for `-en` weeks: phases `script`, `polish` and `score` (they are the Arabic writer/critic);
  re-run `translate` instead. YouTube tags and hashtags in `publish` are still the Arabic ones.

## Earlier test week (2026-W43, folder `2026-W43-jo`)
- Approved script: `reviewed/2026-W43-jo/script.md` (one unsourced line removed by the founder).
- Paste pack for HeyGen: `reviewed/2026-W43-jo/heygen_paste.html` (5 scenes, copy buttons);
  the review issue #12 carries the same pack and the director's shot list (face 12 %, 75 shots).
- Next: founder renders the 5 scenes in HeyGen → run weekly-roundup with phase `import`, week
  `2026-W43-jo`, `video_url` = the HeyGen video ID or link → run the `preview` workflow.

## Built 2026-11-20 (founder: legal risk, account security, real photos)
- **Legal flags** (`pipeline/scripting/legal.py`): every source map gets a `legal.md`: allegations against
  someone on one weak outlet, buy/sell/invest imperatives, rulers/religion/state next to a negative claim, quotes
  without direct support. Shown on the Review issue; a render refuses while a major flag is unanswered in
  `reviewed/<week>/legal_ok.txt`. Flags, not legal advice. Breaking Shorts are not checked yet (no source map).
- **Security** (`docs/SECURITY.md`): `main` protected from force-push/deletion, every Action pinned to a commit,
  a daily channel-integrity check at 06:23 Gulf (`scripts/integrity.py`; baseline: 9 videos, @aithisweekme).
  The founder checklist in SECURITY.md (passkeys/Advanced Protection, managers, GitHub 2FA) is still open.
- **Visuals**: `[Visual: photo <subject>]` (licensed Wikimedia Commons photos, credited) and
  `[Visual: generated <scene>]` (own clips via reviewed/<week>/visuals.yaml; Higgsfield has 0 credits, so the
  founder makes them from the list in the Review issue). The shot list flags repeated stock and long digital runs.
  First used from W48.

## Built 2026-12-15 (founder: more real footage, map cards)
- **Wikimedia Commons video** as a third stock library (`visuals.stock.providers: [pixabay, pexels, commons]`,
  `visual_assets.commons_video_search`): no key, asked after Pixabay alongside a keyed library; reusable licences
  only, the file must name the place asked for; a used clip is credited like a Commons photo (author, licence) in
  credits.json and the description, and recorded in stock_used.json (`commons_<pageid>`) for the 4-week reuse rule.
  Not yet seen on a real render: this sandbox cannot reach Commons, so coverage of Gulf places is unmeasured.
- **Gulf map card** `[Visual: gulfmap <title> | <place> | …]` (`pipeline/post/gulfmap.py`): an outline of the
  peninsula and the Gulf, places lighting up in order, `A → B` links, edge arrows for places beyond the map.

## W51: 4K render moved to Friday 18 Dec (founder 2026-12-14)
- **No renders or voicing before Friday, drafts and voice listens included (founder 2026-12-16).** Collect the news until
  then; do not render for each new story. On Friday: the news update, one list of changes for the founder to choose from,
  one listen to the new lines, then one render with everything in it. This applies to every session.
- **Where the draft stands (14 Dec).** The latest 720p draft passed the second x10 pass (run 49366776734; PRs #348,
  #350, #352, #353). The only filler left is the presenter intro at 0:29, which the face clips fill.
- **Friday's scheduled run** (`weekly.yml` cron, 06:00 UTC = 10:00 Gulf) ingests the week's news and drafts a fresh
  script in `output/2026-W51/`. `reviewed/2026-W51/script.md` (the approved words) is not overwritten: compare the
  two, then change only the lines the founder picks.
- **New packaging (founder 2026-12-16, audio approved):** one-story title, a cold open that stays on the Anthropic delay,
  its question answered in the story, the host line at the start of his view, thumbnails ON HOLD (English) and
  «غير مؤكد» (Arabic) with the ring card as B. `meta.yaml` carries the English title for phase translate. The lines are
  voiced (run 49738689081); no render yet. This episode only: the show's rules are unchanged, so the opening check
  flags the host line's place. If Friday's news changes the lead, the title, thumbnails and opening change with it.
- **New B-roll for the refresh (16 Dec):** voice-ai-core, release-hold-gate, team-workshop, agent-training-room and
  share-order-book (refined) are in the clip library; name them by key for the lines they cover.
- **Opinion section confirmed** as written (founder 2026-12-16); the draft marker is out of the script.
- **Open for the founder:** notes on the draft. The photos stay as they are (founder 2026-12-16: group photos are fine
  for well-known figures).

## This week: a GITEX GLOBAL 2026 wrap-up video on Friday 11 Dec (founder 2026-12-08)
- **Dates:** GITEX GLOBAL runs in Dubai from 7 to 11 Dec: the Summit on 7 Dec at DWTC, then the expo from 8 to 11 Dec at Expo City.
- **The wrap-up:** a separate video, published Friday 11 Dec, GITEX's closing day. Sunday's W50 stays a normal weekly episode. The founder changed this on 8 Dec; it had first been planned as Sunday's episode.
- **Schedule:** the script is drafted Thursday evening and reviewed that night. On Friday morning: voicelisten, then the draft render. With the founder's OK, the final render and publish follow on Friday evening. The slots are English 17:00 and Arabic 18:00 Gulf (W50 went out so; the founder confirmed it for W51 on 14 Dec, replacing the 19:00 / 20:00 of 8 Dec).
- **News watch:** follows the GITEX press office, where releases are flagged on sight, and the wider #GITEXGLOBAL coverage, flagged when several outlets carry an announcement. These run as two `google_news_sites` searches, and GITEX is a watched name.
- **Breaking Shorts:** up to 3 a day until Friday 11 Dec 23:59 Gulf time (`breaking.event_limit`). After that it falls back to `max_per_day`, which is 2.

## After Sunday 13 Dec: savings merges and the previews cleanup (founder 2026-12-11)
- **Merge, one at a time with the full suite, after W50 is out:** `savings-claude` (only if the A/B critic score on W49
  matches the current critic), `savings-render` (lighter quick phases, shared face store), `savings-repo-size`
  (preview media to the `preview-media` release), `local-render`. Already on main: `savings-ops`, `savings-newswatch`.
- **Previews cleanup: APPROVED by the founder (2026-12-11)**, to run after `savings-repo-size` is merged and one real
  preview has landed its media on the `preview-media` release. Copy the media still in the `previews` tree to the
  release, then replace the branch with one parentless commit holding the text and pictures (keep `lab/`), pushed with
  `--force-with-lease`. Accepted cost: the branch history and every old `raw/previews/…` video or audio link stop
  working; only the latest preview per week survives. Plan in the `savings-repo-size` report (LESSONS 2026-12-11).

## Plan after Sunday 13 Dec: render on the founder's Macs (founder 2026-12-10)
- **Spare Mac** (2015 15-inch MacBook Pro, 4-core i7, 16 GB, latest macOS through OpenCore, new battery):
  - **Jobs:** the small scheduled runs (news-watch, social, release, channel) as a self-hosted runner.
  - **Docker Desktop** runs the Linux render image, so the founder never works in Linux.
  - **Automatic macOS updates off:** an update can undo OpenCore's patches.
  - **No sleep.** The Mac stays awake.
  - **GitHub fallback** when the Mac is offline.
  - **Time-critical first:** releases at set times are never queued behind news-watch.
- **Founder's M2 Pro** (14-inch 2023, 16 GB): the weekly 4K final, through one command the founder runs. It is not a runner.
  - It downloads the approved week's files, renders natively on Apple silicon with the same encoder and settings as GitHub, uploads the master, and release publishes it.
  - No API keys go on the laptop.
  - **Test first:** time one real episode against GitHub and compare the two side by side.
  - **Built 2026-12-11, not yet run on the Mac:** `docs/LOCAL_RENDER.md` holds the founder's steps.
    - One-time: `bash scripts/setup_local_mac.sh`.
    - Each week, step 1, on GitHub: phase `prepare`. It voices the week, buys the face clips and records the stock
      answers; it renders nothing.
    - Step 2, on the Mac: `.venv/bin/python scripts/render_local.py <week>`. It renders the 4K and uploads it to the
      draft release `final4k-<week>`.
    - Step 3, on the Mac: `... --publish`. It starts weekly.yml `publish` with `local_video=final4k-<week>`.
    - Backup: GitHub's own `final4k` works as before.
    - `scripts/publish_guard.py` refuses a second upload of a week, whichever route comes second.
- **Order:**
  1. Move the published media to separate public storage, since social posting fetches videos from public release links.
  2. Set up the spare Mac.
  3. Set up the M2 4K command.
  4. Make the repo private.
- **Why private matters here:** a self-hosted runner must never serve a public repo, and private Actions minutes cost money. Today's use is about 21,000 minutes a month, roughly $150–185 a month if private, most of which these steps remove.
- **Also after Sunday:** the nine quality-neutral savings from the 10 Dec reviews.
  - News-watch grouping speed-up
  - Job timeouts
  - Batch API for calls nobody waits on
  - Working prompt cache
  - Lighter quick checks
  - Shared face store
  - Health additions
  - Housekeeping
  - Repo size

## Open items for the founder
1. **Re-record avatar footage in landscape 16:9, mid-chest up** (the current avatar is portrait,
   so face shots show a narrow strip). Guide: `docs/recording_script.md`. Then update
   `video.heygen.avatar_id` in `config/settings.yaml`.
2. Render this week's episode in HeyGen (above).
3. Later: Google OAuth + YOUTUBE_REFRESH_TOKEN for publishing; X_BEARER_TOKEN (optional);
   native Ammani editor review (`docs/native_signoff.md`); decide whether the audience shifts
   from enterprise leaders to a broader Jordanian/Arab audience (planner prompt unchanged so far).

## HeyGen cost rules (audited 2026-10-26, Creator plan)
- Plan: Creator, $29/mo, 600 credits/month, renews on the 19th; unused credits roll over one cycle;
  no one-time top-ups on Creator (the only way to add credits is upgrading to Pro).
- **Motion engine is the cost driver.** Video look: Avatar III 4 credits/min, Avatar IV 31/min,
  Avatar V 48/min. AI Studio defaults to Avatar V, which is what made the October PDI videos cost
  ~48/min. Rule: one engine for the whole render (post-production cuts face and corner shots from the same
  presenter track, so engines cannot be mixed per shot). Avatar III by default, Avatar IV when the
  balance allows, never Avatar V. Layout Original, no background change.
- Avatar group default voice is now the Arabic clone `4c810d9c…` (it was the English clone).
  New AI Studio videos may open on another look, so pick the look named in `config/settings.yaml`
  (`video.heygen.look_name`) in every scene; the paste pack names it.
- Duplicate voice clones (`d6ee6521…` Arabic, `e1412c88…` and `9bc2309f…` English) are unused; left in place.
- Creative Studio on Creator: HeyGen Video model 0.24 credits/s (~14/min), renders the avatar in **16:9**
  (a landscape hero-shot workaround for the portrait avatar); images 2 credits each.
  Seedance, Veo, Wan, Gemini video models and Cinematic Shots are Pro only.
- Other rates (HeyGen help centre): Video Agent 80/min, translation 4–10/min, upscale 1–2 credits/s,
  Batch Mode / Video Podcast 3/min (whether the engine charge is added on top is unverified).
- Episode budget, ~8 min: all Avatar III ≈ 32 credits, all IV ≈ 250, all V ≈ 385.
  Monthly (~4.3 episodes): III ≈ 140–180 incl. hero shots and thumbnails (fits Creator);
  IV ≈ 1,070 (needs Pro above the 1,000 base tier).
- W43 next step: render on Avatar III (~32 of the 119 credits left) and judge the lip-sync quality.
- **Measured 2026-11-07, HeyGen connector (API-style render, not the web app):** W45, 5 scenes,
  8 min 57 s, photo look "Professional in blue shirt", Avatar III, 1080p → **63 credits
  (≈ 7 credits/min)**, nearly double the 4/min the web-app audit found. Budget connector renders
  at ~7/min; the web app may still be cheaper for the same engine.

## Ideas not built yet
- HeyGen's AI B-roll generator and Video Agent (web app only as far as known) for hero shots.
- Split-screen layout or tight crop for portrait footage, if re-recording is not possible.

## Useful commands
- Tests: `python -m pytest -q tests` (78 passing)
- Re-plan shots: weekly-roundup phase `direct`, week `<week>`
- HeyGen IDs: run the `heygen-assets` workflow
- Watchable copy of any week: run the `preview` workflow; the MP4 lands on the release `preview-media`
  (`https://github.com/wisamk-ctrl/ai-youtube-pipeline/releases/download/preview-media/<week>.mp4`, Shorts as
  `<week>-files.short_01.mp4`), the text files on branch `previews` (since 2026-12-11)

## Own-voice route (founder decision 2026-11-08)
The founder reads the script himself; no avatar, no lip-sync, no HeyGen credits.
1. Reading script: `reviewed/<week>/read_script.html` (phone-friendly; names written as said, no
   glosses or version numbers). W45's is ready.
2. He records the whole read as one audio file (phone is fine), optionally the opening and the
   sign-off as short landscape selfie videos, and shares links (Drive/Dropbox, anyone-with-link).
3. `reviewed/<week>/voice.yaml`: `narration: <link>` (+ optional `open:` / `close:` video links).
4. Run weekly-roundup phase `assemble`: talking head from his recording (selfie clips keep their own
   sound, so lips match; without them no face at all), then the normal edit. No speech repair runs on
   an own-voice recording.

### Script-guided edit (built 2026-11-12)
The own-voice edit now follows the approved script (`pipeline/video/guided.py`), so nobody lists stumbles by hand:
- a sentence said again → the later saying stays; doubled words and re-spoken names are cut;
- `pickups:` in voice.yaml = further files with sentences read again; each replaces its sentence in the main read;
- `narration:` may be a list of files read in order; `cut:` / `keep:` spans (first file's time) override the edit;
  `guided: false` switches it off.
- **How to run a recording:** commit the file(s) + `reviewed/<week>/voice.yaml` → weekly-roundup phase
  **`voicecheck`** (minutes: cleaned read + report, no video) → `preview` workflow with `what: voice` →
  `<week>-voice.mp3` (release `preview-media`) and `<week>-voice.md` (branch `previews`) → founder listens → phase `assemble`.
- The report lists every cut and the script passages the recogniser did not find (check by ear; a real misread
  is fixed with a pickup). W45 check: all 7 hand-found stumbles found, plus a retake at 6:03 and a swapped
  «Blackwell Ultra / Vera Rubin» at 8:45.
- Speed: one recogniser pass (large-v3-turbo) per recording, cached by file; captions reuse its words (no second
  Whisper pass); card clips are reused between runs (`card_cache/`).
- English W45: the founder reads `reviewed/2026-W45-en/read_script.md`. Before `voicecheck`, make that text the
  week's script (commit it as `reviewed/2026-W45-en/script.md`, run `direct` for `2026-W45-en`): the edit follows
  `output/<week>/script.md`, and `translate` wrote a different wording there.
- `ANTHROPIC_API_KEY` replaced by the founder 2026-11-12 (translate passed).

## Founder decisions 2026-11-15 (host bio, wider region)
- **Host bio:** `publish.host_bio_en` goes under the chapters in every English description. Founder
  confirmed: "25 years", and name the large companies (Microsoft, Oracle, TIBCO), not all five. Channel About text: founder pastes it in YouTube Studio.
- **In the video:** one line about the host in the Welcome section. For W46 it goes in with
  Wednesday's revision (the Nvidia earnings line), so narration is regenerated once.
- **Wider region:** Egypt and North Africa, Turkey, Pakistan are now ingested (AI-narrowed searches in
  `ingestion.google_news_sites`) and the editor mentions them only when the news is major. No quota.
  **Superseded 2026-11-20 (founder):** Africa and Türkiye each get a seat when they have AI news (`scoring.min_per_region`).

## HeyGen on the Pro plan: measured costs and decisions (2026-11-16)
- Account reads plan `pro`. Measured: paid voice `heygen-voice-1` 1 credit for 58 s; one Nano Banana 2
  image 3 credits; 5 s image-to-video at 1080p 4 credits; talking face about 7 credits per 21 s.
- Cinematic Avatar (Seedance 2) with the grey-hoodie look failed ("reference file could not be
  downloaded"), not charged. Not retried; founder to decide.
- **Founder decision:** the face appears at the opening, the sign-off and for 6-8 s at each story
  change (about 35-45 credits an episode), not full length. First month keeps credits for tests.
- Own generated clips for a shot go in `reviewed/<week>/visuals.yaml` (see `visual_assets.own_clips`).
- **Founder 2026-11-16:** narrate W46 on the paid voice model `heygen-voice-1` (about 10 credits an
  episode); up to about 50 credits of generated clips for W46's key shots. Cinematic Avatar failed
  with the blue-shirt look too (same "reference file" error, not charged): parked.

## Daily comment inbox (built 2026-11-16)
`inbox` workflow, daily 05:13 UTC: `pipeline/publish/inbox.py`, `scripts/inbox.py`, state in `data/inbox.json`.
YouTube and Instagram are read and answered (after the founder's `approve` on the Inbox issue); LinkedIn and
TikTok cannot be read by an app and are listed to check by hand. Likes are never automatic (no API). See
`docs/SOCIAL.md`. Open: founder to create the LinkedIn, Instagram and TikTok apps, in that order.
- **Brand (founder 2026-11-16):** the official logo and banner are the ones live on the YouTube channel
  (`assets/brand/channel_logo_800.jpg`, `channel_banner_2560x1440.png`; gold "AI THIS WEEK" in a ring). The
  generated bars logo (`logo_800.png`) and four symbol concepts were rejected. Use the channel logo on every platform.
- **Brand settled (founder 2026-11-16, option 2 of the last round):** royal violet, white and gold, Sora
  lettering. Source of truth `config/brand.md`. Cards, overlays, thumbnail, end card, Shorts cards and the
  English sting use it; `assets/brand/` has the new logo, YouTube banner and LinkedIn banner for the founder
  to upload. The earlier channel logo and banner are in `assets/brand/previous/`.
- **Presenter look (founder 2026-11-16):** look C, navy blazer over a white t-shirt in a bright studio with a
  violet glow (`assets/brand/presenter/look_c_navy_blazer.png`), wide format, replaces the grey hoodie. Made
  from the original avatar photo: the dark-studio looks A and B made him look older and were rejected.
  Rendered with `create_video_from_image` (the still, not a saved HeyGen look).
  Skin warmed on 2026-11-16 (the first render looked pale); founder approved the look for the W46 edit.
  For W46: render face chunks with `create_video_from_image` from this still, wide format, no side layout.

## Founder notes for future videos (2026-11-17)
- **Presenter look:** his shoulders are wider than the navy-blazer photo shows. Regenerate the look with
  broader shoulders (a more solid build), then re-test a speaking clip before any episode uses it.
- **Hand gestures:** some presenter clips should show hand gestures. The current look is cropped at the
  chest; this needs a wider framing (waist up) and a gesture-capable render. Needs a HeyGen credit test
  the founder approves first.
- **Clip endings:** the last moment of some presenter clips looks artificial. Trim the tail of each face
  clip (or ask for a longer clip and cut early) and check every clip's last second in the preview.
- **Shorts need a proper review before any go out:** listen to each one, not only look. W46-en faults:
  dead silence at the script's pauses, an opening that started on the episode's hand-over sentence.

- **Presenter look D approved (founder, 2026-11-17):** `assets/brand/presenter/look_d_navy_blazer_hands.png`, the
  hands-visible body with the original look C face pasted back unchanged (the AI edit had altered the face; the first
  file under this name was rejected). Use from W47. The face must never be regenerated: body edits only, face copied
  from look C. Still to do: a speaking test with this still, hand gestures now and then, natural clip endings.

- **Channel artwork (founder, 2026-11-17):** emblem logo `assets/brand/logo_800.png`; banners with the navy-blazer
  portrait in the emblem ring (`youtube_banner_2560x1440.png`, `linkedin_banner_2256x382.png`), built by
  `scripts/brand_banners.py <out dir> <portrait>`. The hoodie banner and the plain set are under `assets/brand/previous/`.
  YouTube banner is set by the `brand` workflow; profile pictures and the other channels are manual (no API).

- **W46-en is edited and checked, waiting for the founder's go-ahead to publish (2026-11-18).** Final run 44199645547:
  10:39, 4K master, three Shorts, thumbnail with the approved portrait. Title A and description from
  `reviewed/2026-W46-en/meta.yaml`. 15 of our own clips (`visuals.yaml`), 12 stock clips blocked by id. The Jensen Huang
  passage was corrected against Al Jazeera and TechCrunch (`sources_ok.txt`). After upload: set each Short's "related
  video" link to the episode in YouTube Studio (needs Advanced features; no API).

## Weekly timing (founder 2026-11-18)
The scheduled script run is **Friday 06:00 UTC (10:00 Gulf)**, moved from Saturday for a full day of slack.
Friday: script → founder review. Saturday: English, voice, render, upload (private/scheduled). Sunday 17:00 Gulf: public
(founder 2026-11-24: kept after weighing 07:00 and 15:00).
The chain (2026-11-19): reply `approve` on the week's Review issue → English version → voice, render, Shorts →
previews + a "ready" comment (and WhatsApp alert when set) → reply `publish` → unlisted upload, public at the
Sunday slot via the release gate → LinkedIn and Facebook episode posts (phase `announce`) once it is public.

## Handoff — 2026-11-19 (for a session on the founder's computer with the Chrome extension)
Working and automatic: news watch → breaking Shorts (approve with `post <week>` on the Breaking Shorts issue);
weekly script Fridays 10:00 Gulf → `approve` → render → `publish` → Sunday 17:00 Gulf → LinkedIn/Facebook at release;
Monday report with watch time and where viewers leave; daily comment inbox (now incl. held-for-review comments).
Open founder items, best done in the browser:
1. ~~YouTube Studio → Comments → Held for review~~: checked 2026-11-19, none held. The daily inbox now reads held comments.
2. ~~WhatsApp Channel "AI This Week"~~: created 2026-11-19, link set in `social.whatsapp_channel_url`.
3. Partnerships Gmail: `aithisweek.partnerships@gmail.com` created with forwarding to the founder (2026-11-19) and set in
   `publish.partnerships_email`. Line added to all 8 existing videos (run 44547065294, re-check 0 left). Media kit: `docs/media_kit.html`
   (private artifact https://claude.ai/artifact/DvpDDA8RBojD9JdU8ohkmR; founder approved 2026-11-19; numbers on request).
4. Meta (2026-11-19): Facebook Page "AI This Week" (profile.php?id=61596963440255; logo, cover, bio, YouTube link,
   partnerships email) and Instagram @aithisweekme (Creator) are made and linked. Blocked: the Meta for Developers
   sign-up needs phone verification and SMS codes to the founder's UAE number never arrive; Accounts Center now refuses
   the number ("try a different phone number"), likely a rate limit. Retry after a day, or verify with a card (founder
   enters it). Then: Business app, both products, redirect URI, secrets, `connect` (docs/SOCIAL.md, last section).
5. ~~TikTok~~ (2026-11-19): @aithisweek switched from a private to a public account (it was private, which is why
   "Everyone" was never offered); 6 Shorts set to Public (Jensen Huang was still in TikTok's content review).
   The duplicate ADNOC/G42 post from 17 Nov 9:19 pm stays private. Bio set (80-char limit): "AI news for the Middle
   East, every Sunday 17:00 Gulf time. Not financial advice." Display name "AI This Week" live (checked 2026-11-20);
   all 6 Shorts public incl. Jensen Huang (review cleared). Watch whether the next
   automatic post lands public now, or still private because the TikTok app is unaudited.

## Languages on YouTube (checked in Studio 2026-11-19)
- **Auto-dubbing is not available on this channel yet:** no setting under Settings → Upload defaults → Advanced, and
  no automatic dub appears on any video's Languages page (press reports say it reached all creators in Feb 2026;
  not so for this channel today). Re-check monthly.
- **Our own audio tracks ARE available:** Languages → Add language → Arabic → Audio → "Select File" (Studio only;
  YouTube's note: the track cannot be trimmed there and "should roughly align to the length of your video"). This is
  the route for an Arabic track in the founder's cloned voice on the English episode (one video, one view count).
- Per-language title, description, thumbnail and manual subtitles can be added in the same panel. English
  episodes now carry an Arabic title/description too (2026-11-20, `description._arabic_localization`): the Arabic
  plan's own title, hook and headlines, the sources and the Arabic disclaimer. Off switch: `publish.localizations: false`.

## Connected tools worth using (reviewed 2026-11-19, none adopted yet)
- **HeyGen video translation** (connector `create_video_translation`): verified on the current plan: Arabic (Jordan)
  and other Arabic dialects, Turkish, Urdu (Pakistan). Voice clone + lip-sync, or `translateAudioOnly` = just a dubbed
  track to add in Studio → Languages → Arabic → Audio. Cost unverified (help-centre figure ~4–10 credits/min).
  Next step when wanted: a 1-minute Arabic (Jordan) test on the NVIDIA episode (`startTime`/`endTime`).
- **Higgsfield TikTok publish** (`tiktok_prepare_publish`): public or draft posts from a verified source; needs a
  Higgsfield-hosted file and the founder's approval in a form each time, so manual only.
- **Bigdata.com monitors** (named-company news events), **Crustdata** (sponsor prospecting in MENA AI/cloud),
  **TinyFish monitors** (regulator/ministry page watchers), **Higgsfield virality predictor** (Short pre-check).
- Plugins offered: TubeAlfred (channel/SEO audits, comment leads), Arcmira (sponsor research on similar shows).

## Channel dashboard (2026-11-20)
- Page: https://claude.ai/artifact/DYVLTuaQmaQZcFALvYdwuP (private, Claude "Data" type). Pipeline map:
  https://claude.ai/artifact/2GKj3BCvWrB3UKsoHKYKj2 (source `docs/pipeline_map.html`).
- Numbers: `scripts/channel.py report` writes `data/dashboard/*.csv` via `pipeline/publish/dashboard.py` (tested in
  `tests/test_dashboard.py`); the channel workflow commits them, on manual runs too. Account states and notes that no
  API gives are in `dashboard.ACCOUNTS`: edit there when an account changes (e.g. Instagram/Facebook unblocked).
- Growth numbers (2026-12-08, `pipeline/publish/growth.py`, `tests/test_growth.py`; live behaviour unverified until
  a `channel` run): followers for Instagram and Facebook in `platforms.csv`, with a daily history in `followers.csv`.
  TikTok needs the scope `user.info.stats` (not in `connect.py` TT_SCOPES) and its secrets in `channel.yml`: empty
  until then. LinkedIn gives a profile no follower count: read by hand. YouTube thumbnail impressions and
  click-through are not in the Analytics API; they come from the Reporting API's bulk reach report (a job made on
  the first run, first files about 48 hours later), kept per day in `youtube_reach_daily.csv` and shown as
  `impressions` and `ctr_pct` in `youtube_videos.csv` and as "Click-through" in `packaging_feedback.md`.
- Sections (2026-11-20): needs you, YouTube cards, monetisation tracker (12-month watch hours vs 8,000, projected
  date from the last four weeks), week-by-week history, views by video (with Short origin), retention curve with
  chapters, audience by country and traffic source, channels, TikTok, pipeline health.
- Refresh: local scheduled task `ai-this-week-dashboard-refresh` (Mondays ~10:17 Gulf, Auto mode, runs only while the
  Claude app is open; if closed it runs on next launch) uploads the eleven files and repoints the datasets. TikTok Shorts
  (`tiktok_videos`) is a 20 Nov copy the task does not refresh: the TikTok app cannot read view counts.

## TikTok posting (2026-11-20)
An unaudited TikTok app may post only to private accounts, and @aithisweek is public. TikTok's app review would
likely be refused (it wants apps for many creators, with a full posting screen: no default privacy, unticked
interaction switches, consent line, preview), so `social.tiktok_mode: inbox` sends each Short to the founder's
TikTok drafts instead (`TikTok.post_video(mode="inbox")`). The Breaking Shorts issue shows the caption to paste;
in the TikTok app: tap the inbox notification, turn on the AI-generated label, paste, Post. Limit: 5 pending drafts
a day. Not yet confirmed on a real Short that drafts work for an unaudited app on a public account; if the next
one fails, upload by hand in TikTok Studio (done for the Anthropic IPO Short, 20 Nov).


## Story ranking (built 2026-11-22, for W48; plan `docs/plans/2026-11-22-news-ranking.md`)
The weekly job now stops after ranking the week's stories and waits for the founder before it writes the script.
- **Flow:** Friday job → ingest → `rank` → `data/ranking/<week>.json` committed → issue **"Ranking: <week>"** with
  every story's scores, reasons, gates and slot → the founder comments `/story <id> deep because <reason>` (or
  `quick`, `radar`, `short`, `drop`, `auto`; a story's number works in place of the id) as needed, then `approve` → the script job runs from the
  approved slots → the usual "Review: …" issue.
- **What is in code, not in the model:** the weights (decision ×3, regional consequence ×2, evidence ×1,
  tension ×1, max 21), the four gates, the named-actor test, the slots (3 deep, flex 2–4; 3 quick; 3 radar; the
  Africa and Türkiye seats), the Shorts picks, the order of the plan's segments.
- **Model:** Claude Haiku 5.5 for the 0–3 scores and reasons (`ranking.model`). No API key → keyword fallback,
  labelled on every story it judged.
- **Settings:** `config/settings.yaml` → `ranking:`. `require_approval: false` restores the old one-step run.
- **Locally:** `python run_pipeline.py rank --week <week>` writes `output/<week>/ranking.md`.
- **Shorts candidates are listed, not yet made:** the ranking names up to three (breaking context, evergreen
  explainer, best moment) with their fact, implication and question. Making an explainer Short from a candidate
  is not built; breaking Shorts still come from the news watch (`pipeline/breaking.py`).
- **Dry run on 2026-W47 (2026-11-22, keyword fallback, no API key on the Mac):** 3,431 scored items → 20 stories.
  Deep: SDAIA's AI year in Saudi universities (18/21), the NSA outage at a Middle East facility (18), Anthropic's
  Wall Street debut (16). Quick: MGX and the Anthropic IPO (17), a Claude Code release (15), an African-markets
  piece (Africa seat). The Haiku judge has not run on live data yet: the first W48 run is its first real test.
- **Second round, 2026-11-23, from that dry run (PR after #62):**
  - Three rules in code, for either judge: a headline made only of general words ("Artificial Intelligence") is
    not a story; a buy-or-sell headline is on the kill list and never reaches the radar or the Shorts; a routine
    version release fails the depth gate and never reaches the radar. `/story <id> radar because …` overrides.
  - A story's own article is always first among its articles. It had been pushed out by higher-tier outlets,
    so the MGX story's link and its named-actor test both read another article (17/21 then, 21/21 now).
  - The Ranking issue opens with **Before you approve** (rough-scores warning, stories that outscored one in the
    episode, stories that turn on the same company, seats), then the episode in running order with a link, the
    scores and the model's reasons per story and the run time of the deep and quick slots, then the commands.
    The full score table and every reason are folded at the bottom.
  - W47 again, keyword fallback: deep MGX and the Anthropic IPO (21), Microsoft's outage warning (17), Anthropic's
    Wall Street debut (16); quick the Riemann claim (16), the Africa seat (11), the Türkiye seat (8).
- **Known limits:** with the keyword fallback one event under two headlines is only pointed at, not joined (W47:
  MGX and the debut); the Türkiye seat's region comes from the outlet, not the story.
- **Ease of use, 2026-11-23 (third round):** every story has a number and commands take it
  (`/story 7 quick because …`); several commands fit in one comment and numbers mean the list as shown; plain
  `approve` works. The issue opens with a verdict line ("Ready to approve" or "N things to look at") and the run
  time against `scripting.target_minutes`. After a command the bot replies with what moved and replaces the
  issue's body, so the issue is always one current list. Flags are grouped, commands sit in copyable blocks,
  scores show as strips (numbers stay in the folded table), the judge's one-sentence `summary` leads each story
  with the headline as the link, and the left-out list shows its five highest. Not yet run on GitHub.

## Where a release goes (checked 2026-11-23; table in `docs/SOCIAL.md`)
- The reply to `publish` now lists, per platform, what happens to the episode and to the Shorts, from
  `pipeline/publish/release_status.py`. Not yet seen on GitHub: its first real run is the next `publish`.
- **For the founder:** WhatsApp alerts are off until `WHATSAPP_PHONE` and `CALLMEBOT_APIKEY` are set. Facebook
  gets the episode as a link post and no Reel has posted there. Instagram has posted one Reel; the rest were
  skipped and the cause is not investigated. W45-en Shorts #2 and #3 still wait for approval.
- **Decided by the founder, 2026-11-23:** Instagram and TikTok captions stay without the WhatsApp link (he
  adds it to the two bios by hand); weekly Shorts stay off and the two W45 entries were marked skipped; a region
  seat takes a quick slot only from 11/21 up, a weaker one gets a radar line.
- **WhatsApp (founder 2026-11-28):** the WhatsApp Channel is no longer promoted and its link left the captions;
  captions point to Instagram and TikTok instead (`social.follow`). WhatsApp stays only for the founder's own
  status, by hand from the "WhatsApp kit" issue. WhatsApp alerts are dropped (CallMeBot was full).

## Evergreen release calendar (founder 2026-12-14; replaces explainers/RELEASE_PLAN_2026-12-08.md)
- **Every Thursday, both editions together:** English 17:00 Gulf, Arabic 18:00 Gulf, from Thu 17 Dec. The Arabic is
  voiced in the trained ElevenLabs voice and heard by the founder first; the founder tops up ElevenLabs credits for
  the first one (about 19,000 a 20-minute episode; the plan resets on 20 Dec).
- **Order:** AI in the Gulf first (the topics that perform best on Instagram), then For decision makers, then AI Explained.
- **Credits (founder 2026-12-15):** the Arabic S2 ep 6 listen file waits until W51 is finished (ElevenLabs resets 20 Dec;
  W51's Friday changes and the Arabic Shorts come first). A reminder fires Sun 20 Dec 19:00 Gulf.

| Thu | Episode (English 17:00, Arabic 18:00) |
|---|---|
| 17 Dec | S2 ep 4 Sovereign AI |
| 24 Dec | S2 ep 5 Gulf data centres |
| 31 Dec | S2 ep 6 AI rules in the Gulf |
| 7 Jan | S2 ep 2 Who runs AI in the UAE |
| 14 Jan | S2 ep 3 Saudi Arabia's build-out |
| 21 Jan | S2 ep 1 Arabic AI models |
| 28 Jan | S2 ep 7 Beyond the UAE and Saudi Arabia |
| then | S3 ep 1-5, then S1 ep 1-7 |

## Evergreen explainers (2026-11-30)
- **Series 2 "AI in the Gulf" (7):** council-reviewed scripts in `explainers/series-2-ai-in-the-gulf/`, render folders
  `reviewed/2026-s2e0N-*-en/`. Second drafts (720p, no faces) of ep 2, 4, 6 are on the `previews` branch; ep 1, 3, 5, 7
  wait for the founder to hear their `voicelisten` audio (`listen-<week>` releases). Packaging and calendar proposal:
  `explainers/series-2-ai-in-the-gulf/PACKAGING.md`. Leader photos: `config/photo_pins.yaml` (unpinned leaders get a
  name card).
- **Series 1 "AI Explained" (7):** council fixes applied with defaults; first drafts of all 7 on `previews`.
- **Series 3 "For decision makers" (5):** research and critic-scored scripts in
  `explainers/series-3-for-decision-makers/` (critic minimum 8–9). Untraced lines in each `source_map.md` are
  definitions, first-person views or figures that do trace to `research.md`. Council review applied 2026-11-30 (`REVIEW.md`); critic 8–9 after it, no major issues.
- **Stock filters:** `STOCK_RULES` in `pipeline/post/visual_assets.py` re-picks cached stock whenever the NEVER list
  changes, so the next render of any draft drops the cartoons, chalkboards, calligraphy, flags, mannequins and synthwave.
- **Arabic explainer voice (founder 2026-12-12):** the trained ElevenLabs voice for all 19; the HeyGen voices "don't
  sound Ammani", even after the word fixes. No plan upgrade: the 20,454 credits left until the 20 Dec reset go to the
  W50 and W51 Arabic weeklies and the Arabic Shorts first. Gulf 1 (~19,000 characters) is voiced after the reset,
  heard by the founder, then the other 18 at about 8 a month next to the weeklies. Do not voice an explainer before then.
- **Open for the founder:** notes on all drafts; OK on Gulf 1/3/5/7 audio; shorter voice blocks (yes/no); AI Explained
  defaults (QNB name, release order, "Teams I've seen…" line, a benchmark episode); Gulf packaging and calendar;
  council pass on series 3.

## Explainers update (2026-12-01)
- **Look:** explainers use the "Paper" theme (`config/themes/paper.yaml`, picked per week in `pipeline/post/theme.py`),
  end card "More explainers on the channel"; charts from `reviewed/<week>/charts.yaml` (timeline, map).
- **S2 ep2 (UAE):** five new passages, two maps and two timelines, no royal names, hook "closely linked", Etihad and
  Emirates photos for the airline comparison. Clean 720p draft on `previews` (2026-12-01).
- **Rules added:** every visual relates to the line under it (CLAUDE.md); no looser stock searches by default
  (`visuals.stock.broader_search`); no "not my employer's" line (the host is not employed); no royal names unless essential.
- **In progress:** 720p drafts of S2 ep 1, 3-7 and S3 ep 1-5 (founder go-ahead 2026-12-01).

## Explainers, 5 December 2026
- **Review applied** to S2 ep 1, 3-7 and S3 ep 1-5 (`explainers/REVIEW_2026-12-03.md`), lines named there only. Stale
  facts re-checked on official pages: Microsoft and AWS Saudi regions and Copilot UAE processing not confirmed open
  ("As of early December, we found no official confirmation…"); Fanar 3.0 "in progress" on fanar.qa; the OECD brief
  on AI and jobs published 1 Dec 2026 (S3 ep 5 rewritten to it). S3 ep 4's EU AI Act passage cut: Article 4 was
  amended in July 2026 and the line no longer matched the official text.
- **Founder 2026-12-05:** "conflict" cut from the S2 ep 5 JLL line; S3 ep 5 closes "That closes AI for
  Decision-Makers" (any release order); the loose Dubai-survey sentence cut from the S3 ep 4 hook. Explainers go to
  **about 20 minutes** (~3,000 words) with more explanation, pilot S2 ep 6 first; Arabic versions come after the
  English is lengthened. Still open: S2 ep 3 Capitol card, ep 4 second Seloom photo,
  ep 6 Dubai skylines, ep 7 MGX unexplained (no replacement in the review); S2 ep 4 timeline chart still to add.
- **Re-check on recording day:** Stargate UAE's first 200 MW, S2 ep 6 Executive Regulations ("as of 26 November").
- **All 19 lengthened to ~20 minutes (2,860-3,190 spoken words), 5 December** (founder: "about 20 minutes, more
  explanation"): worked regional examples (said on air to be made up), the why behind facts, misconceptions, unused
  research. Every added sentence then checked against its items by a default-refute pass (~70 fixes, a few cuts:
  stale tenses, widened claims, instructions to the viewer, survey-number lists, the s1e07 hot-dog example, the s3e05
  royal-name lines). `series.yaml` minutes: 20. S1 scripts stay undirected (visuals added at render).
- **Founder 2026-12-06 ("fix them all"):** S2 ep 4's restaurant analogy replaced by a house and its power
  supplier (view ends "The team that knows how to build is what lasts"); S2 ep 4 now says "about 15,000 local
  specialists and about 5,000 experts" (the strategy document), matching S2 ep 3's "more than 20,000"; S2 ep 7's
  Jordan line kept; every made-up organisation is said on air to be made up ("Picture a made-up bank in Riyadh…").
- **Earlier judgement calls (now settled above where named):** S2 ep 4's restaurant analogy (old lines 77, 81-82, 578);
  S2 ep 3 "more than 20,000 specialists" vs S2 ep 4 "about 15,000" (both sourced, different documents); S2 ep 6
  "think of an embassy" analogy; S3 ep 4 "So penalties were real, and the use was still widespread"; S2 ep 7 Jordan
  line now "The 62 per cent figure counts both groups together"; the made-up examples that open with "Picture…".
- **Consistency and logic pass, 6 December** (founder: "x10 consistency, logic"): every episode read end to end
  (terms explained before use, dangling "it/he" fixed, events in time order, bottom lines matching chapters); one
  owner episode per repeated concept with short back-references elsewhere; house style (per cent, "12 May 2025",
  "10 billion dollars", full titles at first mention, made-up examples said to be made up). A cross-series ledger of
  ~78 shared facts found 10 contradictions, all fixed against the items (Abu Dhabi strategy 13 billion dirhams not
  dollars; Anthropic round May 2026; Saudi 20,000 specialists and experts; GB300 chips not systems; G42's 270 days;
  ALLaM already on Azure; METABRAIN 250B at launch; India supercomputer Feb then May 2026; Qatar Copilot users).
  View openers keep "legal" where they had it.
- **Next:** `voicelisten` on all 19, then fresh 720p drafts, then the Arabic versions.

## 3 December 2026
- **Posted today (hand-made, founder's word):** AWS and Anthropic on-premises, Gemini 4 Live. **Held on issue #37 for
  `post`:** CellGemma (shots 6-7 now cards), Amazon Ergo, Groq's new chief, and the GITEX preview
  (`2026-11-26-brk-gitex-preview-en`).
- **GITEX preview, open with the founder:** whether "JY-tex" sounds right (listen-first audio on the
  `listen-2026-11-26-brk-gitex-preview-en` release), and the logo: no GITEX logo on Wikimedia Commons, so either the
  founder supplies the official file (an exception to the no-press-kit rule) or the 2022 Commons floor photo is used.
- **News watch:** differently worded headlines of one story are now joined (`news_watch.word_score`).
- **Explainers:** all eleven scripts reviewed line by line, nothing changed yet: `explainers/REVIEW_2026-12-03.md`
  (must-fix items in every episode but S2 ep 7 and S3 ep 4; stale dates on the Microsoft and AWS Saudi regions and Fanar 3.0).
- **W49 (Friday 4 December):** plan is to write the script in the chat session after the ranking, and commit it as
  `reviewed/2026-W49/script.md` and `reviewed/2026-W49-en/script.md`, so the pipeline's writer, critic and
  translation calls are not needed. With the `-en` folder in place, `approve` on the Review issue goes straight to the render.
- **API credit:** topped up 2 December; the founder's Claude plan was refreshed 3 December, the API balance was not.

## Arabic twin of every breaking Short (built 2026-12-06, founder-approved the same day; not yet run on GitHub)
- `pipeline/breaking_ar.py`: right after the news watch drafts an English breaking Short, the checked draft is translated
  line by line into `reviewed/<date>-brk-<slug>-ar/`: spoken Ammani (style guide injected, «هلّأ» not «هسّا»), and MSA
  for everything read as text (captions in `captions_msa.txt`, card words, title band, hook, question, LinkedIn). Same
  shots (clip keys, photo subjects, figure digits), same `items.json`; `speech.yaml` voices it with the trained
  ElevenLabs voice (eleven_v4) inside `eleven_tts.budget_check`. Mechanical checks plus a second-model fidelity check
  (nothing added, dropped or changed); a twin that fails twice is skipped and the English Short goes on alone.
  Off switch: `breaking.arabic_twin.enabled`.
- The news watch renders both (weekly `assemble`, never with `eleven_ok`). The Arabic render refuses to fall back to
  HeyGen and stops before any credit if the MSA captions do not match the script; its captions are the MSA lines.
- Posting: the Arabic twin **never posts on its own** (`breaking_auto`): the founder listens to it on the Breaking
  Shorts issue and replies `post <id>-ar`. It is queued `stagger_minutes` (60) after the English Short and
  `social.post_due` holds it until the English one is approved and that hour has passed; the hourly social run posts
  it on the same five platforms, with Arabic and English hashtags (`social.hashtags_ar`, `linkedin_hashtags_ar`).
- About 350–550 ElevenLabs characters per Arabic Short (≈400 typical; measured from the last 30 English Shorts' length
  and W49's Arabic/English ratio); a later fix re-voices only the changed sentences.
- Open for the founder: an Arabic spoken outro (none yet, the English one is English); whether on-screen cards should be
  MSA (built so) or Ammani like W49's cards; whether `post <id>-en` should also approve the Arabic once heard.

## Spend guards (built 2026-12-09, founder-approved the same day; not yet run on GitHub)
Why: Claude's API credit ran out on 1 December and again on 5 December, and HeyGen's API wallet on 7 to 9 December.
Each time the runs looked fine: 56 news-watch runs stayed green while every draft crashed on "credit balance is too
low", and failed renders bought the same speech and face clips again on the next run.
- **Loud failures.** Every workflow runs its steps with `bash -eo pipefail` (`defaults: run: shell: bash`). Billing
  answers (Claude's "credit balance is too low", HeyGen's 402 `insufficient_credit`, a budget stop) are no longer
  swallowed by the "the check did not run" catch-alls (`budget.is_billing_error`, `reraise_billing`). Every Claude job
  first asks the smallest model for one token (`budget.canary`): the news watch (when it has a story to draft), the
  weekly script and render phases, explainer-scripts, the inbox and the daily health check. An empty balance fails the
  job at once with a plain line saying where to top up. news-watch, weekly-roundup and inbox now alert the moment a
  run fails (health.yml), and the HeyGen wallet warning is at $15.
- **Never paying twice.** Each sentence voiced (HeyGen and ElevenLabs) and each face clip bought is kept in a store in
  the week's folder and on the week's `voice-<week>` GitHub release, saved as soon as it is bought, also when the run
  then fails, and read back by the next run. Face clips are keyed by the line's text, the picture and the engine (not
  the audio link), and each is copied once to the release, so its link never expires and it is never bought again.
- **Budgets.** `budget:` in `config/settings.yaml`. Claude: a cap per run by kind (news-watch $0.50, render $1.50,
  script $10, translate $3, explainer $4 per episode, inbox $0.30) and $15 a day for all jobs together, read from the
  ledger `data/spend/anthropic/<day>/`. HeyGen: before a render buys anything, its speech and face clips are priced and
  checked against the wallet (×1.25), $8 a run and $15 a day; every speech call and face clip is checked again before
  it is sent.
- **How to approve a run over a limit.** The run stops before the call, fails (the alert carries the message) and names
  the number, for example `claude_ok=12.50` or `heygen_ok=10.40`. Run the same workflow again with that input:
  weekly-roundup has `claude_ok` and `heygen_ok` (beside `eleven_ok`), news-watch, inbox and explainer-scripts have
  `claude_ok`. Nothing is approved automatically, ever.
- **HeyGen speech is now voiced sentence by sentence** (as ElevenLabs since 6 December): a one-line fix or a tone change
  on one stretch re-voices only those sentences; the sentences are joined with 0.12 s gaps into lossless WAV.
- **Smaller:** the director's shots are kept per undirected script (`director_cache.yaml`), so assemble or voicelisten
  on a hand-edited script does not ask again; the explainer scripts, the inbox, the carousel and the newsletter now log
  what Claude cost, and a failed run still writes `usage.json`; a breaking story is written down as tried before its
  draft is paid for.
- Not verified without a live run: the release upload and read-back of the stores on GitHub, the first full HeyGen
  voicing by sentence (about 200 requests for an episode at HeyGen's 30 a minute), and the render cap (the visual
  check's cost on a full episode has not been measured; $1.50 is an estimate).
