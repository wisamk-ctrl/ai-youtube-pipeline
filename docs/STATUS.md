# Status — 17 December 2026

One short page: what is scheduled, what is in progress, what waits on the founder. Standards and working rules are in
`CLAUDE.md`; past faults in `docs/LESSONS.md`; the older record of how each part was built is `docs/STATUS_HISTORY.md`.
Keep this page short: when something here is finished, replace it, do not add below it.

## Schedule

| When (Gulf time) | What | State |
|---|---|---|
| Thu 17 Dec, English 17:00, Arabic 18:00 | S2 ep 4 Sovereign AI | Queued on YouTube: English `pNq31I-gyOw`, Arabic `yHl2aeQ2C6Y` |
| Fri 18 Dec | W51 news update, then one render | On hold until Friday (below) |
| Sun 20 Dec, English 17:00, Arabic 18:00 | W51 weekly episode | Script approved; the render waits for Friday |
| Thu 24 Dec | S2 ep 5 Gulf data centres | Queued: English `F-tgBjSeS3s`, Arabic `OrXqHOXCzbs` |
| Thu 31 Dec | S2 ep 6 AI rules in the Gulf | 720p drafts rendering on 17 Dec (below) |
| Thu 7 Jan onwards | S2 ep 2, 3, 1, 7, then S3 ep 1-5, then S1 ep 1-7 | Titles and thumbnails updated 16 Dec; not voiced |

Evergreen explainers go out every Thursday, both editions (founder 2026-12-14). `data/releases.json` is the record of
what is queued and released.

## In progress

- **W51: no renders or voicing before Friday 18 Dec, drafts and listens included (founder 2026-12-16).** Collect the
  news until then. On Friday: the news update, one list of changes for the founder to choose from, one listen to the
  new lines, then one render with everything in it. `reviewed/2026-W51/script.md` holds the approved words; Friday's
  scheduled run writes a fresh draft to `output/2026-W51/` and does not overwrite it. A reminder fires Friday 09:00.
  The publish reply starts the 4K render, so it is needed about 3 hours before the slot.
  On 17 Dec the founder approved two changes from `reviewed/2026-W51/friday_candidates.md`, now in `script.md`: the
  Azure cause (Microsoft's own security scan) and the four-state lawsuit against nine AI labs. They are voiced in
  Friday's single listen.
- **S2 ep 6, an opening test (founder 2026-12-16).** Both editions go hook → first fact → welcome, so the first story
  starts at about 0:10 instead of about 0:40. On four episodes half the viewers had left before the first story
  began (`data/dashboard/first_minute.md`). The opening check and the critic flag the welcome's place: leave it. When
  the episode has 30 views, compare its row in `first_minute.md` with the earlier ones, then decide the rule. The
  founder heard the new opening on 17 Dec and asked for the 720p drafts; face clips and the final come after their notes.
- **Article fetch, measured before buying a scraper (founder 2026-12-18).** The fetcher gets the article for about
  59% of the Google News items it tries (143 of 240 on 4 and 11 Dec). Each run now logs `Article misses:` by reason
  (`no text` = paywall or script-built page, `http 403` = blocked, `unresolved`, `timeout`). After a week of logs:
  if blocked and script-built pages outside paywalls are a large share, trial Firecrawl for those misses only
  (about $19 a month for 5,000 pages); paywalls stay out of reach either way.
  Interim read (34 news-watch runs, 18-21 Dec): 979 of 2,104 fetched (47%). Misses: blocked (403) 23%, page without
  text 21%, unresolved 4%, paywall (401 or a known paywall) under 10%. The biggest losses are our regional sources:
  WAM and SPA (no text in every run: script-built pages), Arab News and Al Arabiya (403), Arabian Business (405).
  So most misses are recoverable by a real-browser fetch, not lost to paywalls. Decision (2026-12-21): TinyFish, not
  Firecrawl. It is already connected, read 4 of 5 missed regional pages in a test (SPA, Arab News, Al Arabiya,
  Arabian Business; WAM still empty), and costs $0.001 a page past a free daily allowance, against Firecrawl's $19 a
  month. It runs as a fallback for the misses only (at most 40 a run, never a 401 paywall) once the founder adds the
  `TINYFISH_API_KEY` secret (agent.tinyfish.ai/api-keys). Then read the `missed pages read by TinyFish` log line.
  Live 2026-12-21 (key added; first run): TinyFish read 24 of the 28 missed pages it was sent, so the run read 55 of
  61 articles (90%) against 31 (51%) before. Firecrawl's free tier (1,000 pages a month) is the last resort for what
  TinyFish still misses, 2 pages a run, regional first. Key added 2026-12-21; first run: Firecrawl read 2 of 2 WAM
  pages, so the run read 59 of 61 articles (97%). The only pages left out are paywalls (401) and a few blocked sites.
  From 2026-12-27 a page already read is kept five days and not read again (`docs/LESSONS.md`), so check in a week that
  the Firecrawl log shows new pages each run. The same key now also feeds the keyword list (Google searches a month) and
  the daily TikTok views; DataForSEO's separate 1,000 free credits had 848 left, and whether they renew is not known.
- **Illustration look (founder 2026-12-20): miniature architectural model, limestone and brass.** Recraft drawings
  step away from the violet-and-gold look, which read as AI art. Recipe: a precise miniature physical model on a
  table, carved limestone with brushed brass and dark walnut, shallow depth of field, soft morning daylight; no
  text, logos, flags, people or real landmarks (avoid domes). Exploration uses only Recraft's free daily credits
  (30, reset about 08:30 UTC) through the connector, and never the paid balance. Free-plan images are for choosing,
  never published. Next: day 3 tests the style on five subjects (lawsuit, outage, controls, data-centre deal, AI
  agent): done 2026-12-21 on six subjects, one consistent look; processes need a named mechanism and "capsule" reads
  as a pill (both now in the director prompt). The pipeline default is already this recipe (`visuals.illustrations.
  recipe: miniature`, V4.1 Pro raster, 2K PNG, $0.21 a drawing, at most 12 a render), so no episode gets the rejected
  violet drawings. Paid balance after tests: about 7,580 units.
- **TikTok test numbers (2026-12-22).** TikTok's API gives no view counts, so the 72-hour reads come from TikTok
  Studio through a TinyFish browser profile signed in to @aithisweek ("TikTok - AI This Week",
  `prof_08635462f58c46a8`, about $0.10 a read). The page text goes through `scripts/tiktok_tracker.py --record`,
  which takes the figures in code. First read: 3 posts in `data/tiktok_tests.csv`. Re-read every few days until the
  test ends on 4 Jan; if the sign-in expires, the founder signs in again on a TinyFish setup link.
- **Arabic models blind test** (`experiments/arabic_models/2026-12-16/RESULTS.md`). Round 1: Claude 16 lines, Jais 3
  7B 8, Jais Chat 4, Falcon 0. Round 2 puts Jais Chat on all 30 lines and waits for the founder's picks on the page.
  Claude stays the writer; the wording lessons are in `config/lessons_editorial.md`.

- **TikTok double-posting fixed (17 Dec).** One Short went out four times because the hourly social job was killed
  at 15 min while `Buffer.post` waited up to 15 min. The record is now saved before each post and the Buffer id the
  moment Buffer answers; the next run settles, never resends. Details: `docs/LESSONS.md` (2026-12-17). First live
  check: the Arabic twin `2026-12-15-brk-ai-encryption-weaknesses-ar#1`, due Fri 18 Dec 15:00 UTC.
- **Cover changes (founder 17 Dec), from the next breaking Short.** The footage cover goes to TikTok too (Buffer
  `thumbnailUrl`; a refusal posts without it). One accent per topic (security orange-red, money green, else gold),
  an EN / عربي tag, and the presenter on one story in three (`post.shorts.cover.face_every`; `cover_face: yes/no` in
  `reviewed/<week>/shorts.yaml` decides one story). Whether TikTok shows the Buffer cover is checked on the first
  post's tile: if not, the next step is in `config/platform_playbook.md`.

## Waiting on the founder

1. **Notes on the S2 ep 6 drafts** when they land.
2. **Blind test round 2:** judge the 20 reshuffled lines and lines 4 and 6.
3. **Legal flags:** decide on the recommendation that a plain statement of a rule becomes a lighter check, while a real
   accusation stays a major flag.
4. **Thumbnail test:** start Test & Compare in YouTube Studio; the B images are in each `reviewed/<week>/` folder.
5. **Shorts mix:** whether to post more Arabic Shorts and TikToks (Arabic median 339 views a post, English 142).
6. **A shorter episode:** pick one evergreen topic to write at 6 to 8 minutes, against today's 16 to 22.
7. **Three failed listens** (issues #315, #316, #317: S2 ep 2, S3 ep 1, S1 ep 4). Each needs about 16,300 ElevenLabs
   credits and stopped at the spend guard; they run when the founder approves the credits.
8. **Old English upload of S2 ep 5** (`1SD89f8BNWI`): replaced, private, not deleted. Nothing is deleted without
   the founder's word.
9. **Optional, for a bigger Arabic model:** accept Jais 2's terms on Hugging Face and add an `HF_TOKEN` secret.
10. **Regional explainers, for a later series** (founder 2026-12-22, after the S2 English drafts): one episode per
    region, for example Africa, Europe and Asia. The founder floated Europe as English only, or English and Arabic.
    Not started; scope and editions are the founder's to set.
11. **Purple library clips retired** (founder 2026-12-22: "look like AI slop", "retire both groups"): the 16 clips
    made in code on the violet ground and the 20 HeyGen clips are marked `retired: true` in `broll/catalog.yaml`.
    They stay in the catalogue and on their releases; the library the director and the renders read holds the
    Blender clips only. Scripts that name a retired clip by key need that shot re-pointed before their next render.

## How an episode is checked now

- **Script:** critic (bar 7), source map with a second look, legal flags, the review panel (five advisors plus GPT,
  Gemini and DeepSeek; all three keys work since 16 Dec), and the x10 script stage.
- **Gates before voicing or rendering:** every unsourced line answered by number in `reviewed/<week>/sources_ok.txt`,
  every major legal flag in `legal_ok.txt` (written only on the founder's approval). Moving or cutting a sentence
  shifts the numbers: run phase `score` again and renumber.
- **Voice:** phase `voicelisten` after any change of words; the founder hears it before a render.
- **Draft and final:** the x10 review runs by itself after each render; the final stage holds the publish for
  clear-cut faults. The packaging check compares titles and thumbnails with the packaging lessons.
- **After release:** the channel read (every 3 hours) writes the dashboard files, `packaging_feedback.md` and
  `first_minute.md`; the script writer reads the last two on every run.
- **Spend guards:** Claude, HeyGen and ElevenLabs runs stop before spending past their limits and name the approval
  they need (`claude_ok`, `heygen_ok`, `eleven_ok`). Only the founder approves a spend.

## Where the channel stands (16 Dec)

66 subscribers; 28 watch hours in the last 12 months; average view 66 seconds. Views by country in 28 days: US 323,
UAE 76, Jordan 44. `data/dashboard/monetisation.csv` has the distance to each YouTube threshold. The review of
16 Dec found reach, not production quality, to be the bottleneck: the first-minute measure, the shorter-episode test
and the Arabic Shorts mix come from it.

## Routes that are live
- **Illustrations (Recraft, live 2026-12-19):** `[Visual: illustration …]` draws a vector illustration in the house
  colours ($0.08, cached, at most 12 new a render). API units bought: 10,000 ($10); check the balance with the
  `recraft-check` workflow, which can also buy test drawings (`draw`). Free-plan images may not be used: commercial
  use is barred.

- **Voice:** Arabic in the trained ElevenLabs voice; English in the HeyGen cloned voice. Unchanged sentences keep
  their audio, so a fix costs only the lines it touches.
- **Face:** only at the open and the sign-off, bought once the words are settled.
- **Renders:** draft at 1280x720 (`draft`), previews at 1080p, 4K only for the version that goes out (`final4k`).
- **A cloud session cannot download Actions artifacts.** What a session must read is printed to the run log or
  attached to a release; logs open only once the job has finished.
- **Series playlists (17 Dec).** Each evergreen series has a public playlist per edition (links in
  `publish.series` in the settings), and every evergreen description says which series the episode is part of and
  links to it. The release adds each new evergreen episode to its series playlist, in episode order
  (`playlists.place_series`); the `series-playlists` workflow repairs or backfills, and is safe to run again.
- **Shot lists before a render.** The `stock-diag` workflow with `weeks` scans a script for stock searches that
  find nothing. All Series 2 and 3 scripts were cleared on 17 Dec; Series 1 has no shot lists yet.
