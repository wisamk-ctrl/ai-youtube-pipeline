# Lessons learned — every run so far

What went wrong (or right) in each run, why, and where the fix now lives so it cannot happen again.
Add to this file whenever a run teaches something. Editorial lessons for the script also go into
`config/lessons_editorial.md`, which the writer, reviewer and critic read on every run.

**Before any run, check:** the founder's decisions (bottom of this file), the HeyGen cost rules in
`docs/STATUS.md`, and the HeyGen credit balance.

## 1. Script and voice
| Lesson | What happened | Now enforced by |
|---|---|---|
| The house rules can cause the fault | Style guide §3 *required* «Arabic Latin» names; the rubric penalised a missing Latin name; the voice said every name twice (W45, 11×) | Braces rule «أوبن إيه آي{OpenAI}» in style guide, rubric, writer prompt; `speakable()` drops braces |
| Check what the voice reads, not what is written | Glosses, versions, letter-digit names, jargon stacks all passed the critic, who read the written script | `lint_voice()` → `voice_lint.md`, fed to reviewer and critic |
| Hard names need a spoken form | G42 → «جي اتنان وأربعون», Claude → "cloud", HUMAIN spelled out | `config/pronunciation.yaml`, lint flags letter-digit tokens |
| Vowel marks misread, and stripping them changes meaning | «عن بُعد» → «عم بوعد»; stripped «بعد» reads "after" | No harakat; banned phrases in `config/voice.yaml` |
| Jordanian colloquial, not MSA | Founder decision 2026-10-25 | Style guide, rubric (MSA = MAJOR) |
| One story in the hook; vary «ليش بيهمّنا» | W45: three headlines in 20 s; the question 7× | Rubric, lint, `config/lessons_editorial.md` |

## 2. Sourcing and facts
| Lesson | What happened | Now enforced by |
|---|---|---|
| Our own tools are not sources | W45 said on air Tencent wasn't on the watchlist; it was ("Tencent Hunyuan" — the radar matched exact names only). "Radar" also appeared as an on-screen source | `is_known()` containment match; radar items uncitable; correction slot via `repairs.yaml` `correct:` |
| Headlines are not articles | Google News gives headline + publisher only; «حسب رويترز» was checked against a headline | `pipeline/ingestion/articles.py` fetches the article (best effort) |
| Not all publishers are equal | shattered.io weighed the same as Reuters and was shown on screen | `config/publishers.yaml` tiers; tier C never gets a source card |
| A warning nobody reads is not a check | The source map warned about unsourced claims; recording went ahead | Video/import refuse unsourced claims unless `reviewed/<week>/sources_ok.txt` |
| Check the full source the writer saw | The checker cut items at 1,500 chars, flagging real figures as unsourced every week | Checker sees the writer's full text (test pins it) |

## 3. HeyGen, avatar and costs
| Lesson | Detail |
|---|---|
| API credits ≠ plan credits | The plan's monthly credits are not API credits; API renders failed. The HeyGen connector (from chat) and the web app use plan credits |
| Measured costs (2026-11-07) | Avatar III photo, full render via connector ≈ 7 credits/min (web app ≈ 4/min). Avatar IV audio-driven ≈ 21/min. Speech ≈ 3/min, **1 credit minimum per call** |
| Batch speech | Generate every repair phrase in ONE speech call and cut it by the returned word timestamps (`url#t=a,b`): 19 phrases for 3 credits instead of 19+ |
| Lip sync is the engine, not the edit | The edit takes picture and sound from the same file frame-exactly; Avatar III photo lip sync is poor → face only at open and sign-off; voice-first render planned |
| Pay the avatar only where the face shows | Full Avatar III render 63 credits for ~16 s of face → voice-first route (speech per chunk, Avatar IV on the two face chunks, phase `assemble`) ≈ 33; the shot plan shows the face only on `face_spans.json` |
| The corner circle looked wrong | Founder rejected it 2026-11-07 → `visuals.corner.enabled: false` |
| Secrets left empty | IDs (avatar, voice) live in `config/settings.yaml`, overridable by secrets/inputs; IDs are not credentials |
| Resolving a link | A HeyGen account ID was taken for a video ID → CDN links are used as-is |

## 4. Edit, visuals and sound
| Lesson | What happened | Now enforced by |
|---|---|---|
| Never fall back to the face | A failed visual showed the face, against minimal-face mode | Fallback is the tech animation |
| Stock must match the story | Preview showed a mermaid, strawberries, a bicycle wheel; one clip three times | Tag-relevance filter, off-topic tags rejected, no clip reuse per query |
| Loudness | W45 measured −19.6 LUFS (YouTube plays it ~5 dB quiet) | Two-pass loudnorm to −14 LUFS, our generated music bed |
| Whisper merges doubled words | Cutting by Whisper word times is unreliable | Repairs replace the whole span between two cleanly heard words (runs of 2+) |
| Repairs are per render | The written script cannot tell whether a render has a fault | Repair only for weeks with `reviewed/<week>/repairs.yaml`; optional `render:` guard |
| Clip links expire | One dead link would have failed the whole edit | A bad clip leaves that phrase as rendered |
| Director output | Structured JSON was truncated; the fallback put the face on 80 % | Streaming plain text with full-answer retry; fallback fills with house stock |
| Cards were stills | Source/title/number cards were PNGs with a 5 % zoom for up to 12 s: ~30 % of W45 barely moved | ~1 s CSS intro captured frame by frame in Chromium (`Renderer.animate`), drifting hold (`card_clip`); cards capped at 5 s, then a house animation (`visuals._cap_cards`, lint) |
| Every cut was a hard cut | Sections ran into each other with no breath | 12-frame dissolve only at `[Section]` boundaries (`edit.compose(sections=…)`); outgoing segment extended so the length stays frame-exact |
| Repair splices were audible | Cuts on Whisper word starts, 10 ms fades, digital-silence padding, loudness from `mean_volume` over pauses | `repair.apply`: cut at the quietest point ±120 ms around the gap's middle, 25 ms crossfades with exact length, room tone from the render's quietest pause, active-speech level matching (`speech_db`); tests on synthetic audio |

## 5. CI, GitHub and process
| Lesson | Detail |
|---|---|
| A green-looking commit can hide a red test | A commit gate checked `tail`'s exit code, not pytest's → check pytest's own code before committing |
| Pin what breaks | PyAV 19 broke faster-whisper → `av>=15,<19` with a test |
| Limits | Issue bodies over 65k chars are rejected → truncate; preview files over 100 MB rejected → bitrate sized to duration |
| Pushes race | The radar's state commit lost to a concurrent push → rebase + retry, never block the artifact |
| Artifacts | Named `week-<week>`; kept 90 days (the public-repo maximum, was 30); anyone can download them while the repo is public |
| Cancel stale runs before acting on their output | Repair phrase keys depend on the code version; clips were made only after a run on current code |
| Parallel agents in one checkout | Unfinished work goes to a `wip/` branch, never main (main is what the weekly run uses); review + full tests before main |
| This session's sandbox | Cannot download artifacts or HeyGen CDN files → previews come through the `previews` branch (text, pictures) and the `preview-media` release (videos, Shorts, voice reads; release downloads work here) |
| Billing | GitHub Actions minutes ran out on a private repo → repo made public (founder: stays public for now) |
| Two runs for one week race (review #13) | The later upload of `week-<week>` wins → `concurrency:` per week in `weekly.yml` (queue, never cancel); one group for all `preview` runs (they force-push one branch) |
| A stray script run can shadow a rendered week | The render job takes the *newest* `week-<week>`; a script run's video-less upload would win → the script job refuses when the newest artifact holds `talking_head.mp4`, unless `force: true` |
| A failed render must not lose its work | Nothing was uploaded on failure → `partial-week-<week>` artifact on `failure()`; the finders ask the API for the exact name `week-<week>`, so it is never taken for the week |
| A post re-run paid Whisper twice | `transcribe_words()` caches in `output/<week>/heard.json`, keyed by the video's sha256 + model + language; repair and `run_post` share it (`tests/test_transcript_cache.py`). CI also caches `~/.cache/huggingface` (key on `WHISPER_MODEL`), `~/.cache/ms-playwright` and pip |
| Unpinned dependencies drift between runs | `requirements.txt` stays the human-edited source; CI installs `requirements.lock` (pip-compile, Python 3.12); how to refresh it is in both files' headers; a test checks every requirement is pinned |
| A red run said only "failed" | `run_pipeline.py` writes the exception or exit message to `output/<week>/error.txt`; the failed job's last step adds the log's last 40 lines; the run-failed issue quotes both, a render failure also comments on the review issue; each job type closes only its own run-failed issues |
| Comment text reached the shell | `radar-decide.yml` eval'd the comment's flags and spliced outputs into shell/JS → `scripts/radar_comment.py` parses with shlex from env, writes `GITHUB_OUTPUT` heredocs with random delimiters; later steps read env only |
| A cut issue body hid everything after it | Slicing at 64k could end inside `<details>` or a code fence (and the review issue's slice applied only to its last part) → `.github/scripts/clip.js` closes both and notes the cut |

## Founder decisions (keep in force)
- Jordanian colloquial (urban Ammani) narration — 2026-10-25.
- Premium explainer look; tech/AI animation; face only at the open and sign-off; no corner circle — 2026-10-26, 2026-11-07.
- Every claim traced to a source; never prescribe investments; never invent figures; no third-party video clips.
- Audience: enterprise leaders + a broad audience + IT people/techies — 2026-11-07.
- Voice-first render: go ahead (test passed on cost) — 2026-11-07.
- "Do all" on the enhancement list (voice-first route, upload package, Shorts, CI hardening, animated cards, smoother splices, English version, new recording guide) — 2026-11-07.
- Repo stays public for now — 2026-11-07.
- Music only if not licensed: we generate our own — 2026-11-07.

## 6. 2026-11-07 W45 repair runs
| Lesson | Detail |
|---|---|
| Repair spans depend on the code | A timing change (spoken-word counting, anchors) re-widened 3 spans, so their clip keys no longer matched: 21 of 24 instead of 24. After any change to captions/anchors, read the run's "Speech repairs" list and make the ⏳ clips in one batch call (1 credit) |
| The final edit took 53 min | Animated cards (~13 s each) and the dissolve encode add ~20 min over the 30-min edit; the transcript cache makes the next re-run skip Whisper |
| A successful run can still be wrong | The first full new-look W45 edit came out 6:21 instead of ~9:20 — programme cut at ~6:01, end card after it — and every step reported success. Now each stage's length is logged and checked against the talking head (`_check_length` in `run_pipeline.py`); a short stage fails the run and names itself; each short segment is logged. Cause confirmed by elimination: with section dissolves off (`visuals.dissolve_frames: 0`) the same edit came out full length (9:19). The xfade join in `edit.compose` loses time on the real episode though it passes on synthetic clips — keep it off until it is fixed and tested on a real week |
| Always watch the preview's length before sending it | 381 s vs the 542 s of the previous preview was the only signal |

## 7. 2026-11-08 voice lab (no HeyGen credits)
| Lesson | Detail |
|---|---|
| Check each repair clip on its own before splicing | The founder heard ADNOC wrong at 0:03; the voice lab showed the HeyGen clip itself said «نوك و G42» (the «وأد» was lost from its cut), and «تشغّل كلود كود» was unintelligible. `voice-lab --clips` now transcribes every clip in use and every alternative and picks the clearer |
| The spelling «أدنوك» is right | Microsoft's Jordanian/Saudi voices, XTTS and the converted voice all say «أدنوك» correctly; «آدنوك» and «أد نوك» are worse |
| Why the clone's Arabic sounds off | Whisper large-v3-turbo on W45: versions read as MSA («اثنان نقطة واحد…»), English names mangled (Perplexity → «بربلك سيتي», SemiAnalysis → «CME Analysis»), emphatics softened («ذكاء اصطناعي» → «دكاء استناعي»). The first two are script rules (braces, no spoken versions); the third is the clone itself → re-record (docs/recording_script.md) |
| Free voice tools, scored | Microsoft ar-JO-TaimNeural: error 4 %, similarity 0.14 (not the founder). XTTS-v2: 5 %, 0.74, but non-commercial licence. kNN-VC (MIT) converting the Jordanian reading into the show voice: 7 %, 0.73 on sentences — but weak on short phrases (13 % mean, «جي» → «دي»); 16 kHz output |
| Whisper writes names in Latin letters | «G42», «NVIDIA», «Claude Code» in Latin count as errors to a character score though the pronunciation may be right; judge those by ear |

## 8. 2026-11-09 own-voice W45
| Lesson | Detail |
|---|---|
| Don't denoise a quiet room | The founder's read (phone memo, 63 kbps AAC, −71 dB noise floor) came out "muffled": afftdn took ~3 dB off 3–10 kHz on a recording that was already dark. The voice chain now has no denoise, a mud cut, presence/air lift and a de-esser (3–6 kHz +9 dB, 6–10 kHz +12 dB against the old chain) |
| Record lossless if you can | The phone memo is compressed at 63 kbps; iPhone Voice Memos → Settings → Audio Quality → Lossless (or any WAV recorder) keeps the top end |
| Stale reports | An own-voice run posted the previous avatar run's repairs list (the artifact still held repairs.md); own-voice runs now delete it |
| Phrase lists miss what the recogniser hides | The first W45 cut run listed four stumbles and cut none: CI's Whisper (medium) spelled them differently, or heard the stumble once. Now exact back-to-back repeats are cut without a list, phrases take `|` spellings and match a cut-off first saying, a stumble cut is at most 4 s, `cut:` takes time spans, and the issue report carries the timed transcript and the phrases not found |
| One bad secret stops every Claude phase | 2026-11-11: `ANTHROPIC_API_KEY` returned 401 (invalid x-api-key), so `translate` failed while the Claude-free `assemble` passed. ingest/script/polish/translate all need it: check the key before a Saturday run |
| Cut stumbles by time, from a strong recogniser | Even with spellings and back-to-back detection, CI's Whisper medium heard three of W45's four stumbles once. The `words` workflow (large-v3-turbo, no VAD) lists every word with its time; `cut:` spans read off it are exact. Run it first on every own-voice week, then set `cut:` before the assemble run |

## 9. 2026-11-12 process review: the edit follows the script
| Lesson | Detail |
|---|---|
| Compare with what was meant, not only with what was said | W45's stumbles were listed by hand over six 71-minute runs. The script is known, so `guided.py` walks the recording against it: a jump back is a retake, words repeating their neighbours between two script words are a stumble, a later file's sentence replaces the main take's. On W45's word list it found all 7 hand-found cuts, a retake nobody had heard (6:03) and a swapped name pair (8:45) |
| One recogniser, once | Two recognisers disagreed and CI's `medium` changed its mind between runs («وشركات وشركات»). The own-voice edit uses large-v3-turbo without VAD, cached per recording file; the captions reuse those words, so the edit pays for Whisper once instead of twice (~22 min → one pass) |
| Hear before you render | A wrong cut used to cost a full edit. Phase `voicecheck` makes only the cleaned read and its report; the video is made after the founder has heard it |
| Fix a sentence with a sentence | A misread no longer needs the whole take again: read the sentence into a new file, list it under `pickups:` |
| Don't cut what is not a repeat | Words not in the script (an ad-lib «طيب يعني») stay; only repeats of the words around them are cut. `keep:` protects anything cut by mistake |
| Where the 71 minutes went | Whisper ×2 22 min, final encode 15, visuals 11, cue-card overlay 10, edit 5, Shorts 4. Still open: one encode for overlay + captions + master instead of three |

## 10. 2026-11-12 first viewers' feedback (English W45)
| Lesson | Detail |
|---|---|
| Dense news needs a slower voice | The English clone read ~185 words/min; viewers asked for slower (they can speed up themselves). Generated speech is now slowed at assemble (`video.voicefirst.tempo_en: 0.88`, pitch kept, the face clip with it); the founder's own read is never touched |
| Show the topic and the question in text | Viewers who follow by reading got lost at topic changes. Every [Section] title is a corner chip for its whole section, and a question asked just before a [Pause] is a lower-third (`post.overlays.guide`) |
| An English episode shows no Arabic | The first English cut carried the Arabic sting, brand tag, source credit, disclosure and end card. Fixed strings now come from `pipeline/language.py` `ui()`; the sting has an English render (`assets/intro_sting_en.mp4`) |
| The clone is an instant voice | It takes no `<break>` tags (use `[pause]`) and no `speed`; HeyGen's free Turbo model speaks it at no credit cost |

## 11. W46-en preview review (2026-11-15)
- **Labels came up to 50 s late.** Topic chips, question labels and lower-thirds were placed from a
  words-per-minute setting and only snapped to a caption on an exact, case-sensitive match; the
  English narration ran faster than the setting. Fixed in `overlays.locate`: the first guess is the
  word's share of the way through the real captions, then it snaps to the words around it. Chapters
  (`audio.section_times`) use the same function. Test: `test_labels_follow_the_captions…`.
- **Pale and off-topic stock.** White plates and a flag, cockpit, clouds, barcode and stick figure got
  through. `keyed()` now also rejects pale plates; the tags are in `OFF_TOPIC`.
- **Still open:** stock clips that show made-up numbers (line charts, dashboards) sit beside real
  figures; the disclosure label overlaps the opening number card; no chip for Roundup and Closing.
- **Keeping attention (founder 2026-11-16).** English pace 0.94 (0.88 sounded flat); a visual longer
  than 9 s is cut into parts, each a new clip of the same search; the music bed changes key at each
  story; a soft chime lands with each number and title card. Settings: `video.voicefirst.tempo_en`,
  `visuals.max_visual_seconds`, `post.audio.music_keys`, `post.audio.accents`.

## 2026-11-17: W46-en edit and the monetisation playbook
- **Frozen picture / missing labels.** The label step broke whenever a presenter clip changed the picture's
  properties inside the cut. Enforced in `pipeline/post/overlays.py`: label images loop for the whole length
  and the step fails if the frame count changes. A length check alone does not prove the picture moves.
- **Stock with figures got through** (a bar chart tagged "hud, data, interface"). `NO_FIGURES` in
  `pipeline/post/visual_assets.py` now bans those tags; tags are still the only defence, so every preview
  is checked by eye for figures before it goes to the founder.
- **Playbook adopted.** `config/monetisation_playbook.md` is read by the writer, reviewer and critic.
  Built the same day: three title options per episode (`title_options_en` in plan.json and `titles.md`),
  and Shorts that open on a newly written line (`short_hooks` in the plan, or `reviewed/<week>/shorts.yaml`).
- **Shorts went silent at the pauses.** They are cut from the voice-only edit, so a `[Pause]` was dead air,
  and the levelling filter lifted the voice after it. `pipeline/post/shorts.py` now lays our music under
  each Short and levels the voice with one fixed gain. A frame check does not catch sound faults: trace
  the loudness of every Short before sending it.
- **W46-en missed the Microsoft 365 outage of 12 November**, which hit the Gulf. Every news search added
  the word "AI" and was built from a watched product name, so an outage of Outlook and Teams matched
  nothing. `ingestion.google_news_sites` now has two outage searches without "AI" (`raw: true`), and the
  planner is told such a story belongs in the episode when it reaches the region.
- **News was read once a week.** Until 2026-11-17 the only collection was Saturday 10:00 Gulf, looking back
  seven days. `.github/workflows/news-watch.yml` now reads every six hours, keeps what it finds in
  `data/news_watch.json` for the weekly collection, and posts big stories to the "News watch" issue.

- **2026-11-17, W46-en: the Shorts step sat for 27 and 46 minutes after the episode and its 4K master were done** (two
  runs stopped by hand, the finished episode lost with them). Not reproduced locally, cause not proven. Now each Short
  is built from its own uniform clip, every Shorts encode stops after 10 minutes and is logged, and a failed Short is
  skipped (`pipeline/post/shorts.py`). If a run still stalls there, the log names the Short and the command.

- **2026-11-17, W46-en: four stretches of empty violet screen (up to 15 s).** A stock shot with no acceptable clip gets
  our own network animation, but it only drew the first time in a run: the page is reused and the script's top-level
  `const` would not run again. Fixed with its own scope (`TECH_MOTION_HTML`). The more search terms we ban, the more
  shots land on this fallback, so it has to work every time.
- **Same review: stock clips that tags cannot catch** (clocks for "code on screen", a bar chart with figures for "server
  racks"). Each run now writes `stock_used.json` (shot, time, search, clip id) and `visuals.stock.blocklist` in
  settings bans a clip by id. After every preview: name the bad clips from that file and add them.
- **Check that preview files are fresh before measuring them.** I measured Shorts from the previous run (fetched before
  the text preview finished) and read their silences as a new fault.

- **2026-11-17, W46-en fourth edit: the label pass lost 45 of 18350 frames and the frame check stopped the run.** The
  looped label inputs fixed the missing labels, not every loss at a join. `overlays.overlay` now retries on a uniform
  re-encode of the cut when frames are lost, and stock clips are encoded with square pixels and limited range. Cause of
  the loss itself not reproduced locally.

- **2026-11-17, W46-en: the final edit was cut off by the job's own 120-minute limit** (shown as "cancelled", log not
  kept). The run before it had taken 116 minutes: 4K master about 36, labels twice when the first pass loses frames,
  slower runners in the evening. Limit raised to 210. A run shown as cancelled that nobody cancelled: check
  `timeout-minutes` first.
- **Same evening: the next run lost its runner at about two hours** ("The hosted runner lost communication with the
  server", again no log). The 4K master was the heaviest step (preset medium, 36 min). Now: the big working folders
  are deleted before it, the encoder uses `post.upload_preset` (default veryfast, short look-ahead, 4 threads; about a
  third of the time), and free disk is logged before and after. Read a failed run's annotations
  (`check-runs/<job id>/annotations`) when its log is missing: they said which of the two it was.

- **2026-11-18, founder on the W46-en Shorts:** every Short now ends with a spoken pointer ("For the full story, watch
  this week's episode on AI This Week", `assets/brand/shorts_outro_en.wav`, his cloned voice) over a longer end card
  that says the same. And a Short's picture starts on its story's own first frame even when the voice starts earlier
  in the pause: the earlier cut showed a flash of the previous shot (a green tunnel before Short 3's source card).
- **2026-11-18, W46-en publish:** YouTube went out, then the LinkedIn step failed because the publish phase had no
  ffmpeg installed. Publish now installs it, and a week whose meta has `youtube_video_id` skips the YouTube upload so a
  re-run only posts to the other channels (never upload the same episode twice).
- **2026-11-18, first breaking Short:** a source card with a long headline is cropped mid-word in the vertical frame
  ("…caused by a malign a"). In breaking Shorts use a short title card instead of a long-headline source card.
- **2026-11-18: the voice step runs on its own.** When a week has no `reviewed/<week>/voice.yaml`, assemble voices
  every chunk through HeyGen's API (`pipeline/video/tts.py`, POST /v3/models/audio/tts, the cloned English voice) and
  writes `output/<week>/voice.yaml`. Face chunks become narration (no presenter video is made automatically).
- **2026-11-18, W46-en chapters:** every chapter in YouTube's chapter list showed the video thumbnail. The check
  (`scripts/youtube_video_check.py`, workflow `video-check`) found processing finished but no frame previews yet; chapter
  pictures come from those, and no API sets them. Fix for good: `publish.chapter_gate`. The episode is uploaded
  unlisted, and `release` (every 20 min) makes it public at the release time only once each chapter has its own
  picture (or after `chapter_wait_hours`, and says so). Upload well before the release time so YouTube has finished.
- **2026-11-19, W46-en chapters re-checked in a signed-in browser:** about 1.5 days after upload, all 10 chapters
  still use `hqdefault.jpg` (the video thumbnail), and the GitHub runner check now meets YouTube's sign-in wall
  (UNKNOWN). Time alone has not produced chapter pictures for this upload, so the gate may often hit
  `chapter_wait_hours` and publish anyway. Watch W47: if its chapters also never get pictures, the gate's premise is
  wrong and the wait only delays the episode.
- **2026-11-18, automatic voice test:** the voice took 10 seconds; the run took 39 minutes because Whisper spent 35
  minutes revalidating its cached model with the Hugging Face hub. The render job now sets `HF_HUB_OFFLINE=1` when the
  model came from the cache.
- **2026-11-18: breaking Shorts are drafted on their own.** After each news watch, `scripts/breaking.py` drafts a Short
  from the strongest new flagged story (Claude, from the collected article text only), checks it (every line cites an
  article, figures found in the cited text, a second model judges each line, no advice), writes
  `reviewed/<date>-brk-<slug>-en/`, renders it, and posts the script and the video link on the "Breaking Shorts" issue.
  Nothing posts until the founder replies `post <week>` there (workflow `breaking-post`, owner only).

- **2026-11-18 — first automatic breaking Short failed in Whisper.** `HF_HUB_OFFLINE=1` on a Whisper cache hit refused to download a model size the cache did not hold. Fix: `transcribe_words` loads with `local_files_only=True` and downloads only on a miss; the env switch is gone (`pipeline/post/subtitles.py`, `weekly.yml`).

- **2026-11-18 — the chapter-picture check was blind.** From GitHub runners YouTube serves the W46 watch page behind "Sign in to confirm you're not a bot" (`LOGIN_REQUIRED`), which strips the frame previews, so every chapter showed the thumbnail there whatever viewers saw (a control video from the same runners was served normally; the API reports W46 processed, public, not age-restricted). The check now says UNKNOWN behind the wall instead of FAIL, and the release gate falls back to its time limit. Storyboard image URLs need a signature (403), so they cannot be probed directly. A human look in a browser is the only verdict when the wall is up.

- **2026-11-18 — a rewritten Short kept its old voice.** The render restores the last run's `output/`, so the old `voice_pack.json` and automatic `voice.yaml` were reused after the script gained the founder's view (similarity 0.46 was the tell). Now the pack is rebuilt when `script.md` changes (`voice_pack.src` stamp) and each automatic chunk carries a `text_sha`; a mismatch voices it again (`run_pipeline.py` phase_assemble, `pipeline/video/tts.py`).

- **2026-11-18 — "Face" alone on screen.** Captions broke at 42 characters wherever they fell, leaving "…platform Hugging" then "Face" by itself. Now a caption never breaks between two capitalised Latin words (a name) or before a sentence tail of one or two short words; the line may run up to a third over (`_keep_with_next` in `pipeline/post/subtitles.py`, test in `tests/test_captions.py`).

- **2026-11-19 — news watch half blind.** Google News refused the regional `site:` searches (429) every run and two newsletter feeds answered 403. Now searches are spaced (≥ 2 s), retried once after 20 s, and stop for the run after a second 429 (`_Throttle`, `pipeline/ingestion/watch_sources.py`); Import AI reads the author's own feed, The Batch comes through a Google News site search.
- **2026-11-19 — automatic Short check.** `scripts/short_check.py` (length, loudness, peak, dead air, frozen picture, lone caption words, long captions) runs on every breaking and weekly Short; its verdict is in the "ready" comment.
- **2026-11-19 — thumbnail B.** Every episode now also makes `thumbnail_b.png` (other words from `thumbnail_text_b_en`, and the opposite face choice) for YouTube's Test & Compare; the API cannot start a test, so the founder adds B in Studio. Links are in the "ready" comment.
- **2026-11-19 — first Shorts numbers.** "Jensen Huang Leaves NVIDIA" drew 49 views, the others 0–11 (breaking Shorts 0 on YouTube so far). Small sample, so two cheap changes only: the voice now starts after a 1.5 s opening card instead of 2.5 s (`post.shorts.hook_seconds`), and breaking titles lead with the person or company and the action. Revisit with Monday's numbers.

- **2026-11-19, duplicate TikTok post traced (ADNOC/G42 Short, posted 17 Nov 17:19 and 17:25 UTC):** two causes.
  (1) TikTok had accepted the upload when the run errored (`dict.update() got multiple values for keyword argument
  'status'`); `post_due` counted any error as "not posted", so the next run sent it again. (2) The queue save hit a
  git conflict on `data/social_queue.json` and the push loop gave up silently, losing the "posted" record. Fixes:
  an error after the platform has the file is `Unconfirmed` → status `unconfirmed`, never retried automatically,
  reported with ⚠️ (TikTok status-check timeouts and lost status calls included); the result is recorded before
  anything else; `scripts/save_queue.sh` merges this run's results onto main on a conflict (`social.py merge`) and
  fails the step if it still cannot push. Tests in `tests/test_social.py`.
- **2026-11-20, TikTok after going public:** the Anthropic breaking Short failed on TikTok with `unaudited_client_can_only_post_to_private_accounts`. An app TikTok has not reviewed may post only to private accounts, so making @aithisweek public (19 Nov) ended automatic TikTok posting. Options: TikTok app review (developers.tiktok.com, Content Posting API audit), or upload by hand in TikTok Studio. YouTube and LinkedIn are unaffected.
- **2026-11-20, repeated breaking drafts:** the news watch drafted five more Shorts on the outage after it was posted, because a story counted as done only by its exact headline. Fixed with `pipeline/story_match.is_repeat` (two shared key words with a headline drafted in the last `breaking.repeat_days`).
- **2026-11-20, W47 script run cut off:** the scheduled run was cancelled at its 60-minute limit before writing a script. The week's news pile reached 2,679 items, and the radar tagged them in 134 Haiku batches one after another (43 min). The tag cache sat in `output/<week>/`, which CI never keeps, so nothing was reused. Fixed: batches go out 8 at a time (`radar.extraction.workers`), the cache is `data/radar_tags.json` (committed with the radar state, pruned to the current run's items), and the script job's limit is 90 minutes. Tests in `tests/test_radar.py`.
- **2026-11-20, W47 critic cut off:** with tagging fixed (5.5 min), the re-run failed after review pass 1 with `critic stopped early: max_tokens`. The critic allowed 8,000 output tokens, but Opus 5.5 always thinks and thinking counts against that limit. Raised to 16,000 (the source map's limit, still under the SDK's non-streaming ceiling). Test in `tests/test_script_quality.py`.
- **2026-11-20, W47 left out the Anthropic IPO:** the script ran, but its 30 seats went to 8 AWS blog posts, 6 NVIDIA posts and GitHub release notes (scores 14–21). The IPO scored about 11, although 117 articles in WIRED, CNBC, NYT, WSJ and Reuters covered it: the scorer rewarded keyword density and never counted how widely a story was covered. Fixed in `pipeline/ingestion/scoring.py`: a story-size bonus (`coverage_bonus` × log2 of the outlets carrying it; headlines that share two key words are one story), at most 3 seats per source and 2 per story, and 3 seats reserved for stories the news watch flagged. On this week's pile the IPO ranks 2nd and 4th. Tests in `tests/test_selection.py`.
- **2026-11-20, W47-en render refused (10 "unsourced" claims):** the sources for the hand-added lines ($83 IPO price, 17% close, HUMAIN, California) sat in `reviewed/2026-W47/items.json`, but `scripts/apply_reviewed.py` merged reviewed items by an `id` key that saved items never carry (the id is computed from the url), so nothing was merged and the English source map could not find them. Now merged by url (`tests/test_visual_edit.py`), and the English source map also searches every item the script shows a source card for, since a story added by hand is never in the plan (`tests/test_translate.py`).
- **2026-11-20, W47-en voice refused by HeyGen:** the first whole episode voiced through HeyGen's API (`pipeline/video/tts.py`) failed with HTTP 400 "break tags are not supported for instant voice clones"; W46-en had been voiced by hand through the connector, which accepts them. When HeyGen gives that error, the chunk is re-sent with its pauses as "...". Test in `tests/test_tts.py`.
- **2026-11-20, legal flags (founder: "anything that puts us at legal risk, we need to highlight"):** `pipeline/scripting/legal.py` reads each source map and writes `legal.md`: allegations against someone on one weak outlet, investment imperatives, rulers/religion/state next to a negative claim, quotes without direct support. The Review issue shows them; a render refuses while a major flag is not answered by number in `reviewed/<week>/legal_ok.txt`. Deterministic word lists, not legal advice. On W47 it caught the Cursor/Fireworks breach line we had cut by hand. Breaking Shorts have no source map yet, so they are not checked. Tests in `tests/test_legal.py`.
- **2026-11-20, visuals (founder: "real photos… more animations… digital, then real, then digital"):** W47 used 83 stock shots, "neural network animation" 8 times. New shot kinds: `[Visual: photo <subject>]`, a Wikimedia Commons photo taken only under CC0/PD/CC BY/CC BY-SA, credited with author and licence, framed over a blurred copy, and a title card when none exists; and `[Visual: generated <scene>]`, our own generated clips listed in reviewed/<week>/visuals.yaml (stock until then), never a real person. The shot list flags a stock search used twice and more than two digital shots in a row, and lists the clips to generate. Tests in `tests/test_photos.py`.
- **2026-11-20, W47-en founder review (rules for every episode):** (1) the Welcome line introduces the host by full name and bio (`publish.host_intro_ar/en`, added by `script_format.ensure_host_intro`), and a render refuses face chunks without a presenter video (`visuals.require_face`): W47-en first went out faceless because automatic voicing makes speech only; (2) stories covered in the last 4 episodes (`data/covered.json`, written by the script phase) are marked down in ranking and listed to the editor, to come back only with something substantially new; (3) Africa and Türkiye each get a seat when they have AI news (`scoring.min_per_region`), replacing the 2026-11-15 "no quota". Tests in `tests/test_w48_rules.py`.
- **2026-11-21, W47-en full review:** (1) sources added to the Arabic week after translation never reached the English render (blank "Source" cards): `apply_reviewed.py` now merges `reviewed/<week>/items.json` into the `-en` week too; (2) 26 of 95 stock shots became a bare animation because 13 search phrases were reused up to 8 times and the no-repeat rule ran them dry: an exhausted search now tries shorter searches first (`visual_assets.broader_queries`), and W47's repeated phrases were given unique words; (3) card titles drop emoji (`card_title`); (4) six off-tone clips blocked, and real licensed photos (Westminster, Nadella, Amodei, Bonta, Hassabis, Abu Dhabi) placed where people are named. A suspected Short cut mid-sentence was a sampling artefact: check the last seconds before calling a cut. Tests in `tests/test_visual_edit.py`.
- **2026-11-21, alerts to WhatsApp:** CallMeBot was planned, but the founder already runs a whatsmeow bridge on his Mac (localhost:8080) for Mac-health, NAS and bill messages. GitHub cannot reach it, so a Mac relay (`scripts/mac_alert_relay.py`, launchd every 10 min) polls the repo with `gh` and sends through the founder's own `whatsapp_monitor.py` functions (one implementation). It reads only the owner's and the pipeline bot's issues and comments: the repo is public. Tests in `tests/test_mac_alert_relay.py`.
- **2026-11-21, stale preview video on #52:** the chain started two preview runs (`what=video`, then `what=text` for the Shorts) in one concurrency group. GitHub keeps only one *waiting* run per group, so the second replaced the first, even with `cancel-in-progress: false`: the Shorts and files were new, the episode MP4 was last night's (byte-identical, 882 s instead of 895 s). Now one `what=all` run does both. Check a preview's length against the render log's "final" length before calling it ready. Test in `tests/test_ci_workflows.py`.
- **2026-11-21, W47-en founder review 2:** (1) the Microsoft view was rewritten in the founder's own argument (early movers with models two or three versions ahead should find and patch bugs faster than any amateur) plus the open question of lawsuits and who pays; (2) two repeats cut: ADNOC/G42/OpenAI (W45) and ChatGPT's wallet (W46), kept as one "last week we covered…" line; (3) photos: a Commons photo must name its subject in the file title ("OpenAI headquarters" had matched the European Southern Observatory), `File:` names an exact checked file, and `avoid` skips files used before; head-office photos for NVIDIA, Google, Alibaba and Amazon; (4) a ghostly walking figure and an abandoned roller coaster blocked. Tests in `tests/test_photos.py`.

## 2026-11-21: render speed (W47-en timing runs, 65 → 34 min)
| Lesson | What happened | Now enforced by |
|---|---|---|
| Measure before optimising | Merging the 1080p and 4K encodes into one pass saved nothing (24 min either way): the 4-CPU runner is CPU-bound, so one decode less or jobs side by side do not help | `pipeline/timing.py` → `timings.json` + run summary table every render |
| The preset is the cost, CRF is the quality | 1080p `medium`/`slow` cost as much CPU as the whole 4K encode. By SSIM against the source, 1080p veryfast crf 16 = medium crf 18, and 4K superfast crf 18 beats veryfast crf 18 | `post.final_preset/final_crf/upload_preset` (settings.yaml) |
| A looped image is decoded every frame | 26 cue cards at `-loop 1 -framerate 2` = ~45,000 PNG decodes: most of the 10-min card pass | `overlays.card_graph` (each card decoded once) |
| …and a filter rebuild drops an image read once | First fix lost the last label at a presenter join (colour tags differ → chain rebuilt); the label check stopped the run | `-reinit_filter 0` on the cut; `test_cards_survive_a_filter_rebuild_at_a_join` |
| A timing run must not touch the week | The first test render queued in the week's group and was cancelled | `test_run` input: own queue, `test-week-*` artifact, no report/chain/preview/alert |

## 2026-11-22: W47-en rework — change a segment, never the whole video (founder)
- **Rule:** a review change re-makes only the segment it touches: re-voice only the changed chunks, re-make
  only the face clips whose audio changed, keep every approved clip (stock pins, generated clips, photos,
  face clips). W47 cost 148 HeyGen credits because faces were re-made twice for new looks; a normal
  episode is ~100–110.
- **Gap still open:** the render rebuilds the whole episode (~2.5 h) even for a one-segment change; a
  segment render (rebuild the changed segment, splice it at its section boundary) is the next build.
  Built 2026-12-08 for the final pass (see the 2026-12-08 segment-render entry).
- **Stock pins:** a re-render re-searched Pixabay and swapped 9 of 59 approved clips. Fixed with
  reviewed/<week>/stock_pins.json (visual_assets.stock_pins / fetch_pinned).
- **Quality:** the founder rated the generated HeyGen clips (house palette, made for the line) far above
  stock. Generated clips are the default from W48; stock is the fallback.
- **Higgsfield:** deferred by the founder (2026-11-22); revisit for a few cinematic showcase shots, PLUS monthly.

## 2026-11-22: story ranking — stories are ranked, not articles (founder-approved plan)
Plan: `docs/plans/2026-11-22-news-ranking.md`. Why: 17 new regional outlets add ~80 AI items a week, and W47's
30 seats had gone to vendor blog posts while a 117-article story was left out.
- **Rank stories, never articles.** `pipeline/ranking/cluster.py` groups the scored week into at most 20
  stories. The outlet count is shown and feeds the evidence score; it never multiplies a total (test:
  `test_many_outlets_on_one_story…`).
- **The model scores, the code adds.** `judge.py` returns 0–3 per criterion with a reason; its schema has no
  field for a sum. `rank.py` applies the weights (×3, ×2, ×1, ×1), the gates and the slots. A regional
  consequence of 2 or 3 is cut to 1 unless the named actor is found in the story's own sources.
- **Gates are pass/fail, not scores:** new since the last episode, a tier A/B outlet, enough for 60–180 s, not on
  the kill list. A failed story can be radar; a repeat with nothing new is out; a generic explainer goes to Shorts.
- **Shorts lines and the thesis carry no figure the sources do not** (`_invented_numbers`); such a candidate is dropped.
- **The founder decides before the script.** The "Ranking: <week>" issue shows scores and reasons;
  `/story <id> <slot|drop|auto> because <reason>` and `/story approve` (`story-decide.yml`, owner only). Every
  decision is logged in `data/ranking/<week>.json` and a change after approval needs a new approval.
- **One story = one unit, end to end:** the story id is on the plan segment (`story_id`), and the planner's
  segments are put in the approved order in code (`rank.align_plan`), whatever order the model wrote.
- **A story must keep the article it is named after (2026-11-23).** Choosing a story's articles by outlet tier
  alone dropped the lead article of a 47-outlet story; the link, the named-actor test and the writer all then
  read a different article. Enforced in `cluster.cluster`; test `test_the_article_a_story_is_named_after…`.
- **Channel rules that must never bend are code, not a judge's opinion (2026-11-23):** buy-or-sell headlines
  and routine version releases are flagged in `cluster.py` and gated in `rank.score`, whichever judge ran.
- **A review issue leads with the decision (2026-11-23).** The first Ranking report was three ten-column tables;
  what the founder has to weigh (a seat holding a slot at 8/21 over a 15-point story, two stories on one
  company) was only visible by comparing rows. `rank.checks` computes those lines and they come first.
- **A review issue is used from a phone (2026-11-23).** Typing `/story sfa3d quick because …` with a random id,
  one comment per move, and getting 17,000 characters back each time was the slow part. Numbers, several lines
  per comment, a short reply and one list kept current in the issue body: `scripts/story_comment.py`,
  `story-decide.yml`. A number is looked up in the list as it was shown, before anything moves, and one bad line
  applies nothing: tests `test_numbers_mean_the_list_as_it_was_shown…`.
- **A silent install failure looked like success** while building this: `pip install … > log; echo $?` inside a
  longer command reported the last command's status, and Python 3.15 had no wheel for a pinned package. Use
  Python 3.12 locally (what CI uses) and check the install by importing a package.

## 2026-11-22: W47-en release day
- **The release gate held the episode 1 h 40 min past its slot.** Every runner check met YouTube's sign-in wall, and the gate treated "cannot see" as "not ready". Fixed in `scripts/release.py`: a blind check releases at the release time and says so (test in `tests/test_release.py`).
- **LinkedIn was skipped without a word.** `phase_announce` posts only when `linkedin_post_en` exists (W46 had it in `reviewed/<week>/meta.yaml`; W47 had none) and logs nothing otherwise. Open: write the post text with the publish pack, and make a missing text fail loudly.
- **Facebook Page post by hand** in Meta Business Suite (composer, Instagram unticked, caption plus link). Instagram needs the Short's video file on the Mac; the browser upload takes 10 MB at most.
- **Source links in the description were too long** (founder): Google News redirect links ran to 278 characters. `publish/description.py` now writes the publisher's own link without tracking parameters (`short_sources`, `clean_url`; tests in `tests/test_short_links.py`). No link shortener: the viewer should see the outlet's domain.
- **Meta's developer sign-up never sent its SMS code** (two UAE numbers, both "Not confirmed" on the account), so the direct Instagram and Facebook route had no token. Founder 2026-11-22: post through Buffer instead (this replaces "no third-party service" of 2026-11-13 for these two platforms only). `social.Buffer` posts each Short as an Instagram Reel and a Facebook Page Reel from its public release URL, and the episode as a Facebook link post in `phase_announce`; it reads the post's status back until `sent`, and a post still sending at the deadline is `unconfirmed`, never retried. Needs one secret, `BUFFER_API_KEY`; the direct route wins when its own tokens exist. `connect` check lists the Buffer channels. Not yet proven on a real post: Buffer fetching a GitHub release link (it redirects) and Facebook Reels over 60 s.
- **Composio, not Buffer, carries Instagram and the Facebook Page** (founder, same day: he already has a Composio account and wants the smallest footprint; nothing was connected to the Page before). `social.Composio` calls Composio's REST execute endpoint: Instagram Reel (container, publish, permalink), Facebook Page Reel (marked AI-generated) and the episode's Facebook link post. Secrets: `COMPOSIO_API_KEY`, and `COMPOSIO_USER_ID` when the connections sit under a named user. Order: the platform's own token, then Composio, then Buffer (`social.relay`). A publish call with no answer or no id back is `unconfirmed`, never retried. Instagram gets no AI-generated flag this way (Composio has no field for it), so the caption's disclosure line is the only label there. Proven 2026-11-22 on W46-en Short 1 (instagram.com/reel/DgDXalEmdRh): the posting permission, `ig_user_id: me`, hashtags in the caption and a release link that redirects all work for Instagram. The API key must be created with "Tool execution (Legacy): write" (off by default, and a key's permissions cannot be changed later). Connecting a platform makes every approved, overdue queue entry for it post on the next hourly run: seven old Shorts were held (`skipped` with a note) before that happened. Not yet proven: a Facebook Page Reel and the episode link post.

## 2026-11-23: health check — a silent failure must not look like a quiet day
- 200 runs were green while only the weekly job told anyone about a failure. A refused sign-in, a post dropped after
  three tries (status `skipped` with an `error`) and a stopped news watch all looked like nothing to do.
- **Enforced in:** `.github/workflows/health.yml` + `scripts/health.py` + `pipeline/publish/health.py`. Daily 07:07
  Gulf: connections by identity (first run records who each sign-in reaches in `data/health.json`; a different or
  missing account later is an alert), the posting queue, the news watch's last run and item count, and each scheduled
  workflow's last SUCCESS against `health.max_age_hours` in settings. On-demand workflows alert the moment they fail.
  One issue, "Health: needs a look"; it closes itself when all is clear.
- **Kept honest by tests:** a new workflow fails `tests/test_health.py` until it is either scheduled with a limit in
  settings or named in health.yml's `workflow_run` list.

## 2026-11-23: the episode's announcement — once per channel, and never silently missing

- **What happened (W47-en):** the first announce run posted nothing and finished green (the plan had no announcement
  text). The second posted to LinkedIn; the Facebook Page got nothing and the log did not say so. Nothing recorded the
  LinkedIn post, so a third run would have posted the episode there twice.
- **Fix, and where it is enforced:** `pipeline/publish/announce.py` posts each channel once and keeps the result in
  `data/announced.json` (committed by weekly.yml even when the run fails). Missing text or a failed channel fails the
  announce run, which raises the usual run-failed alert. `tests/test_announce.py`.
- **Also:** the connection report no longer says "Instagram: not connected" when Composio carries it, and the
  breaking-Short message names the channels from settings (TikTok as drafts).
- **Not done:** TikTok has no identity check. Its sign-in changes on every use, so a second job reading it could
  break posting; it stays "sign-in saved".

## 2026-11-23: what a face clip costs on HeyGen's API (measured, one clip)

- Workflow `heygen-cost`, action `face-test`: look D v3 as a still image plus a W47 sound file, POST /v3/videos
  (`type: image`, 1080p, default engine). **$0.40 for 10.06 s**, ready in 101 s. Wallet 1.68 → 1.28 USD.
- W47-en had 11 face clips, 53.7 s in all: about **$2.13 an episode** at that rate. One data point: whether HeyGen
  bills by the second or in blocks is not known.
- The API key spends a prepaid USD wallet (auto-reload off), separate from the plan credits the connector spends.
  Speech from the API comes out of the same wallet; an empty wallet refuses the call (HTTP 402).
- GET /v3/usage returned an empty list although calls had been made: do not rely on it for charges; read the wallet.
- **2026-11-23: face clips run on their own.** When a week has no `reviewed/<week>/voice.yaml`, assemble makes
  the face clips through the API after the speech (`pipeline/video/faces.py`, `video.heygen.auto_faces`), from
  `face_image`. A clip is asked for once (Idempotency-Key = picture + sound), each finished clip is written to
  voice.yaml at once, and the phase refuses before spending when the wallet holds less than 1.25 × the estimate.
  A hand-made voice file under reviewed/ is still used exactly as it is. The daily health check warns when the
  wallet is under `health.heygen_min_usd`. Tests in `tests/test_faces.py`. Not yet run on a real episode.

## 2026-11-23: story grouping, measured on the live W48 items before Friday's first ranked run

- **Verbs were tying unrelated stories together.** Any two shared headline words made one story, so ServiceNow
  items ("raises … sees") sat inside an IMF story, and "Saudi Arabia announces new tax" inside the SDAIA
  universities story. A story's articles go to the writer as its sources, so this could put the wrong source under
  a story. Fix (`pipeline/ranking/cluster.py`): one shared word must be a name (capitalised inside sentence-case
  headlines), and two words that name one thing ("Saudi Arabia", "Wall Street") count once.
- **One event was told as several stories** (the Anthropic IPO: four of the top 30). Joining them by headline
  words was tried two ways (a story's repeated words; votes between members) and both lumped unrelated Microsoft,
  Google and Nvidia stories together. So the judge now names a story that reports the same event as an earlier
  one (`same_event_as`) and `rank.merge_same` joins them in code. Not yet seen on a live judge run.
- Tests in `tests/test_ranking.py`. Still in the live list: off-topic items the AI filter lets through (an
  archaeology story, climate talks) and newsletter round-ups ("Morning Briefing").
- **2026-11-23, two dry runs with the live judge (workflow `rank-dry`, prints only):** left optional, the
  same-event answer came back empty and nothing was joined; made required with an example, the judge joined
  exactly the three extra Anthropic IPO stories (20 → 17) and nothing else. Seen in the same runs and NOT fixed:
  the judge's totals moved between two runs on the same items (SDAIA 16 → 9), the IPO story was killed as "no
  regional consequence" with Abu Dhabi's MGX in its headline, and an off-topic climate-talks item took a Quick
  slot. Read Friday's ranking with that in mind before approving it.

## 2026-11-23: messages about where a release goes are built from the code that sends it
A read-only check found the founder could not tell from the pipeline's messages where anything went. The
`publish` reply named only LinkedIn and Facebook and said "unlisted" while the setting is private; the "ready"
message named every configured platform, connected or not; a platform with no secrets was skipped at info level;
WhatsApp alerts had been off for weeks with nothing saying so; `docs/SOCIAL.md` still said no third-party
service, TikTok private, and Facebook native video.
- **One table of secrets, one status function** (`pipeline/publish/release_status.py`). `social.posters`, the
  `publish` reply (`scripts/release_plan.py`) and `channels_line` read it. Test: `tests/test_release_status.py`.
- **Off is allowed, silently off is not.** A skipped platform is a warning, a `⏭️` line and a note on the queue
  entry; alerts that are off log once per run and add a note to the health report.
- **A workflow that only needs to know whether a secret is set gets a flag, not the secret**
  (`${{ secrets.X != '' && '1' || '' }}` in `approve.yml`).
- **A status read from the environment is only as good as the job's environment (2026-11-24).** The day after
  the status function shipped, every "Ready to check" message said "To publish to nowhere yet (no platform is
  connected…)": the step that writes it had no platform secrets, so all five read as off. The tests passed a
  `have` function and never ran the real job's environment. Now the step carries the same set-or-not flags as
  `approve.yml`, and a test checks every step that writes the message has them.
- **A message hard-coded in a workflow drifts.** The old reply was a shell string; the new one is printed by code.

## 2026-11-23: chapter pictures — YouTube makes them days late; our gate could never have helped

- **Measured from the founder's Mac (no sign-in wall there):** W47-en, one day after going public, has its frame
  previews and 11 chapters, every chapter still on the main thumbnail (`hqdefault.jpg`). W46-en, which looked the
  same 1.5 days after upload, now has its own picture on all 10 chapters (`hqdefault_<ms>.jpg`). Other channels'
  chaptered videos from the same search: those two to three days old have their own pictures (one with 6 views);
  those under a day old do not; one three-day-old 3-minute video still does not.
- **So:** the pictures arrive roughly two to five days after publishing, whatever the channel, and nothing in the
  upload or the API sets them. The 2026-11-18 premise ("wait a few hours") was wrong by an order of magnitude:
  `publish.chapter_gate` cannot produce them and only risks a late release (W47-en went out at 18:40 Gulf, not
  17:00). Not known: whether the clock starts at upload or at going public.
- The check from GitHub runners is still blind (sign-in wall). Run `python scripts/youtube_video_check.py <id>`
  from the Mac for a real answer.
- **2026-11-23, HeyGen's API price list** (platform.heygen.com/pricing, readable only in a signed-in browser):
  Avatar 4 photo avatar $0.0385/s (Avatar 3 photo avatar $0.0165/s, the engine whose lip sync we rejected);
  speech $15 per million characters, at 50% off until 1 December 2026. W47-en at those rates: 14,939 characters
  of speech $0.22 and 53.7 s of face $2.07, about $2.29 an episode. HeyGen's docs give no supported way for an
  unattended job to spend plan credits: OAuth (the connector, `heygen auth login --oauth`) needs a browser
  sign-in and is described as for small trials; an API key always bills the prepaid wallet.

## 2026-11-23: explainer Shorts; and a weekly-Shorts mistake

- **Mistake:** the W47-en episode clips were queued and put to the founder for approval although the playbook has
  said since 2026-11-18 that weekly Shorts are off ("old news"). They were held before anything posted. Before
  queuing or proposing any post, read `config/monetisation_playbook.md`; `tests/test_release_status.py` now fails
  when an unapproved weekly Short waits in the queue.
- **Explainer Shorts built** (`pipeline/explainer.py`, workflow `explainer`): approving the ranking starts them.
  They reuse the breaking route (drafting, figure check, second-model check, render, `post <id>`), with their own
  instructions and a check that rejects words that date the Short. `explainer.max_per_week` is 2.
- Not checked: the spoken outro file is the breaking one (`shorts_outro_breaking_en.wav`); listen to the first
  explainer before posting it. Neither kind of Short goes through the legal flags yet.

## 2026-11-23: viewer feedback on structure (fact vs analysis, the end user, a closing bottom line)

- A colleague asked for facts first and all analysis after; viewers praised the regional take and asked for the
  end user's angle. Decided: analysis stays next to its story, but every deep story marks the switch (spoken line
  and a «شو يعني؟» card), "why it matters" carries one end-user line where honest, and a 45 to 60 second
  «خلاصة الأسبوع» closes the episode before the sign-off.
- Enforced in `config/monetisation_playbook.md` (Length and shape), the running-order brief (`rank.brief`,
  tested), the writer's structure prompt and both critic rubrics. First real use: the W48 episode; check that the
  bottom line holds no new figure and that the episode stays inside its length.

## 2026-11-23: HeyGen engines side by side (measured, workflow `heygen-cost`, action `face-compare`)

- Same still (look D v3) and same sound, 8 s English and 9.3 s Arabic. Charged from the API wallet:
  Avatar IV $0.28 and $0.35 (about $0.035 to $0.038 a second); Avatar 6 $0.70 and $0.90 (about $0.09 to $0.10 a
  second, 2.5 times Avatar IV); precision lip-sync of a finished clip $0.24 and $0.28 (about $0.03 a second, on
  top of the clip). The whole test, speech included: $3.45.
- `{"engine": {"type": "heygen-avatar-6"}}` IS accepted on `type: image` requests (HeyGen's Avatar 6 guide says it
  is not; the schema is right), and so is a top-level `motion_prompt` with it. All clips came back 1906×1080, 25 fps.
- Not decided: which looks best is the founder's call from the clips (`output/heygen_compare/`, not committed).
  The show still renders on Avatar IV.

## 2026-11-23: face clips moved to Avatar 6 (founder's choice after the side-by-side)
- `video.heygen.face_engine: heygen-avatar-6`; `faces.make_face` sends it and puts it in the once-only key, so a
  clip asked for again on another engine is a new clip. Remove the setting to return to Avatar IV.
- `face_usd_per_second` is 0.10 (measured $0.089 to $0.098). About 54 s of face costs about $5.40 per language,
  $6.75 with the wallet margin. The health floor rose to $15 so the warning comes before a render is refused.
- Clips already in a week's `voice.yaml` are kept as they are; only missing or expired ones are made on Avatar 6.
- Enforced by `tests/test_faces.py` (engine sent, engine read from settings, price not under the measured one).

## 2026-11-24: an outage is not news by itself (founder; the AWS alert-delay Short, dropped)
- What happened: the watch drafted a Short on an AWS outage that was nine days old, from one trade site, with no
  count of who was affected. It would have been the fourth outage Short in a week.
- Rule: measure the impact before giving an outage airtime. Outages matter, but not every one goes on everything.
- Fix: `breaking.outage_unmeasured`: an outage headline is drafted only when an article gives a count of who was
  hit (users, customers, flights, reports...) or `breaking.outage_min_sources` (3) outlets carry it. Otherwise it is
  recorded as skipped with the reason. The writer's rules also ask for the measured impact in the first three lines.
- Not covered in code: the age of the outage itself (the article was new, the outage was not). Check the date by eye.
- Enforced by `tests/test_breaking.py` (outage section, using the dropped AWS story's own article).

## 2026-11-24: the Shorts at 1.08 were too fast (founder)
- Cause: yesterday's fix sped the whole Short up by one number (0.94 to 1.08). One quick pace from start to end
  is tiring and the opening line goes by before it lands.
- Fix: the middle of a Short plays at `tempo_short_en: 1.04`; the opening line and the closing line play at
  that x `pace_short_ends: 0.9` (0.94, the episode's pace). The lines are found by the pauses in the speech
  (`voicefirst.pace_plan`); a read with no clear pause keeps one pace. Face clips keep one tempo (lip sync).
- Not yet heard on a real Short. Speed still does not add energy: that needs a livelier clone.
- Enforced by `tests/test_breaking.py` (tempo never above 1.05; first and last line slower).

## 2026-11-23: viewers found the Shorts slow
- Cause: Shorts inherited the episode's delivery. English speech ran at tempo 0.94, about 133 words a minute, with
  one picture every 6 to 7 s and an 18-word opening line (the OpenAI Short of 2026-11-23).
- Fix: `tempo_short_en: 1.08` for Shorts only (`voicefirst.for_short`, used when the folder has `breaking.yaml`);
  9 to 12 lines of 14 words at most, first line 10 at most (`breaking.SHAPE`, shared with explainer Shorts;
  `mechanical()` rejects a draft outside it).
- Not yet heard: the first Short drafted after this is the test. Speed does not add energy to the voice: the clone
  copies its calm sample. A livelier voice needs HeyGen's expressiveness setting (untried) or a clone recorded
  in a livelier delivery.
- Enforced by `tests/test_breaking.py` (pace section).

- **2026-11-23 — "Jensen Huang returns as CEO" got no breaking Short.** Two causes: three smaller stories had used the day's limit of 3, and the flagged headlines (Gulf Business, Gulf News) had no article text, so no draft could be fact-checked. Now a story carried by 5+ outlets at once goes past the limit (up to 2 extra a day: `breaking.big_story_sources`, `big_story_extra`), and a flagged story pulls in the same story from unflagged outlets for its text (`pipeline/breaking.py`).

## Dashboard reel numbers (2026-11-24)
- Instagram and Facebook post through Composio, so the dashboard reads their numbers there too
  (`scripts/channel.py` `composio_stats`). Composio's Meta app returns Instagram **likes** only:
  media insights (views) answer "Application does not have permission for this action", and
  Facebook reels have no post insights through its tools. Views for those two need the founder's
  own Meta app tokens (`INSTAGRAM_TOKEN`, `FACEBOOK_PAGE_TOKEN`), which `platform_stats` already uses when set.
- YouTube Analytics has no hour-of-day dimension: the dashboard's "best day" is by weekday only.
- **2026-11-28: the other platforms' reach is read from the founder's own pages, once a week.** No API gives our
  apps views for TikTok (unaudited app), Instagram and Facebook (no own Meta token) or LinkedIn (posting scope only),
  so the dashboard had no reach outside YouTube while TikTok alone carried about seven times YouTube's Shorts views.
  The local scheduled task `ai-this-week-reach-read` reads the four signed-in pages in Chrome and hands the text to
  `scripts/reach.py`; parsing, matching and totals are in `pipeline/publish/reach.py` (`data/reach.json`,
  `data/dashboard/reach.csv`, `reach_history.csv`). A platform that gives nothing keeps its last numbers and the
  script exits 1 naming it. LinkedIn counts impressions, not plays: never add it to the views of the others.

## 2026-11-24: a second breaking Short posted and the pipeline forgot it
Two `post <week>` comments a few seconds apart. The second run planned its entry, posted on all five platforms,
then hit a conflict saving `data/social_queue.json`; `social.merge_posts` kept only entries already on main, so
the new entry vanished. The run was green and its "Posted" comment was empty. A repeat `post` would have sent
it again.
- **A merge that takes "everything else from remote" drops what only this run knows.** `merge_posts` now keeps
  an entry that exists only in this run. Test: `test_merge_posts_keeps_an_entry_this_run_planned_and_posted`.
- **The record was rebuilt from the run log**, with the pipeline's own caption and approve functions, and marked
  `restored`. A green job is not a working job: the check was the queue on main, not the run's colour.

## 2026-11-24: the watch follows names, so a big story about anyone else is invisible
CrowdStrike's $43.9 billion purchase of Zscaler got no breaking Short. Traced through `data/news_watch.json`: the
big outlets reach the watch only through "<watched name> AI" searches, the 68 names cover models, agents and
chips, and neither company is one. One copy arrived by chance (Daily Sabah's "artificial intelligence" search),
and one outlet is below `news_watch.min_publishers`. Every stage worked; the coverage had a hole. Same shape as
the Microsoft 365 outage on 2026-11-17, which was fixed for outages only.
- **A search for big deals that bear on AI** (`ingestion.google_news_sites`, "Big deals"). Collected without the
  added "AI" word, but `always_flag: false`: flagged by the usual several-outlets rule, not on sight.
- **Checked against the day's real results**: the query's ten live headlines, run through `news_watch.update`,
  flag the CrowdStrike deal with four outlets (test `test_the_headlines_the_big_deals_search_returned…`).
- **Still open:** regulation, telecoms and other stories outside the three tracks have no search of their own.
- **Google News refuses a burst of searches from one machine (429, then 302).** Three test queries in a row from
  the Mac were blocked; the check was done in a browser.

- **2026-11-27, Shorts (founder: "add real faces of people when we mention them, photos of HQs"):** breaking and
  explainer Shorts could only use library clips and cards. They now draft `photo: <name> | Name, role` and
  `photo: <Company> headquarters` shots (one `VISUALS` rule in pipeline/breaking.py shared by both); mechanical()
  refuses a photo of anyone the articles do not name, and a repeated photo. Each Short's caption credits the
  Wikimedia author and licence (pipeline/publish/social.py `photo_credits`).
- **2026-11-27, Shorts invite comments (founder: "invite people to participate"):** the spoken closing question came
  in the last seconds and nothing showed it. Each breaking and explainer Short now drafts a `question` (at most 12
  words, answerable in a word or two, never money, law, tax or health; checked in mechanical()). It is shown on the
  end card with "Answer in the comments", leads the caption on every platform, and is posted by the channel as the
  Short's first comment on YouTube (the API cannot pin it). The founder answers comments himself; nothing replies automatically.

## 2026-11-28: W48-en preview rejected by the founder ("what I should see is a production-ready video")
Faults in the first English render, and where each fix now lives:
- **Arabic on an English episode** (title cards, number-card labels): the director prompt said "Arabic explainer"
  for every week. `director.SYSTEM` now names the week's language, `director.wrong_language` refuses Arabic in an
  English week's markers, and `visual_assets.build` drops any Arabic title or label that still reaches an
  English render.
- **"<Company> headquarters" name cards**: the no-photo fallback was a bare title card. It is now the house tech
  animation, and buildings come only from hand-checked files in `config/photo_pins.yaml`.
- **Wrong people and places**: "Hamdan bin Mohammed bin Rashid Al Maktoum" matched "Mohammed bin Rashid Al
  Maktoum", and "HUMAIN" matched a Paris street. `photos.names_person` requires the name as one run of words, not
  after "bin/ibn". A photo only sits under a sentence about that person (Trump's photo had run under the Nvidia
  CEO line).
- **Off-topic footage** (an alien, the moon, a rocket, a lantern, a kaleidoscope, an "on air" desk):
  `visual_assets.NEVER` rejects these even when a shot's own search asks for them. The director is told to use
  concrete, on-topic footage.
- **Figures cut off** ("more than $30 billion" ran off the top): `number_size` keeps a figure on one line.
- **Repetition across episodes**: stock clips are recorded at publish in `data/stock_used.json` and never used
  again in a later episode, the same as photos.
- **Process**: I sent the preview without watching it. From now on I go through every render's contact sheet
  against this list before the founder sees it.

## 2026-11-29: what Claude costs was never recorded
The founder asked for an enhancement plan "now that we have more tokens"; nobody could say what an episode or a
Short costs, because `pricing` was empty and only the Arabic episode run wrote `usage.json`.
- `pricing` in `config/settings.yaml` now holds the five prices per model (input, output, cache read, 5-minute and
  1-hour cache write), read from the pricing page on 2026-11-29. A test fails if a model the pipeline uses has none.
  **Re-read the page when a model id changes**: the cost in the review issue is only as right as these numbers.
- `pipeline/usage.py` prices cached tokens at their own rates and reports tokens and dollars **per step**, so the
  expensive step is visible. A cache write with no price gives no cost, never a low one.
- Every breaking and explainer Short keeps `usage.json` in its folder (`breaking.keep_usage`). A draft that was
  refused adds its tokens to the next Short written in the same run.
- The critic's brief and script are marked for the 5-minute prompt cache: a round scores the same script two or
  three times in a row. The saving is small (about 13k input tokens a sample at $4 per million); output and
  thinking tokens are most of the bill, so do not expect caching to pay for new checks.
- The English script is written at the same effort as the Arabic one. Opus 5.5 defaults to `medium`, and
  `translate._ask` sent no effort. Still on the default: the editorial plan, the critic, Short drafts, the
  explainer episode, the newsletter and the inbox.
- Not recorded yet: the ranking judge, radar tagging and the inbox (their jobs write no `usage.json`).

## 2026-11-29: the pipeline looks at its own picture (visual check)
The founder was the only one looking at the picture: the W48 English preview went out on 28 Nov with Arabic on
an English episode, photos and footage that did not match the line, and off-topic stock. "I go through every
render's contact sheet" was a promise with no contact sheet behind it.
- `pipeline/post/visual_check.py`, run at the end of the edit (`run_pipeline._visual_check`): the shot list is saved
  (`shots.json`; it used to be thrown away), one frame per shot is taken from the FINISHED video and tiled into
  `contact_sheet.jpg`, code flags a shot under `visuals.min_shot_seconds`, a finder model (Sonnet) reports every
  doubt, and a verifier (Opus, told the flag is wrong unless the frame clearly shows it) keeps only what stands.
- The result goes first on the review issue's "ready" comment (`scripts/visual_check.py line`), and a breaking
  Short posts on its own only when the picture passed too.
- `post.visual_gate` is `warn` until a real episode shows how often it is wrong; `block` then holds the preview
  until each flag is answered in `reviewed/<week>/visual_ok.txt` as `(shot number) why it is fine`.
  **Founder 2026-12-04: stays on `warn`**, so a wrong flag can never hold the Sunday slot. The same day he kept
  "hear a voice change before rendering it" a written rule: no render is refused for a missing `voicelisten` run.
- A shot nobody looked at (no frame, no answer, an outage) is **unchecked**, never clean, and a check that did not
  run says so and never holds an episode.
- **What it cannot do:** it never names a real person from a face, so the right-person check stays in
  `post/photos.py`; one frame per shot misses a fault at a clip's start or end; a Short's own hook and end cards
  are not looked at.
- To look at a render that already exists: the `visual-check` workflow (week name; reads the previews branch).
- **First real run, W48-en preview of 29 Nov (138 shots, $0.91):** the finder doubted 41 shots and 13 stood.
  Two were wrong: number cards caught mid count-up ("4" on its way to "5 gigawatts"), so cards are now looked at
  0.4 s before they leave. Of the rest, four were looked at by hand and all four were real: a label listing the
  Abu Dhabi partners over a line about Saudi Arabia's PIF, stock footage with made-up numeric readouts, a sci-fi
  corridor for "data center corridor", and gold particles where "Dubai skyline at night" was asked for. Seven
  more are abstract animation under a concrete line. **Founder 2026-11-29: keep flagging them.** Particles, light
  flares and tunnels under a line about a named place, person or product are a fault, so the checker's brief
  keeps them under off-topic, and the director and `visual_assets` should stop falling back to them there.

## 2026-11-29: the second look (an independent fact check with the passage copied)
Nothing checked that a cited article SAYS what the sentence says. The source map (Sonnet) names the article and
code checks figures and attributions; the critic never sees the sources; a Short had one Sonnet check capped at
2,000 tokens, thinking included, and no legal flags.
- `pipeline/scripting/second_look.py`: the main model re-reads every claim the map calls sourced and must copy the
  supporting passage word for word. **Code confirms the passage is in a cited article**: "supported" with a
  made-up, misplaced or two-word passage fails. Verdicts: supported, overstated (a plan told as done, a company's
  claim told as fact), contradicted, unsupported.
- Runs on the Arabic script, the English script (`source_map.build(second=…)`) and every Short
  (`breaking.extra_checks`, which also runs the legal word lists on the Short's lines). A Short keeps the result
  in `second_look.md`.
- `scripting.second_look.mode` is `warn`: doubts are listed in `source_map.md` under "Second look" and nothing is
  held. `block` makes them count as unsourced (the sources gate then holds the render) and sends a Short back to
  the writer. Switch after a real week has shown its false-alarm rate. **Not yet run on a real script.**
- A claim nobody answered for is reported as not re-read; an outage says so and never stops the week or a Short.
- The Short check's limit is 8,000 tokens (was 2,000).
- Not covered: titles, thumbnail words and descriptions are still checked by nothing but the prompt.

## 2026-11-29: the founder's rules are a checklist, and today's notes are on it
The W48-en notes of 29 Nov (a second "welcome" mid-episode, "Jordanian firms" in the English edition, "Hype",
an unattributed "first") were fixed in that week's script and written nowhere: the next script would have
repeated them. The older lessons were read by every pass and answered for by none.
- The four notes are now lessons in `config/lessons_editorial.md`; the playbook's sign-off line and the explainer
  prompt say "like" (they still said "Hype").
- `pipeline/scripting/rules.py` turns every lesson in that file into a checklist line. A reviewer (the main model,
  high effort) answers pass / fail / not applicable for each rule, quotes the words and gives the fix. Code drops
  invented ids, reports skipped rules as not checked, and looks for the quote in the script.
- Arabic script: broken rules get ONE rewrite (`ScriptEngine.rules`), the check runs again, and that second result
  is `rules.md`, shown on the review issue. English script: checked and reported, not rewritten.
- **A founder note about a script goes into `config/lessons_editorial.md` the day it is given.** That file is the
  one source; nothing else needs editing for the rule to be checked from then on.
- **First real run (dry run on the W48-en script as it stood before the founder's notes, $0.12):** 6 rules
  broken. It caught "any Jordanian company" (with the card title and "Jordan included") and "give it a Hype", as
  the founder had. It got the introduction rule wrong: my first wording allowed one welcome after the first story,
  so the checker blamed the closing bio and passed the line the founder had cut. The rule now says what he did:
  in the English edition, no welcome in the middle. **Settled 2026-12-04 (founder): no second welcome in any
  edition.** The writer's prompt, the Arabic style guide and `lint_opening` already say so since later on 29 Nov
  (a second «أهلاً فيكم… معكم وسام» in a later section is reported as `welcome`), so nothing changed in code.
- The rule "the English edition speaks to the region" is my reading of two edits (Jordanian company → system
  integrator; "Jordan included" cut). **Confirmed by the founder 2026-12-04.**

## 2026-11-29: story choice (duplicates, age, the judge, the daily cap)
- **Same story, second Short.** 28 Nov: "Hackers breach one of US military's largest cloud computing platforms"
  and, ten hours later, "Pentagon refuses to confirm reported hack of Air Force cloud system" each became a Short.
  The headlines share one key word. `breaking.recent_titles` now also returns each drafted Short's own name
  (air-force-cloud-breach), which shares two with the follow-up.
- **Old events.** The writer states `event_date` (the day the event happened, as the articles give it) and code
  compares it: older than `breaking.max_event_age_days` (3) gets no Short and no second try. The AWS outage Short
  of 24 Nov was nine days old. An article that gives no date is not caught.
- **The judge reads the articles.** It read 500 characters of each on Haiku; it now reads all 2,500 that ingestion
  keeps, on Sonnet (`ranking.model`, `ranking.body_chars`). Not yet run: whether the scores are steadier is to be
  seen on Friday's ranking.
- **Daily cap.** `breaking.max_per_day` 2 (was 3) and `big_story_extra` 1 (was 2): seven Shorts went out on
  28 Nov, four had no views on YouTube that evening, and the founder had asked for one or two a day (2026-11-24).
- Short drafts may use 16,000 tokens (4,000 before; thinking counts against the limit).
- **Second look, first real run (same dry run, $0.22):** 57 sourced claims re-read, every copied passage found
  in its article, none failed. On a script the founder had already reviewed that proves the mechanics, not that
  it catches an overstatement.

## 2026-11-29: reach (what was and was not built)
- **Built:** `pipeline/performance.py` shows the Short writer which of our Shorts were watched most and least on
  TikTok, counted in code from the weekly reach read, as a hint for the title and the opening line. It stays
  silent until there are 8 dated Shorts at least 2 days old (9 are dated today, too few are old enough).
- **Not built, on purpose: "several openings, the best one picked".** Nothing we measure can say which opening
  is better: no platform gives us watch time per second for a Short, so a model choosing between openings would
  be guessing with confidence. The measurable version is to post variants and compare, which needs the founder's
  decision on how many Shorts a day carry a variant.
- **Not built: anything specific to TikTok or LinkedIn.** The numbers say where the viewers are, not what to
  change there. The daily cap (two breaking Shorts) is in the story-choice entry above.

## 2026-11-29: no welcome, in any edition (founder)
The founder confirmed that "no second intro" applies to every edition. The welcome after the first story, which
the writer's structure and `lint_opening` had required since 2026-11-26, is gone.
- Writer's structure (`scripting/prompts.py`): after the first story, one sentence on the episode's theme; no
  greeting and no «معكم وسام» before the sign-off. The translator leaves out a welcome if the Arabic has one.
- `lint_opening` now has one rule, `welcome`, for a greeting ANYWHERE in the script, in either language.
- `ensure_host_intro` puts the approved host line in the sign-off, before the goodbye, when the script has no
  Welcome section; a script that already says the full name in other words is left alone (W48-en says "Turkey"
  where the approved line says "Türkiye": without that guard it would have introduced the host twice).
- The style guide's two lines that taught «أهلاً فيكم» are rewritten, and the lesson is in
  `config/lessons_editorial.md`, so the rules checklist answers for it on every script.


## 2026-11-29: W48-en founder notes, round two
- Introduction right after the hook, once (`script_format.ensure_host_intro`, `lint_opening` rules `intro-missing` /
  `welcome`, writer and translator prompts); more [Face] beats; generic "system integrators"; "like" not "Hype".
- Arabic names in English speech: `config/pronunciations_en.yaml` → HeyGen inline IPA (`tts.pronounced`), English
  phones only (ħ, ʔ, q, x are refused). Subtitles keep the spelling.
- Livelier delivery per week in `reviewed/<week>/speech.yaml` (excited tag, warm sign-off).
- No shot under 3 s (`visuals.min_shot_seconds`); the fill after a long card is the house animation, not a stock search.

## 2026-11-29: a pin keeps a bad clip as faithfully as a good one (W48-en)
The visual check flagged a gold particle tunnel for "dubai skyline at night", stock with made-up numeric readouts
for "cyber security operations center" and a sci-fi corridor for "data center corridor", in two renders running.
All three were in `reviewed/2026-W48-en/stock_pins.json`: pins are copied from an earlier render's
`stock_used.json` as "the approved render's clips", so a clip nobody had looked at was locked in and every
re-render kept it.
- Fixed for W48-en by pinning clips looked at on Pixabay first (202987, 14900, 377882), moving a partners label
  that sat over the next story's line, and using title cards where no checked photo existed. The re-render's
  visual check dropped from 13 flags to 8, and the four fixed shots were confirmed by eye.
- **Before pins are written from a render, that render's visual check should be clean for the pinned shots.**
  Not enforced in code yet.
- Pixabay had no landscape Dubai skyline clip: every match was vertical. A place the library cannot show needs a
  different picture in the script, not a search that falls back to an animation.

## 2026-11-29: re-render only what changed; 4K only for the published version (founder)
- The W48-en notes took six full renders (about an hour each, face clips re-made every time, $7+ on HeyGen per run).
  Now `voice_week` keeps every unchanged line's audio and face clip, and the visuals keep every unchanged shot
  (cache keyed by kind, subject, length and repeat, with its credit and stock row), so a note costs only its own lines
  and shots plus the final encode.
- Previews are 1080p without the upscaled 4K master (it took a large share of the 16-min final pass). `publish` now
  renders natively in 4K (`final4k`) and that run publishes: it needs about 3 hours before the slot.

## 2026-11-29: the first native-4K renders died at the labels (W48-en)
- Two `final4k` runs failed after about 85 minutes with "label topic_10.png was planned … but is not in the picture".
  The labels (topic chips, questions, on-screen text, the AI-twin line) were still rendered 1920 wide, so on a 3840
  picture they sat half size in the top-left quarter; the drawn-label check stopped the edit, as it should.
- Enforced: `overlays.label_scale` reads the picture's width and `render_card` renders the same page enlarged
  (`tests/test_overlays_4k.py`). Reproduced locally on a 4K clip: old size fails the check, new size passes.
- A new render size is a new code path: try it on a short clip before a 100-minute run depends on it.

## 2026-11-29: the founder's name came out wrong, and the livelier delivery was not wanted (W48-en)
- The phonetic spelling added for "Wissam Kishek" made the voice say the name wrong. Removed from
  `config/pronunciations_en.yaml`; a test keeps it out. Other Arabic names keep theirs.
- **2026-12-04, the Arabic voice:** «كيشك» also came out wrong ("ke-sh-ek" with a clear sh is right). The founder
  heard eight short HeyGen clips of the intro line and chose "Kishshek" (`config/pronunciation.yaml`; subtitles keep
  «كيشك»). The marked spelling «كِشِّك» sounded right too but cannot be used: `speakable` strips vowel marks after the
  map. A name is settled by ear, on clips that differ only in the name (same line, same seed).
- The W48-en `speech.yaml` (excited, warm sign-off, faster, more pitch) is removed: back to the plain delivery of
  W46 and W47 until the founder fixes the voice at source in HeyGen and ElevenLabs.
- A delivery change re-voices every line, so the edit is re-timed; the shots and cards are reused.

## 2026-11-29: the first 720p draft stopped at the same label check
`label_scale` only ever enlarged (`max(1.0, …)`), so the 1920-wide labels sat over a 1280-wide draft and the
drawn-label check stopped the edit after 27 minutes. It now scales down as well (2/3 for 720p), checked locally on
a 1280x720 clip (`tests/test_overlays_4k.py`). Any new render size: try one label on a short clip first.

## 2026-11-30: a small change took four 4K renders and a night (W48-en)
Measured on run 46303557014 (84-minute render step, 4 CPUs): visuals 24 min, edit 11, labels 13, final pass 11,
re-voicing 16. Two renders had failed on a 4K-only label fault and one had the founder's name wrong.
- **Labels and captions are one encode** (`subtitles.burn_in(cards=…)`, `post.overlays.one_pass`). The label pass
  was a full-length encode of its own. The old checks stay (frame count, latest label in the picture,
  `post/smoke.one_pass_fault`); if either fails, the labels get their own pass as before.
- **A shot is reused when its length moves a little.** Clips were matched on their exact length in frames, so a
  re-voice remade 124 of 137. Each clip is now made `visuals.reuse_spare_seconds` longer than its shot, cut to
  length in the edit, and kept while it is long enough (`visual_assets.build`). The first 4K render of a week is
  still made from nothing: previews are 1080p and a clip belongs to one picture size.
- **Hear a voice change before rendering it**: phase `voicelisten` voices only the changed lines and gives back
  one audio file of them (`pipeline/video/listen.py`). No presenter clip and no picture are made; the render that
  follows keeps that audio. Run it after any change of words, delivery or pronunciation.
- **A new size is tried on six seconds first**: a 4K publish render starts with `post/smoke.run`, a short cut
  through every picture pass at that size, before any speech or presenter credit is spent (`post.size_test`).
- **A card's hold is worked at 3840x2160 at most** (`visual_assets.oversize`). At 4K every held frame was scaled
  to 7680x4320 and back for the slow push-in: 10.8 of the 24 minutes of visuals. 1080p is unchanged.
- **A publish render is refused without its announcement text** (`announce.text_fault`,
  `publish.require_announcement`). W48-en went public first and the LinkedIn and Facebook step failed afterwards.
- Not done: a faster machine (needs a spending decision).

## 2026-11-30: the seven explainer drafts (visual review)
- **A third of the picture was the purple network.** Every shot without footage (the `_cap_cards` filler after a long
  card, a failed stock search, an unpinned photo, a failed asset) became `tech_motion`. Now one `house()` choice in
  `visual_assets.build`: the network within `visuals.house.network_share` (5%) and never two within 60 s, then an
  unused clip from `config/clip_library.yaml`, then the gold-line backdrop. Kept fallbacks are not reused from the
  shot cache, so the next render re-chooses them.
- **"Faint" headline cards were not a fault:** the frame grid caught a card mid fade-in (0.6 s). Number cards count up,
  so a still can show an in-between figure ("14 billion" on the way to 27). Read a grid frame twice before calling it.
- **Press headlines on source cards** obey the official-sources rule: a headline naming a war ("…hit by Iran strikes")
  or asking a verdict question ("…Will it pay off?") shows "Report by <outlet>, <month>" (`card_headline`).
- **Stock** naming a country the line does not name is refused (`COUNTRIES`: a map of India behind US export rules).
- **Heads of state, royals and ministers** are shown only from a pin in `config/photo_pins.yaml` (`photos.needs_pin`);
  without one the shot is a name card. Pins are added only after checking the file by eye.
- **The AI-twin disclosure** now also steps past full-screen cards, not only cue cards (it sat on a number card's label).

## 2026-11-30: rendering the 4K version on the founder's Mac was measured and dropped
- **Measured** on W48-en at commit 7fdcb68 (M2 Pro, 10 cores, against GitHub's 4-vCPU runner, run 46362405013): the same
  post-production stages took 1930 s on the Mac and 4261 s on GitHub, 2.21 times faster.
- **The upload undoes much of it.** The render's output is 5.55 GB and has to go back to GitHub for the publish step. At the
  Mac's measured 50 Mbps that is about 880 s at best; GitHub's runner uploads it in 141 s. Render plus upload: 73.4 min on
  GitHub, 46.8 min on the Mac, 1.57 times faster, about 27 minutes saved once a week.
- **Not worth its cost:** a self-hosted runner on a public repository, a workflow that must run on two operating systems,
  and a dependence on a laptop being on. Founder's decision: stay on GitHub's runners.
- **The Mac's hardware video encoder is no help.** At 4K it was slower than libx264 `veryfast` (34 s against 21 s for one
  minute) and scored lower at the same bitrate (VMAF 94.7, worst frame 70.3, against 97.2 and 94.9).
- **Where the time is,** on any machine: the cards stage (850 s on GitHub, and the stage that gained least on the Mac) and
  the size of the week's output. Measure a transfer before quoting a speed-up that depends on moving files.

## 2026-12-01: the cards stage, measured before it was changed
- **Where a card's time went** (4K, M2 Pro): about 3 s capturing its 30 build-in frames in Chromium and about 2 s in
  ffmpeg. In processor time ffmpeg was four-fifths of it: one card already kept about three cores busy.
- **Three changes, each giving the same picture.** Chromium's fast PNG capture (`Renderer._frame`: the same pixels, half
  the capture time). The card scaled once before its hold instead of once per held frame (`card_clip`: a byte-identical
  clip, 12% less processor time at 4K, 30% at 1080p). Cards made two at a time (`CardPool`, `visuals.card_workers`).
  Together: 26 cards at 4K in 78.6 s against 192.9 s on the Mac.
- **Not used:** JPEG frames (faster still, but one chroma channel moved by 1 of 255, in the JPEG itself) and more than
  two workers (four gave the same time as two).
- **A guess that was wrong:** "three of four processors sit idle during the cards" was read off the code, not measured.
  Count the busy cores before promising a gain from running things side by side.
- **Measured on GitHub the same day** (W48-en at 4K, run 46578342847 against run 46362405013): the visuals stage took
  801 s against 1938 s, and the render job 55.5 minutes against 90.7. The stages nobody touched also ran 1.38x faster
  (2006 s against 2760 s), so one run each cannot separate a faster machine from the change. Discounted by that, the
  visuals stage is about 1.76x faster, and that still includes the earlier removal of the 8K working size. No card
  failed and nothing pointed to memory trouble with two workers.
- **A second run settled it** (run 46616758432): its untouched stages took 2758 s, the same as the baseline's 2760 s, so
  the first run had simply drawn a faster machine. On a like machine the visuals stage took 1044 s against 1938 s
  (1.86x, 894 s saved) and the render job 75.1 minutes against 90.7. Plan on about 15 minutes saved per 4K render, and
  on the job length swinging by 20 minutes with the machine GitHub hands out. (Stock rules changed between the two
  runs, so the stock share of the stage is not strictly like for like.)
- **Side by side costs more work on four processors:** the cards took 1224 s of work in total against 850 s, because
  the two workers compete with each other and with the stock encodes. The stage ends sooner only because the work
  overlaps. Compare a run's unchanged stages before crediting a change with the whole difference.
- **The first-frame wobble, found and fixed:** a number card's first frame came out three ways in eight identical
  runs. The build-in began playing when the page loaded, and the first capture could catch the figure part-way through
  its fade before the first seek took hold. The build-ins now start paused (`INTRO_CSS`), so a frame shows only the
  time it was seeked to: eight runs in eight give the same first frame at 1080p and six in six at 4K, and every other
  frame is byte-identical to before. Anything captured frame by frame must never run on the clock in between.
- **Where the rest of a 4K render goes (profiled 2026-12-01, W48-en on GitHub: edited cut 840 s, final pass
  1111 s).** The edited cut decoded every finished visual clip and encoded it again at the same size and settings
  (131 segments, no dissolves). In the final pass the captions cost almost nothing (about 1 s on 30 s of 4K, as long
  as the frame size is passed as the pipeline does); the seventeen label overlays add about half again to the
  encode, and cropping the label images does not help, because the cost is per overlay, not per pixel. A faster
  encoder setting saves a quarter to a half and makes the file 1.7 to 4 times larger.
- **A finished clip now goes into the cut by copy** (`edit.copyable`, `tests/test_edit_copy.py`). A clip of the
  cut's size, rate and format is cut to its shot's frame count without a second encode: 0.1 s against 7.8 s for a
  30 s 4K clip on the Mac, and one generation of loss less on every visual. Cutting by copy is exact only without
  B-frames (with them, cuts at 98, 101 and 103 frames showed the wrong frames; at 97, 99 and 102 the right ones),
  so the clips are now made without them: about a fifth larger, a little quicker. A clip kept from before, or one
  that does not match, is encoded as before; a copy with the wrong frame count is encoded instead.
- **The copy, measured on GitHub (run 46721619366, W48-en 4K, against run 46616758432):** edited cut 840.5 s to
  128.5 s; 124 of 131 segments copied, no warning, the frame and label checks passed. This run drew a slower
  machine (the five untouched stages 757 s to 942 s, 1.245 times slower), so like for like the cut took 103 s:
  8.1 times faster, 12.3 minutes saved. The final pass was unchanged like for like (1102 s against 1111 s). The
  job still took 77.4 minutes, because of the machine and because the captions took 216 s instead of 2.5 s (the
  kept transcript was not found).
- **Why the kept transcript was missed (looked into 2026-12-02).** `heard.json` is keyed to the sha256 of
  `talking_head.mp4`, and that file is encoded again on every run (`voicefirst.assemble`: x264 and AAC over a
  tempo change). Five runs of W48-en took the same artifact; four made a byte-identical file and found the
  transcript, the fifth (the slowest machine: talking head 483 s against 267 to 372 s) made a different one and
  ran Whisper for 208 s. Its captions also came out slightly different (2180 words anchored, not 2177). The
  machine's make is not in the log, so "other hardware gives other bytes" is the likely cause, not a proven one.
  Done 2026-12-02: the transcript is kept under the voice's name (`voicefirst.voice_name`: the chunk recordings'
  own bytes, their order and roles, and the gap, lead, tempo and pace settings), written as `voice` in
  `talking_head.source.txt` and read by `subtitles.voice_name`. A preview and the 4K render now share one
  transcript. The note is trusted only for `talking_head.mp4` and only while that file is as long as the note
  says; the founder's own read still goes by the file's bytes; a transcript kept under the bytes is still found.
  Raise `VOICE_RECIPE` when `assemble` changes how the same recordings become the narration, or a stale
  transcript is reused (`tests/test_transcript_key.py`).
- **The talking head is joined from parts** (`voicefirst._picture_from_parts`, `tests/test_talking_head_parts.py`,
  2026-12-02). One encode drew the 4K backdrop for the whole episode and passed every frame through one overlay
  per face: about 290 s on GitHub for W48-en, where the face is on screen for 61 s of 764. Each face is now
  encoded for its own span, the backdrop once as one second listed as often as each gap needs, and the parts are
  joined by copy (no B-frames). The file is as long as before with the faces in the same frames; the old single
  encode stays as the fallback when the parts fail or join to the wrong frame count. On the Mac, 116 s at 4K with
  two 8 s faces: 24.2 s to 8.6 s.
- **The joined talking head, measured on GitHub (run 46911366473, same processor model as run 46736591519, the
  other stages within a few seconds of it):** talking head 296 s to 66 s, no fallback, 764 s assembled, captions
  anchored the same 2177 words. Captions ran Whisper once more (207 s) because the file's bytes changed and a test
  run cannot save the voice's name into the week's artifact; a real render pays that once.
- **Where the visuals stage and the final pass go at 4K (profiled 2026-12-02, run 46736591519).** Visuals 701 s:
  stock clip encodes 472 s, done one at a time by the loop that chooses the clips; then 149 s waiting for the two
  card workers; searches, downloads and photos about 12 s. A 4K render reuses nothing from the 1080p preview (6
  of 130 clips). The final pass (747 s for 764 s of picture) is one 4K encode at about real time.
- **Encoding stock clips two at a time did not help; taken back out (run 46931005902, 2026-12-02).** With the
  machine's speed allowed for (the six other encode stages ran 1.26x slower than in run 46911366473), visuals took
  853 s against an expected 798 s, 7% worse, and each stock encode took 2.2x as long when two ran together. The
  four processors are already full with the two card workers and one encode: side by side only makes them wait.
  Less work is the only way to shorten this stage, not more of it at once (commit 0c43c60, reverted).
- **A fast stock source drops to the episode's frame rate before the scale** (`visual_assets.stock_clip`,
  `tests/test_stock_rate.py`, 2026-12-02). Frame for frame the same clip for 24, 25, 30, 50, 59.94 and 60 a
  second sources. Small: on the Mac a 60-a-second source at 4K took 10% less processor time, and only the faster
  sources gain. Not measured on GitHub: the gain is inside the run-to-run spread of the machines.
- **Setup before a render is network luck, and apt asks the mirror even with the packages on disk (2026-12-02).**
  Across four runs the ffmpeg install took 21 to 30 s or 195 to 353 s, Chromium 8 to 11 s or 220 s, the week's
  5.5 GB artifact 48 to 376 s: the slow ones had a mirror giving 63 to 78 kB/s. `apt-get install <cached .deb
  files>` still wants to fetch ("Unable to fetch some archives" under `--no-download`, run 46973615008), so
  the cache does not spare a slow mirror.
- **Installing the kept packages with `dpkg -i` was tried and taken out after it failed a render (2026-12-03,
  run 47047107475).** It needs no network, but a kept set that misses one dependency leaves packages
  half-installed ("Unmet dependencies"), and the mirror install that was meant to take over then refuses to run.
  A kept set is only as complete as the image it was saved on, and the image changes under us. Both installs are
  back to apt. Do not try this again without a way to prove the set complete first; a slow mirror costs minutes,
  a failed install costs the render.
- **A package cache is per runner image**, and GitHub moves between two images for a while. A cancelled or failed
  run saves no cache.
- **The cause is the processor (run 46828002196, 2026-12-02).** Both runs that missed the transcript were on an
  AMD EPYC 7763; the four that found it were on an EPYC 9V74 or 9V45 (the Output check step prints the model).
  This run was a 7763 again and still ran Whisper (205 s): the week's artifact holds the transcript only under
  a 9V machine's bytes, and a test run saves to `test-week-…`, so the voice's name never reaches the week's
  artifact from a test run. The first real render of a week saves it; after that any machine finds it. So the
  new key has not been seen to hit on GitHub yet: an episode assembled after 2026-12-02 will show it.
- **One overlay now lays every label** (`overlays.card_graph`, `tests/test_label_overlay.py`). The labels arrive as
  one stream of still frames, each timed into the gap before its window; labels on screen together get a further
  overlay each. Frame for frame the same picture as the chain of overlays. Measured on 30 s of 4K on the Mac with
  labels on screen a tenth of the time: filter work 6.5 s to 3.1 s, the whole encode 13% less processor time and
  7% less wall, 250 MB less memory. Smaller than the first estimate: most of what the labels cost while a label
  is showing is the blend itself, and one overlay still costs about 2 s on 30 s when nothing is showing.
- **The single overlay, measured on GitHub (run 46736591519, same episode):** final pass 747 s on a faster
  machine (the five untouched stages 600 s against 757 s, 0.79 times). Like for like 943 s against 1107 s (the
  mean of the two runs before): 163 s saved, 15%. The machine factor is rough (single stages ran 0.72 to 0.90
  times), so read it as two to three minutes. No frames lost, the label check passed, and the edited cut repeated
  its result (102 s like for like). Both changes together: about 15 minutes off a 4K render of this episode.
- **A visual check that did not run looked like one that passed.** In run 46616758432 every call to the model came
  back "credit balance is too low" and the stage went on. Open: make a check that could not run say so loudly.
- **2026-12-01, comment counts and the public repo:** after PR #108 most Shorts showed "1 comment", but it was the
  channel's own question (one Short: 3 views, 3 comments). The dashboard now counts viewers' comments only
  (`dashboard.own_comment_videos`). The repository is public, so the daily Inbox issue hides viewers' email
  addresses and phone numbers (`inbox.quote`). Also measured: one episode (W47) won 35 subscribers; all Shorts together about 3.
- **2026-12-01 — Shorts covers.** Shorts had no designed cover; each platform picked a frame. A council on what drives
  views and shares said: the swipe feed shows no cover, so the first second matters most; covers are seen on the
  Shorts tab, in search and in shared links. The founder chose the episode-thumbnail look in three styles
  (`pipeline/post/short_cover.py`, `tests/test_short_cover.py`). The render machines have no Impact and no colour
  emoji font, so covers use the brand display font and objects drawn in the module. Open: YouTube takes a Short's
  cover from a frame of the video, not an uploaded image, so the cover is not yet shown anywhere; the founder's phone
  test decides whether it becomes the opening frame. Titles as plain headlines and the "related video" link are not done.
- **2026-12-02 — the cover is sent with the Short.** The note above was wrong: YouTube Studio offers "Upload file"
  for a Short's thumbnail (9:16, up to 2160x3840, JPG or PNG; read on the edit page of a published Short). Both
  publish paths now send it after the upload (`youtube_upload.set_short_cover`; the queue carries `cover` and
  `cover_url`, and the cover rides in the `social-<week>` release). Each result is written down ("set", "no cover",
  "over 2 MB", "refused: ...") so a cover that was not set never looks like one that was. Open: the API route
  (`thumbnails().set`) is not yet seen working on a Short; the first queued post will show it. Other platforms: not done.
- **2026-12-02 — covers on the other platforms, read from each platform's own docs.** Instagram takes `cover_url`
  on a Reel (a public JPEG, so the queue carries a JPEG twin, `cover_jpg`); LinkedIn takes a thumbnail before
  `finalizeUpload` (`uploadThumbnail`, `media-type-family: STILLIMAGE`). Both are sent now and a refusal never stops
  the post (`social.Instagram.post_reel`, `Composio.post`, `LinkedIn.post_video`). TikTok's API takes a frame time
  only, no image. Facebook documents `/{video-id}/thumbnails` for Page videos but does not say it works for Reels,
  and our Reels go through Composio: not built. Open: whether Composio's Instagram tool passes `cover_url` on (a
  dropped argument would still read "set"); look at the first Reel. Titles were already plain headlines, and each
  caption already links the latest episode; YouTube's "related video" field is not in its API.

## 2026-12-01: eleven explainer drafts (Gulf ep1, 3–7, Decision-Makers ep1–5) and a night of reruns
- **Eleven renders at once ran Pixabay out of requests** (100 a minute per key): most searches got 429 and their shots
  fell to the backdrop. `_pixabay` now waits out a 429 and asks again; drafts render three at a time.
- **Every preview since noon hung for hours.** The previews-branch prune loop listed `chaintest*` without `-d`, so it
  read the `chaintest-en-files` folder's contents, removed nothing and looped. Fixed (`ls -1d`, stop when the name is
  not there; `tests/test_preview_prune.py`). Each preview is now one commit on top of the last from a depth-1 fetch,
  so a push sends only the new file (a fresh root commit sent the whole ~2 GB tree and GitHub refuses over 2 GiB).
  A run stuck in a concurrency group cannot be cancelled from the session: the group was renamed to get past it.
- **Most stock was off-topic or missing**, not because of the 429s alone: film was only searched when fewer than three
  animations came back, and one shared tag word was enough (a DNA helix under a research institute). Now both types
  are asked every time and a search of three or more words needs two shared words. Library clips are used only where
  they fit the line (a boardroom with a desk bell went under a Dubai cafe line).
- **Episodes rendered side by side reuse each other's clips** (the copper "neural network" lamp opened six of them):
  `data/stock_used.json` only knows what earlier, finished episodes used.
- **A review named the wrong clips:** stock_used.json times are on the edit's timeline, and the sting after the cold
  open moves the final cut by about 5.5 s. Each render now writes `stock_used.final.json` (final-cut times) and
  `stock_sheet.jpg` (a labelled frame of every stock clip), both in the `<week>-files` preview, so a clip is blocked
  by id from one look. 51 clips went on the blocklist this round, each checked by eye first.
- **Keyword traps seen:** "Arabic keyboard close-up" found a grand piano; "neural network animation" a copper lamp;
  "Dubai skyline at dusk" fireworks; "server cabinets" a classroom computer lab; "data center campus" a European
  palace. When a line names a Gulf place, a European old town or a Kyiv square is still picked: `COUNTRIES` only
  refuses countries that are tagged.

## 2026-12-03: two breaking Shorts were made and never posted

- **What happened.** The Nvidia/China Short (00:06 Gulf) and the OpenAI Dots Short (05:46 Gulf) were written,
  rendered, checked and cleared for auto-posting, then the posting job crashed: the cover's JPEG copy (PR #149)
  called ffmpeg and that job has none. Nothing was queued or sent, the issue comment still read "Posted" with
  nothing under it, and they went out ten and four hours late, by hand.
- **Why no test caught it.** No workflow ran the tests at all, and every machine that did run them has ffmpeg.
  `tests.yml` now runs the suite on a bare machine (no ffmpeg, no browser: the posting job's own conditions) on
  every pull request and push to main, and `tests/test_posting_job.py` runs the job's plan step with nothing but
  Python on the path. Five older tests needed ffmpeg without saying so; they now skip without it.
- **Why nobody was told.** The health watch (`workflow_run`) did not start for either failed run: both posting
  runs had been started from inside the render job, and GitHub does not start a second workflow from a run its
  own token started. The WhatsApp alert is off (no secrets). The posting job now reports its own failure: a
  "Short not posted: <id>" issue labelled `run-failed` that mentions the owner, "NOT posted" on the Breaking
  Shorts issue, and the WhatsApp line when that is set up; the next successful post closes the issue.
- **Still open.** A run that fails before it knows which Short it is posting (a name with no `breaking.yaml`)
  raises no alert. Instagram Reels sent by the posting job carry no cover until that job has ffmpeg or the JPEG
  is made in the render.
- **Done the same day:** the render now leaves the cover's JPEG beside it and the posting job copies it; a
  name with no `breaking.yaml` is said on the Breaking Shorts issue and opens the same alert.
- **Rule.** A step that only decorates a post (a cover, a link, a label) must never be able to stop the post:
  catch its failure, say so in the log, and send the post without it.

## 2026-12-03: a big story under ten headlines was never flagged; every render broke on a runner update

- **The AWS and Anthropic story (2 December) was missed.** More than ten outlets carried Claude on-premises through
  AWS AI Factories, each under its own wording. The news watch joined headlines only when they read alike
  (0.6 similarity), so each stood as a one-outlet story and none reached `min_publishers`. `news_watch.clusters` now
  also joins a headline to a story when it shares at least three telling words with half of that story's headlines
  inside 48 hours and the words are rare enough (`news_watch.word_score`, 2.3). Stories joined only from headlines
  already stored are marked as told, not announced, so the change brought no backlog. Headlines in Arabic or Korean
  no longer all count as one story (they had normalised to an empty string), and the comparison is about seven
  times faster (16 s against 112 s on 1,500 headlines). Measured on 29 November to
  2 December: 23 more stories flagged against 97, the AWS one, Amazon Ergo and the Groq chief among them.
- **Hand-made Shorts never post on their own.** With `auto_post_until: never`, any Short with clean checks went out.
  A Short whose `breaking.yaml` says `drafted: by hand` (or "fixed by hand") now waits for `post`
  (`scripts/breaking_auto.py`). Posting one after the founder's word in chat: dispatch `breaking-post.yml` with its week.
- **Runner image updates break cached packages.** Run 47047107475 failed twice before any of our code ran: the
  Chromium package cache had also saved ffmpeg's packages (the whole apt archive folder was copied), and an older
  `libasound2-data` then clashed with the updated image, leaving dpkg half-installed so the mirror install refused
  too. `weekly.yml` now repairs first (`apt-get install -f`) and empties the archive folder before downloading
  Chromium's packages; the cache key is `-v2`. Rule: a cache of system packages holds only its own packages, and
  the fallback must work after the cached install has failed halfway.
- **Product names in full, every time** (founder, Gemini Short): "Gemini 4 Live Translate", never "Live Translate"
  after the first mention; the closing question and the cards use the full name too.
- **An event's name gets its pronunciation checked before the first render.** GITEX came out with a hard G; it is
  "JY-tex" (`config/pronunciations_en.yaml`). Any new name in a Short: run `voicelisten` first.
- **Script work can be done in the chat session, on the plan, not the API.** Hand-written Shorts (AWS, Gemini, Ergo,
  Groq) and the line-by-line explainer review (`explainers/REVIEW_2026-12-03.md`) cost no API credit; a render
  costs about one cent (the visual check).
- **One stock-clip cache, not one per run.** The render job saved the clip cache under a new key on every run:
  about 2.9 GB each time with almost nothing new. Three saves filled the repository's 10 GB of Actions caches and
  GitHub pushed out the oldest, which were the Whisper model, Chromium and the packages, so renders downloaded
  those again. `weekly.yml` now restores the cache, saves it after the render only when its files changed
  (`scripts/media_cache_keep.fingerprint`), and then deletes the saves the new one replaces (`stale`: same branch,
  same kind, older than the run). Rule: a cache saved under a per-run key needs its own clean-up, and
  `gh cache list` should show one line per thing cached.
- **The render's tools come from an image, tried behind a switch** (`weekly.yml` input `image`, off by default;
  recipe in `docker/render/`, built by `render-image.yml`, named by the recipe and `requirements.lock`). What the
  first day taught: the registry refused the first push until the image carried the label
  `org.opencontainers.image.source` and sat under the repository's own name; a job whose `container.image` is an
  empty string runs on the plain machine, which is the fallback when the image is missing; a container job runs
  steps with `sh`, so the image links `sh` to bash; GitHub's machine has fonts nobody installed (DejaVu, Lato),
  so compare `fc-list` before trusting a card's fallback font; `actions/cache` keeps a separate line of caches
  for runs in a container (the stock-clip cache started empty on the first one); and `grep -q` at the end of a
  pipe fails a `pipefail` script with the match present. Setup was 44 s in the image against 76 s on a good day
  and 4 to 9 minutes on a bad one; the render itself is no faster.
  **On for every render since 2026-12-04** (founder's go-ahead after three green 4K runs whose output matched the
  plain machine): the input's default is `true`, so renders the other workflows start use it without passing
  anything; `image=false` on a run goes back to the plain machine, and a missing image still falls back by itself.

## 2026-12-03: following people on LinkedIn and X
- **Neither platform lets a program read another member's posts for free**, and the X reader has never run on
  GitHub (no `X_BEARER_TOKEN`). The founder chose to have a daily task on his Mac read the profiles in his own
  Chrome (`ingestion.people` in settings, `pipeline/ingestion/people_posts.py`, the `people-watch` release). Known
  cost: it only runs while the Mac and Chrome are on, and automated reading is against LinkedIn's terms.
- **A post is a lead, never a source.** These posts carry many figures and no links: tier C, weight 0.6.
- **LinkedIn's page hides a post's id.** It is not on the post's element: it sits in the page's scripts, tied to
  the post by its `componentkey`, as `urn:li:activity:` for older posts and `urn:li:ugcPost:` for the newest two.
  The same post can so be seen under two ids, and the store keeps one copy by account and first line.
- **The date comes from the id** (its high bits are the creation time), not from the page's "9h" or a model's
  reading of it. Checked on 13 posts: "5d" decoded to 28 November, "10h" to 3 December.
- **A store that stops updating must show.** The health check reads `fetched_at` and reports after 3 days.
- **2026-12-04, first daily run:** a post 43 minutes old was stored with the headline "Feed post": the page script
  cut the card header at "9h •" but had no minutes. And it cut the text by UTF-16 units, which can halve an emoji.
  The helper now cleans every post itself (`clean_text`: header cut, half characters dropped), refuses a header it
  cannot cut, and repairs stored posts on the next sync; the page script (in the Mac task) cuts by whole characters.
  The script lives outside the repo and cannot be tested here, so the helper is the guard.
- **2026-12-06, off-topic posts from big names:** once Bezos, Pichai and Nadella joined the list (2026-12-05), a
  post about Spain's housing crisis could reach the candidates. The weekly score already dropped it (0.52 against
  2.0), but the news watch reads the same posts and a flagged item skips that score. `fetch_people_posts` now passes
  only posts that `ai_filter.is_ai_relevant` calls AI news (English, Arabic, Turkish) and logs how many it left out.
  Test: `test_an_off_topic_post_never_becomes_a_lead`.
- **2026-12-29, LinkedIn dropped (founder):** pages opened by the Mac task showed their posts, then turned into a 404 within
  about 13 seconds, even with no script run on them; the same page stayed open for the founder. Probably a block on
  automated tabs, so it is not worked around. The 8 LinkedIn accounts left the list and the Mac task reads X only.
  Test: `test_the_settings_list_is_usable_by_the_mac_task`.

## 2026-12-04: a hand-written episode came out as a slideshow (W49-en)
- The first W49 script was written in the chat session, not by the pipeline's writer and director, and it leaned on
  title cards: 55 title cards and 6 stock shots, against W48's 40 and 42. The founder: "almost no animations at all
  ... I thought we have a standard". The visual standard makes tech and AI animation the house look; "a card when no
  on-topic footage exists" is the fallback, not the default. Fixed by swapping 31 title cards for on-topic animation,
  stock and two licensed photos (35 stock, 24 title, 2 photo).
- **Rule.** A script written by hand meets the same mix as the director's: count the shots by kind before the first
  render and compare with the last published episode. Title cards are for section heads, numbered recaps, name lists
  and quotes; a line that describes a thing gets footage of that thing.
- The opening face clip had shrunk to 3 s after "Two years" moved to a card. The standard allows up to 8 s at the
  open: the first sentence carries the hook on the presenter's face. A number the presenter says can draw a counting
  gesture from the avatar (three fingers for "two years"): put a spoken number that the avatar might count on a card.

## 2026-12-04 (W49-en, founder notes on the voice check)
- A theme line ("This episode's theme: control…") with nothing concrete under it did not make sense to the founder.
  State the theme as a question with its parts (who controls the AI: where the model runs, who operates it, who sees
  the data), and put it where the stories it ties together begin.
- The switch into "Wissam's take" sounded flippant in the excited voice. Announce it plainly ("a short personal
  view… my opinion, from my own experience, not news reporting") and read it in its own tone: `tones` in
  `reviewed/<week>/speech.yaml` (`pipeline/video/tts.py`), which re-voices only the lines it touches.
- The W49 4K start failed twice before rendering: (1) a hand-written week had no `reviewed/<week>/meta.yaml`
  announcement (`linkedin_post_en`), which publishing requires; write it with the script, not at `publish`;
  (2) one dropped connection while downloading a voice chunk killed the run. `common.download` now retries
  with a back-off (`tests/test_video_common_download.py`).
- W49-en uploaded unlisted but was never queued to go public: in the render container `git config` failed with
  "not in a git directory", so the "Save the release queue" step stopped before committing data/releases.json.
  Queued by hand (`scripts/release.py add 2026-W49-en pipmEIIUo1Y 2026-12-06T13:00:00Z`); the two save steps
  now trust the checkout (`safe.directory`). After every publish, check data/releases.json holds the week.
- Arabic names spliced into the HeyGen narration from the ElevenLabs voice (2026-12-05): the founder heard it and
  rejected it, also after softening (names read in context, levelled, faded): "sounds so artificial". Two engines
  inside one sentence do not blend. Turned off (`video.elevenlabs.arabic_names: false`); the code stays for a
  whole-line approach. Names go back to HeyGen with config/pronunciations_en.yaml.
- Arabic edition of W49 in the ElevenLabs voice (2026-12-05): the voice text carried the HeyGen respelling
  "Kishshek" in Latin letters, and ElevenLabs said the family name wrong. ElevenLabs keeps vowel marks, so weeks voiced
  with it now get config/pronunciation_eleven.yaml on top (Kishshek → كِشِّك, as in the founder's test).
  Founder the same day: «هلّأ», never «هسّا» (style guide and writer prompt updated).
- W49 Arabic draft (founder 2026-12-06): (1) in Arabic the topic chip moved to the top right and was drawn over the
  show's name; it now sits top left in both languages (pipeline/post/overlays.py); (2) the cards' slow push-in and
  sideways drift read as wobbling; cards now hold still (`CARD_DRIFT = 0`, old cached cards re-drawn); (3) «بتدرّب»
  sounded Egyptian in the ElevenLabs voice; config/pronunciation_eleven.yaml marks the Jordanian vowels.

## 2026-12-06: names in the trained Arabic voice are said in Latin
- Founder ("Keep Latin names"): the ElevenLabs voice says foreign names as the names themselves. Arabic spellings
  kept producing one-off misreads («كلود» heard as "cloud"). Scripts still write «إنفيديا{NVIDIA}» at first use
  (style guide §3, subtitles stay Arabic); `script_format.latin_name_map` reads every such gloss whose Latin spells
  the Arabic words before it (a translated term like «لوحة الترتيب{Leaderboard}» is skipped), and
  `eleven_tts.voice_week(names=…)` gives the voice the Latin at every mention. `config/pronunciation_eleven.yaml`
  still wins for a word it lists. Applies to every ElevenLabs week (the Arabic evergreens and the Arabic edition).

## 2026-12-06: Arabic evergreens, second quality pass
- A second, cold read of all 19 Arabic episodes by agents that had not written or reviewed them found ~15 meaning
  errors the first native-editor pass missed (a Gartner quote rendered as its opposite; «خزنة» "treasury" heard as
  Khazna; AI71 credited to the wrong council; Stargate's 1 GW cluster and 5 GW campus both «المجمّع»; "as of late 2026"
  as «لحد آخر 2026», "until"). Read each episode whole, as a viewer, not only line by line.
- An ambiguous style-guide note («فعّال» مش «موفّر») was read backwards by several agents. A rule that names a wrong
  word must say which meaning each word has. Now: efficient = «موفّر», effective = «فعّال».
- One spelling per name across episodes (`config/style_guide.md` §5 extended): غوغل، شرايح، المصرف المركزي الإماراتي،
  chip names said in English («جي بي ثري هندرد{GB300}»، «إتش وان هندرد{H100}»).
- ElevenLabs credits (2026-12-06): 131,000 went in two weeks, 73,000 of them in one hour when a parallel session
  voiced all 19 Arabic evergreens at once, and W49's fixes re-voiced 2,000-character blocks for one-word changes.
  Now (founder: "any fix shouldn't re-render the whole thing"): voicing is by sentence, each sentence kept in
  output/<week>/eleven_sentences.yaml and reused; `eleven_tts.budget_check` counts the credits a run needs before
  spending any and stops above `max_chars_per_run` (5,000) or the account's `daily_cap` (20,000 today, all
  sessions), failing the run so the alert reaches the founder; workflow input `eleven_ok` approves a bigger run.
  `scripts/quota.py 2` shows the spend by hour.
- Founder 2026-12-06 (W49 Arabic launch): the captions must be in Modern Standard Arabic (فصحى), not the Ammani
  script: read as text, the colloquial spelling looks full of mistakes. The voice stays Ammani. To build: an MSA
  caption text per Arabic script, timed by the voice's own word timings; until then, the MSA track is written and
  uploaded by hand after publishing (YouTube lets a caption track be replaced at any time).

## 2026-12-06 — Instagram Reels went out without the AI label
- **Fault:** Instagram Reels were posted through Composio with no AI label, on the belief that Composio had no field for it. The caption's disclosure line was the only label. From 2 Dec 2026, Instagram stops recommending realistic AI content without the label, so every twin Reel was exposed.
- **Fix:** both Instagram routes now send `is_ai_generated` on the Reel container. Meta's Graph API has carried this flag since June 2026, per developer reports; Meta's own reference page was not checked. Facebook Page Reels already sent it.
  - If the API refuses the flag, the Reel still posts, and the post record says `ai_label: refused: …`.
  - Through Composio the record says `requested`, because Composio may drop a field it does not list. That is not proof the label landed. The direct route (`INSTAGRAM_TOKEN`) is the one that proves it.
- **Check:** open the next Reel in the Instagram app and look for the "AI info" label.
- **Also:** set-thumbnail, msa-captions and eleven-voice-delete were missing from the health watch list, and `msa_captions.py` lacked the repo-root path line. Two tests on `main` were red because of these. Both are fixed.

## 2026-12-06: breaking Shorts get an Arabic twin (founder)
- **Translate the checked Short, do not write a second one.** The twin is the English draft after its source, figure
  and second-model checks, line for line: same count, same order, same shots and sources. Code checks what it can
  (line count, figure digits, a figure the English line does not have, bare Latin, formal Arabic, «هسّا», advice) and a
  second model compares each Arabic line with its English line. Enforced by `pipeline/breaking_ar.py`,
  `tests/test_breaking_ar.py`.
- **Two registers in one Short.** The voice is Ammani; everything read as text is MSA (founder, W49: colloquial
  spelling reads as mistakes). One MSA caption per spoken line, laid over the voiced line's time; a mismatch stops the
  render before any ElevenLabs credit is spent.
- **A new voice is heard before it goes out.** English breaking Shorts post on their own; the Arabic twin never does.
  Approving it is the same `post <id>` on its own name (an English `post` cannot be the approval: most English Shorts
  never get one), and it always goes out after the English one (`after` in the queue entry, held by `post_due`).
- **The twin is the trained voice or nothing.** With no ElevenLabs key the Arabic render stops instead of falling back
  to the HeyGen clone, and no workflow passes `eleven_ok` on its own.
- **Pre-existing test failures found on the way** (main, 2026-12-06): `scripts/msa_captions.py` could not import the
  pipeline package when run as a script, and three workflows were missing from health.yml's watch list. Both fixed.

## 2026-12-06: Gulf 1 on the HeyGen Arabic voice (ElevenLabs credits out)
- The founder asked for every ElevenLabs edit on the HeyGen voice. Carried over: names glossed in the script are said
  in Latin (`latin_name_map`, as on ElevenLabs); `config/pronunciation.yaml`'s Latin entries still win (ADNOC as Adnok,
  HUMAIN as Humane); `config/pronunciation_heygen_ar.yaml` holds this voice's own fixes. `tts.arabic_said`.
- Not carried over: vowel-marked respellings (بِتْدَرِّب, كِشِّك), because HeyGen strips vowel marks.
- Found by transcribing the listening file with faster-whisper and aligning it to the voice text: «جيس تو» heard as
  "Jaystone" (4x), «بآب» as «بأذار» (2x). Whisper writes dialect as MSA (هاد→هذا), so those diffs are not voice faults.
- **Listening happens in the session (founder 2026-12-06: "I need to hear it in session, not download and then hear
  it").** After every voicelisten run, play the file in the app's browser pane: a local page with the new and the
  old version and jump buttons to each changed spot, served from a local server that supports seeking (byte
  ranges). Never hand over only a download link.

## 2026-12-07: Gulf 1 HeyGen v2, founder's line notes
- Numbers were the main fault: years in digits and digits inside English names were read badly. Now
  `tts.said_numbers` (in `arabic_said`) says years in Ammani words and numbers in English names in English
  ("Jais three", "K two", "Leap twenty-five"); no digit reaches the HeyGen Arabic voice. Tested in tests/test_tts.py.
- The founder says "chatbot(s)" and "model(s)" in English: `config/pronunciation_heygen_ar.yaml`.
- Whisper cannot judge a sound fault (qaf in «حقّه»/«يلقط», «بيكسّرها», how a teen number sounds): it writes what it
  understood. Those need the founder's ear, with jump buttons to each note.

## 2026-12-07 — W49 Arabic: the LinkedIn/Facebook post went out in English
- **Fault:** `phase_announce` always read `linkedin_post_en` and `episode_title_en`, so the Arabic edition was posted
  with English text, an English video title and English hashtags.
- **Fix:** the announcement now follows the week's language (`pipeline/publish/announce.py` `post_key`, `post_text`,
  `post_title`): Arabic weeks need `linkedin_post_ar` in `reviewed/<week>/meta.yaml`, all Arabic, hashtags included,
  and take `episode_title_ar` as the title. There is no fallback to the English text; the publish render is refused
  without it (`text_fault`). Founder: the English edition has its own post, so the Arabic one is Arabic only.

## 2026-12-07: Arabic voice, professional vs instant clone
- A HeyGen professional clone trained on all 69 min of the founder's ElevenLabs Ammani recordings (fd0655d1…) sounded
  flat: professional voices take no expressiveness boost, and speed/pitch-variance changes did not fix it.
- An instant clone from one 7.5-min file of the names, numbers and tones recordings (2a6c3b66…), boost 1.0, was the
  founder's pick ("sounds and reads much better"). Gulf 1 uses it via speech.yaml `voice_id`; settings.yaml notes both.
- Recordings reach HeyGen with `pvc-samples.yml` (mode upload-pro); they never touch the repo.

## 2026-12-07 — hashtags: platform caps and Arabic-only Arabic posts
- **Fault:** every Short carried 10+ hashtags, but Instagram (since Dec 2025) and TikTok (since mid-2025) use at most 5
  and ignore the rest; LinkedIn got 10 although it no longer ranks or lets anyone follow hashtags. Arabic posts carried
  English tags although the English edition has its own posts.
- **Fix:** `description.hashtag_set` and `social.HASHTAG_LIMITS` (YouTube 3, Instagram 5, TikTok 5, Facebook 3,
  LinkedIn 3; `social.hashtag_limits` overrides). The week's own tags come first; an Arabic post keeps Arabic tags only.
  No reliable volume data exists for the Arabic tags: check them in TikTok Creative Center (regions AE, SA).

## 2026-12-08: the Arabic breaking-Short outro
- **Pick:** the founder chose C lively from 5 wordings × 2 deliveries, all in the trained ElevenLabs voice: «بدكم القصة كاملة؟ استنّونا الأحد، على أسبوع الذكاء الاصطناعي».
- **File:** `assets/brand/shorts_outro_breaking_ar.wav`. It is 4.4 s, the same length and format as the English breaking outro.
- **How it is used:** `pipeline/breaking_ar.py` adds it to every Arabic twin once the file exists. It is recorded once, so a Short spends no more credits on it.
- **How the options were made:** the 10 takes came from `voice-compare` (mode `eleven_test`, folder `lab/eleven_outro_ar`, `deliveries.yaml`), after the founder's `eleven_ok=636`.

## 2026-12-08: segment render — the final pass in pieces
- **What:** the final pass (12–14 min of a 21–38 min W49 render) is made in pieces cut at the section starts and
  at the sting, plus the sting and the end card (`post/pieces.py`, `post.segment_render`). Each piece starts on a
  key frame, so pieces join by copy. `final_pieces.json` records each piece's key and place. A re-render of the
  week finds the last final in the downloaded artifact and copies every piece whose key is unchanged, wherever
  it now falls; only changed pieces are encoded. The sound is always the full new mix, muxed once.
- **The key** is everything that makes a piece's picture: the edited cut's encoded frames over the span (read
  as bytes, no decode, from the key frame before it to the one after), the captions and labels on the span's own
  clock, the sting or end-card file, and the encoder settings. A miss only costs time: another machine's
  encoder or a re-made clip gives new bytes, so the piece is encoded again, never an old picture over new words.
- **Checks:** a piece with the wrong frame count stops the segment render; any failure falls back to the
  one-pass encode, which also deletes the manifest so no record points at a one-pass final. The frame and
  label checks after the final pass are unchanged. Tests: `tests/test_segment_render.py` (a re-voiced middle
  section re-encodes one piece of three and the last section's decoded frames are identical, a changed caption
  re-encodes its piece only, sting/end card/upload master, no reuse across settings).
- **Not yet covered:** the visuals and the edited cut still run whole (both now 1–3 min on a cached week); a
  re-voice still re-assembles the talking head. A test run now continues from the last test run of the week
  (`test-week-*`), so two test renders in a row show what is kept.

## 2026-12-08: a test run buys nothing
- **Fault:** two W49-en timing test runs (segment render) re-voiced chunks 03, 04 and 10 through HeyGen speech, because the
  script had changed since its last render, and emptied the HeyGen API wallet ($0.02 left; one face clip needed ~$1.30).
- **Fix:** `pipeline/spend.py` `guard()` stops every paid call (HeyGen speech, face clips and avatar videos, ElevenLabs
  speech and sound effects, D-ID) when `NO_SPEND` is set; `weekly.yml` sets it on test runs. A test run on a week whose
  voice is not already made now fails at once with a clear message, spending nothing. Tests: `tests/test_no_spend.py`.

## 2026-12-08: an Arabic explainer's thumbnail showed English labels
- **Fault:** the Arabic "AI Agents" explainer (`reviewed/2026-s1e05-ai-agents`, words «يتصرّف. أتثق به؟») rendered its
  thumbnail with the badge "AI EXPLAINED · EP 5" and the name "AI This Week · Explained". The badge is written in
  English in every explainer's `meta.yaml`, and the name comes from the «paper» theme, so both ignored the language.
- **Fix:** for an Arabic episode (`cfg["language"]`, set from the folder name by `apply_language`: no `-en` ending)
  `theme.series_badge(..., lang)` gives the badge in Arabic, «الذكاء الاصطناعي ببساطة · الحلقة 5» (the series' names
  from `config/style_guide.md`, in `theme.SERIES_AR`; Western digits), and `packaging.explainer_thumbnail_html`
  shows the Arabic name at the foot. Both are set in the Arabic face (Kufi) with
  `letter-spacing:0` and no `text-transform`: wide tracking and capitals are for Latin labels and break Arabic
  joining. English explainers and the weekly thumbnails are byte-identical to before (PNG hashes compared).
- **A new series** needs its Arabic name in `SERIES_AR`; until then its badge stays as written, never a made-up
  name. Tests: `tests/test_theme.py` (every Arabic explainer folder's badge has an Arabic form).
- **Inside the video too (founder 2026-12-09):** the theme now has an Arabic name, `wordmark_ar` /
  `wordmark_bold_ar` in `config/themes/paper.yaml`: «أسبوع الذكاء الاصطناعي ·» «ببساطة» (the series' own word, for
  "Explained"). `Theme.mark(lang)` gives the name in the episode's language, and an Arabic explainer shows it in the
  corner of every card and chart (`visual_assets.wordmark`), on the opening frame and on the end card
  (`packaging._brand`), and at the foot of the thumbnail (show in quiet type, «ببساطة» in bold). On the end card the
  word sits on its own line with no «·», which would otherwise open that line.
- **The «·»** was too faint in Kufi to see at phone size (checked on a 320 px downscale): between two Arabic names
  it is set in the Latin face, heavy and larger (`theme.DOT_AR`, `theme.arabic_label`).
- **Kept cards:** the card cache key of an Arabic explainer now carries the Arabic name (`visual_assets.card_key`),
  so cards kept with the English name are drawn again once. Every other episode's keys are unchanged.
- **Proof of no change elsewhere:** thumbnail A and B, opening frame, end card, title, number, name and backdrop
  cards and a chart, rendered from the code before and after for the English explainer and the weekly episode in
  both languages: every PNG byte-identical.
- **Not changed:** the Shorts cut from an explainer already took the show's name in the episode's language.
## 2026-12-08: stock picks repeat from one render to the next
- **Fault:** two draft renders of s1e05-en 20 minutes apart, same script: Pixabay answered one search differently,
  one shot changed clip, and the segment render re-encoded 2 of 10 sections it could have kept.
- **Fix:** before searching, each stock shot takes the clip the last render of the week gave that search
  (`output/<week>/stock_used.json`, which comes with the week's artifact), unless the clip has since been blocked
  or shown by another episode. An approved pin (`reviewed/<week>/stock_pins.json`) still comes first.
  `visual_assets.last_picks` / `next_pin`; test `test_a_re_render_keeps_the_last_renders_stock_clips`.

## 2026-12-08: the end card keeps its piece
- **Fault:** with nothing changed, the segment render still re-encoded the end card on every run: it is drawn in
  Chromium and encoded afresh each time, so its bytes differ, and its piece was keyed on those bytes.
- **Fix:** `packaging.end_card` writes `end_card.recipe` (what its picture is made of: the card and ring pages, the
  filter, size, rate, length); `pieces.clip_key` keys a sting or end card on its `.recipe` when there is one.
  The sound is mixed apart, so it is not part of the key. (Not `.key`: secret scanners and sandboxes hide `*.key`.)

## 2026-12-09: three credit run-outs, and the runs that looked fine (spend guards)
- **Faults:** Claude's API credit ran out on 1 December and on 5 December; HeyGen's API wallet ran dry from 7 to 9
  December. (1) The news watch ran `python scripts/breaking.py | tee breaking.log` without pipefail: `tee` succeeded,
  so 56 runs were green while every draft crashed on "credit balance is too low" (Claude's HTTP 400). (2) Catch-alls
  written so an outage never stops a week (visual check, rules, second look, critic, director, judge) also swallowed
  "no credit": the run went on and reported a check as "did not run". (3) A render that failed after voicing left no
  artifact the next run read (`partial-week-*` is never downloaded), so the next run bought the same speech again.
  (4) Face clips were keyed on the audio link, so any re-voice of an unchanged line bought a new face, and a clip
  older than `face_link_days` was bought again because its signed link expires. (5) HeyGen speech went in
  2,400-character chunks, so one changed word re-bought the whole chunk. (6) Nothing capped what a run could spend on
  Claude or HeyGen.
- **Fix (`pipeline/budget.py`, `pipeline/video/store.py`):**
  - Every workflow: `defaults: run: shell: bash` (= `bash -eo pipefail`); `| grep -q` replaced (under pipefail its
    early exit kills the writer with SIGPIPE and the test reads false). `tests/test_spend_guards.py` fails on a
    workflow without it.
  - `budget.is_billing_error` / `reraise_billing` in every catch-all named above, plus the radar, the English critic
    and rules, the Arabic twin and the newsletter. An outage still degrades as before; no credit fails the run.
  - `budget.canary()`: one token from the smallest model (`budget.anthropic.canary_model`) at the start of every
    Claude job, and in the daily health check. news-watch, weekly-roundup and inbox now also alert on failure
    (health.yml's failure alerts get a concurrency group of their own so green runs never replace them).
  - Stores keyed by content, saved to the week's `voice-<week>` release right after each purchase (and in `finally`
    when the run dies) and merged back by the next run: `eleven_sentences.yaml`, `heygen_sentences.yaml`, `faces.yaml`,
    `director_cache.yaml`. Each face clip is downloaded once and published on the release.
  - Claude: every client is `budget.anthropic_client()` (a test fails on a bare `anthropic.Anthropic(`); each call is
    priced before it is sent (input, images at 1,600 tokens, up to 4,000 output tokens) and stopped with `BudgetStop`
    past the run's cap or the day's (`data/spend/anthropic/<day>/`, one file per run so two runs never conflict). HeyGen:
    a pre-flight in phase assemble, and a check before every speech call and face clip.
  - Approval: `claude_ok` / `heygen_ok` workflow inputs (env `ANTHROPIC_APPROVED_USD`, `HEYGEN_APPROVED_USD`), the
    number is in the stop message, as `eleven_ok` since 6 December.
- **Two founder figures were raised** so a normal week is not stopped: the render cap is $1.50 (0.60 proposed; the
  visual check of a full episode is estimated at $0.5 to $1, not yet measured) and the Claude daily cap $15 (8
  proposed; Friday's script run alone is $5 to $8). Script runs are capped at $10, not 8, for the same reason. Check
  the first week's ledger and `usage.json` files and lower them if they hold.
- **Rule:** a check that may be skipped on an outage must still fail on "no money" (`reraise_billing`), and anything
  paid for must be saved where the next run reads it before the next paid call.

## 2026-12-10: alerts on the wrong issue, a publish that cancelled a render, saves that failed green
- **What happened:**
  - 9 Dec: the English breaking Short's render failure was commented onto #216 (titled for s1e07): the alert took
    the first open issue whose title *started* "Run failed: render job". The Arabic twin's green render then closed
    #216, as every green render closed every render alert (#183-187, #196 likewise).
  - 6 Dec: the final-4K chain dispatched its publish run while the founder's corrected render (run 47643973683) was
    waiting for the week. GitHub keeps one pending run per concurrency group (`weekly-<week>`) and cancelled the
    render 2 s later.
  - The release-queue save looped `git pull --rebase && git push && break; sleep 5` and exited 0 after three failed
    pushes: the episode was never queued, so it stayed private, on a green run. Twelve more saves had the same loop.
    7 Dec news-watch 47914303130: a `git pull --rebase` that stopped on a conflict left its markers in
    `data/breaking.json` for the next step.
- **Fix:**
  - Alerts go by the exact title, week and phase included (`.github/scripts/run_failed.js`); a green render closes
    only its own phase and week's alert. A breaking Short's render failure is also posted on the "Breaking Shorts"
    issue. `scripts/mac_alert_relay.py` still matches the "Run failed:" prefix.
  - weekly.yml has a `run-name` ("<phase> week=<week>"); before dispatching publish the chain lists the week's
    unfinished runs (`scripts/queued_runs.py`) and, if a newer render is there, says so on the review issue instead
    of publishing. The founder replies `publish` once that render has finished.
  - Every save to main is `bash scripts/push_main.sh || { echo "::error::…"; exit 1; }` (`::warning::` where a lost
    save is harmless): three tries, `git rebase --abort` after a failed pull, exit 1 at the end.
    `tests/test_weekly_alerts_and_saves.py` fails on a push loop that can end green and runs the script against
    real conflicts.
- **Rule:** a retry loop ends with an explicit failure, and anything matched across runs (issues, runs) is matched by
  its full identity, the week included, never by a prefix.

## 2026-12-11: Arabic breaking Shorts nobody could follow by ear
- **What the founder heard** in the six twins of 9 to 11 December: «المدوّخة» not understood; «عطل» heard as holidays;
  «تضرّروا» unclear; "17 states" with no country; «إجا تاني» for "came second"; "milestone" turned into «محطة»; a closing
  question that meant nothing without «بعد ما سمعت هالخبر». None was posted.
- **Cause:** the translation prompt asked for line-for-line fidelity with "as many words as the English line", so the
  model translated words, not meaning.
- **Enforced in:** `pipeline/breaking_ar.py` `SYSTEM` ("Clear before short": say what the English makes certain, idioms
  by meaning, no word heard two ways, the closing question opens «طيب، بعد هالخبر،») and `CHECK` (those few words are
  not unfaithful). Captions take the voice's month names in standard spelling.
- **Also seen, fixed the same day (next entry):** photos that fail to download (Wikimedia 429) were replaced by a plain
  animation and the visual check passed it; the Amodei Short showed no picture of him for about 20 seconds.

## 2026-12-11: a photo that cannot be shown left an empty backdrop (the Amodei Shorts)
- **What was on screen.** `2026-12-11-brk-amodei-time-person-year-en`: Amodei's photo for 5 s, then 13 s of house
  animation under the Anthropic, OpenAI and Sam Jacobs lines. Its Arabic twin: 22 s of house animation from the first
  frame, no photo at all. The log had one warning (the Sam Jacobs 429).
- **Four causes, one per kind of shot** (read from the renders' `shots.json` on the `previews` branch):
  1. *Buildings.* "Anthropic headquarters" and "OpenAI headquarters" are not in `config/photo_pins.yaml`, so by rule no
     photo is searched. The fallback was `house()` (network, then backdrop), written only as a shot note, never logged.
  2. *A refused download.* Commons found a "Sam Jacobs" file; `upload.wikimedia.org` answered 429 to every try, on three
     renders six hours apart, while Amodei's 1920 px thumbnail (another host) came through in the same seconds. The
     exception went to the general "asset failed" handler: house backdrop.
  3. *The Arabic twin lost its opening photo before any download.* Arabic captions show each name's Latin spelling in
     brackets («داريو أمودي (Dario Amodei)»). `visuals.word_clock` counted those as spoken words (97 for 88), the clock
     ran fast, «photo Dario Amodei» ended at 2.4 s instead of 5.7 s, fell under the 3 s minimum and was merged into
     "Anthropic headquarters" by `_only_faces` with no note. Every Arabic episode with glossed names had its shots cut
     early by the same drift.
  4. *The waits were not waited.* `fetch_photo` took Wikimedia's `Retry-After` in place of its own 20/60/120 s, so
     four tries were over in about 30 s (the timing table shows 32 s of photos in each run).
- **Now** (`pipeline/post/visual_assets.py` `photo_card_text`, the photo branch of `build`):
  - a person whose photo cannot be had (no reusable file, or still refused) gets the name card unpinned officials
    already had: name and role from the label, in the episode's language;
  - a building with no pin gets a title card with the company's name alone ("OpenAI", never "OpenAI headquarters",
    which the founder rejected as a placeholder on 2026-11-28); an Arabic episode writes it as its script spells it
    («أوبن إيه آي{OpenAI}», `script_format.latin_name_map`) and otherwise in Latin. This replaces the 2026-11-28
    choice of the house animation for these shots: the 2026-12-01 rule (a card, never a filler) is the later one;
  - every fallback is logged at WARNING with the shot and the reason, `house()` shots included;
  - `word_clock` leaves the bracketed Latin glosses of an Arabic caption out of the count (English captions unchanged).
    Arabic episodes rendered again will cut each shot on its own line, up to a few seconds later than before.
- **Wikimedia 429** (`pipeline/post/photos.py`): the User-Agent now follows Wikimedia's policy (project name, the
  repository's URL as contact, no email); our wait is the longer of ours and `Retry-After`; a file still refused is
  asked for once more as a standard 1280 px thumbnail; a fetched file is written whole or not at all. **Not proven:**
  why that one file was refused. The container that made this change cannot reach Wikimedia, so the cause (the old
  generic User-Agent, the full-size original on `upload.wikimedia.org`, or two to five Shorts rendering at once from
  GitHub's shared addresses: the twins start 4 s apart, and the 07:24 batch was five) is inferred from the logs.
  The `utm_` parameters are Wikimedia's own and were also on the thumbnail that worked.
- **Check before trusting the search:** the refused file was `Usafa-2025_…_Sam_Jacobs_(1).jpg`. The title matches the
  name, but "USAFA 2025" suggests another Sam Jacobs than TIME's editor. A common name is not proof of the person:
  pin people in `config/photo_pins.yaml` when a Short matters.
- **The visual check disagreed with itself** (flagged the English Short, passed the Arabic one with the same empty
  frames). Nothing in code said an empty shot under a photo cue is a fault; `no_photo_found` (2026-12-02) even dropped
  the model's `not_the_subject` doubts on such shots. The English flag survived only because the model filed it under
  `other`; the Arabic run's doubt was dropped or cleared. Now `visual_check.photo_fallback` reads the edit's own
  notes: a name or title card is one of our cards (no model call, no flag), and house footage under a photo cue is a
  `blank` flag made in code (`missing_photos`), major, in every language. The brief also names it.
- **Rule:** a fallback that changes what the viewer sees is logged where it happens, and a fault code can know is
  flagged by code, never left to how a model words it.

## 2026-12-11: three preview runs hung 360 minutes each, and the health report hid its own alerts
- **What happened:** on 1 December three `preview` runs sat until GitHub's 6-hour default killed them (18 runner-hours
  for nothing), because no job set its own limit. The daily health report listed 60+ "People posts … may be skipping"
  lines, so a real problem in it was easy to miss, and the Mac relay did not alert on `Health:` at all.
- **Enforced in:** every job sets `timeout-minutes` (about three times its 95th-percentile duration, at least 10;
  `tests/test_ci_workflows.py::test_every_job_has_a_timeout`). `pipeline/publish/health.fold_quiet` turns the quiet
  accounts into one count line with the names folded; `scripts/mac_alert_relay.py` alerts on `Health:` only for lines
  that are not that noise. The health check also reads the ElevenLabs balance and the LinkedIn token's expiry, and
  closes the bot's daily `Inbox:` / `WhatsApp kit:` issues after 3 days (`scripts/health.py tidy`).

## 2026-12-11 — news watch spent two thirds of each run grouping headlines
- **Seen:** each two-hourly news watch took about 12 minutes, 8.4 of them in `news_watch.clusters`: some 2.4 million
  headline pairs on a ten-day store of 7,400, most of them reaching difflib's slow `ratio()`.
- **Fixed** in `pipeline/ingestion/news_watch.py` (`_Head`, `_lcs`) without changing a single group: a pair is ruled
  out first by its longest common subsequence (difflib's matches are one common subsequence, so 2·LCS/length is an upper
  bound of `ratio()`), computed bit-parallel against each story's first headline, which is prepared once; ids are
  hashed once. Locally on the real store: 403 s to 24 s, the same 4,989 groups.
- **Enforced in:** `tests/test_news_watch_speed.py` keeps the old rule as `_clusters_reference` and compares group for
  group on random headlines and on the stored ones (`NEWS_WATCH_FULL=1` for all 7,400). Any later change to the rule
  changes both, or the test fails.
- **Not done:** the Google News searches stay one after another. They all go to one host, and its 429s were fixed by
  spacing them (`_Throttle`); running them side by side would bring the burst back.

## 2026-12-11: the Arabic closing line never played
- **What:** the founder picked the Arabic breaking-Short outro on 8 December and `breaking_ar.py` wrote it into every
  twin's `breaking.yaml`, but `post/shorts.py` mixed a closing line only when the language was `en`. The four Arabic
  Shorts posted on 11 December ended on a silent card.
- **Enforced in:** `shorts.outro_for` (a Short's own recording plays in any language; the default English line stays
  English-only) and `tests/test_shorts_hook.py`. A recording added for a new language needs a render looked at to
  the last second, not only the file committed.


## 2026-12-11 — pacing stuck at 5-6 on W49: the rewrite only ever saw three fixes
- **Seen:** four re-scores of the aired W49 script (two with the current critic, two with the batching branch's)
  all gave pacing 5 or 6 while hook, flow and Arabic stood at 9-10. The critic named the same cause every time:
  the Ergo, NVIDIA and GITEX stretches put numbers back to back with no pause. "One figure per breath" was already
  a house rule (`config/lessons_editorial.md` #8, `config/style_guide.md`), but the fix-and-rescore loop handed the
  reviewer only the critic's worst three fixes, so an axis carrying a dozen major defects could never reach the bar.
- **Enforced in:** `pipeline/scripting/critic.fixes_as_instruction(c, min_score)` now also lists every MAJOR defect,
  with its quoted words, on any axis below `critic.min_score`, in both the script loop and `polish`
  (`tests/test_script_quality.py::test_every_major_defect_on_a_below_bar_axis_goes_to_the_rewrite`).
- **Check on W50:** the critic's pacing in the review issue; it should reach 7.

## 2026-12-11 — a live TikTok Short stayed "unconfirmed"; cross-platform check
- **Fault:** the Arabic "AI attacks on 17 US states" Short went out through Buffer, but Buffer still said `sending`
  when the run's 900 s wait ended, so the queue said `unconfirmed`. It was live and public on TikTok; the record was
  fixed by hand (#259). Six other TikTok records still read "in your TikTok drafts" after being posted (#262).
- **Fix:** the hourly `social post` run first asks Buffer again about every `unconfirmed` Buffer post
  (`social.settle_unconfirmed`, `Buffer.status`): sent → posted with its link; Buffer error → an ordinary `failed`,
  so the usual retry and attempt limit apply; still sending or unreadable → asked again next hour. Unconfirmed posts
  from other services are left for a person. New `unconfirmed` Buffer records carry `via: buffer`; older ones are
  recognised by an error that starts with "Buffer ". Tests: `tests/test_social.py` (settle tests),
  `tests/test_social_settle_run.py`.
- **Checked live on 11 Dec:** every post the queue records exists on its platform, and nothing extra: YouTube 48,
  Instagram 42, Facebook 41, LinkedIn 47, TikTok 47 (after deleting two duplicates). Instagram shows only the
  account's "AI-generated profile" tag, not a per-Reel "AI info" label: the label requested through Composio does
  not appear to land. Our own Meta app token is the route that sets it.

## 2026-12-11: Gulf 1, a true qaf and a doubled «سّ» on the HeyGen Arabic voice
- A respelled Arabic word is a guess; HeyGen instant voices take an inline IPA pin, `<pron ipa="/jilqut/">يلقط</pron>`,
  and say it as written. The founder picked the pinned true (MSA) qaf over the plain spelling by ear. Use a pin when a
  sound keeps coming out wrong (config/pronunciation_heygen_ar.yaml). Only HeyGen's phone set is accepted: /jɪlqʊtˤ/ was
  refused, /jilqut/ worked.
- A shadda is stripped, so a doubled letter is written twice («بيكسسرها»).
- Since sentences are voiced one by one (2026-12-09), a pause after a full stop was sent alone and HeyGen refused it
  (HTTP 400). A pause now rides with its neighbour (tts.tagged_sentences, tested).
- GitHub now refuses pushes carrying the founder's personal email: commit with the GitHub no-reply address.

## 2026-12-11: half-price batches and a prompt cache that is read (quality-neutral savings)
- **Seen:** 214 of 228 Claude calls of a week read 0 cache tokens. The critic's samples ran one after another and a
  medium-effort sample can pass 5 minutes, so the 5-minute cache had expired by the next sample; its voice-lint
  notes sat inside the rubric, so the ~10k-token brief changed every round. The reviewer's ~11k-token brief was never
  marked. Single calls (the English critic, a breaking Short's second look) paid cache writes nobody read. The radar,
  the ranking judge, the inbox and the explainer scripts waited on nobody, yet paid the full price.
- **Fix (`pipeline/batching.py`, same models, effort, prompts and samples):**
  - Message Batches at half price for the radar's tagging, the judge's runs, the daily inbox sort and an explainer
    series written in lockstep (every draft, critique and revision stage as one batch). Each batch goes through the
    spend guard: `client.messages.batches.create` is priced at the batch price and checked against the run and day
    caps before it is sent, its estimate is held until the answers are read, and each answer is metered at the
    batch price (`budget._Batches`, `usage.BATCH_PRICE_FACTOR`). Structured outputs: the schema is sent as
    `parse()` sends it and the answer validated with the same Pydantic model. A batch not done by its deadline
    (`batch.sites.<site>.deadline_minutes`) is cancelled, its finished answers kept, the rest sent as normal calls.
    `batch.enabled: false` (or a site's own switch) puts everything back as it was. Calls with refusal fallbacks
    (writer, reviewer, director) are never batched.
  - Cache: the critic's samples start once the first has begun streaming (`batching.staggered`), the brief is kept
    for an hour and the voice-lint notes go after the script; the reviewer's brief is kept for an hour; the judge's
    runs share their stories through the cache when they are not batched; the visual finder sends its first group
    alone; single calls mark nothing.
- **Check after the first live week:** usage.json `cache_read` on critic and review pass > 0 and `batch_calls` on
  extract / rank / inbox; and re-score reviewed/2026-W49 (phase `score`) to see the critic's scores do not move now
  that the lint notes follow the script instead of the rubric.
- **Rule:** a call nobody waits on goes through `batching.run`; calls that share a prefix start after the first has
  begun streaming; a cache mark goes only where a second call will read it.

## 2026-12-11: savings on the quick phases and on recurring face lines (founder-approved)
- **What it cost:** `voicelisten` (123 runs) went through the whole render job: the week's artifact downloaded
  (W48-en: 5.5 GB, 48 to 376 s) and all of output/ zipped and uploaded again; publish and announce uploaded it again
  too, and all three restored the 1.5 GB Whisper cache they never use. The face store was per week, so a recurring
  face line was bought again in every episode: the standing host introduction (text 8c244d0c, chunk 03-face) was paid
  for in three episodes, about $1 each (about 10 s at $0.09 to $0.10 a second).
- **Lighter quick phases (`weekly.yml`, `scripts/week_files.py`, `tests/test_week_files.py`):**
  - voicelisten reads text files only (traced, and proved by an audit hook on every file a voicelisten opens): it reads
    them out of the artifact's zip by HTTP range (`week_files.py pick`). Any doubt fails that step and the whole
    artifact comes down as before. Its audio comes from the voice-<week> release, never from the artifact.
  - voicelisten, publish and announce no longer upload output/ again: their text files go up as `light-week-<week>`
    (youtube.json, the "one upload per week" guard; newsletter.md; voice.yaml; the voice pack). Every render-job run lays
    the newest of them over the week's artifact when it is newer, so the next run sees exactly what a full re-upload
    would have carried. Not carried: `linkedin_episode.mp4`, a cache no green announce reads again.
  - None of the three restores the Whisper cache. They keep the render image: they need ffmpeg (audio join, the listen
    file, LinkedIn's lighter copy), and the image's setup (44 s) beats apt's (76 s to 9 min).
  - **A live run must confirm:** the pick's log line ("Picked N small files ... MB read of ... MB": GitHub's storage
    link honours range requests), the next assemble's "small files of a later light run" step, and that a second
    `publish` of a week still says "Already uploaded".
- **Shared face store (`pipeline/video/faces.py`, `tests/test_faces_shared.py`):** release `voice-shared`,
  `faces_shared.yaml`. Key: the weekly key (text_sha, picture link, engine) plus the picture's own bytes, the voice
  that spoke the line (`voice_sig`, written by the voice step since today: provider, voice, model, settings) and the
  clip format. Asked before buying, written after (with a copy of the audio the clip was made from). A clip is reused
  **with that audio**, its length and word timings, because the picture's lips follow that take; voicelisten takes it
  too, so the listen file plays what the render keeps. A week that bought its own clip keeps it. Lines voiced before
  today name no voice and are never shared: the intro is bought once more, then never again. Off with
  `video.heygen.face_shared: false`.
- **The founder's standing intro changed on 2026-12-11 for the GITEX wrap only:** that episode's intro is new text, so a
  new key: bought once for it, and the standing intro keeps its own shared clip for every other week. Never "fix" a
  shared clip by editing the store: change the line, and it is a new clip.
- **Rule:** a run that only reads text must not pay for the week's videos, and a clip paid for once is found by every
  episode that would buy the very same clip.

## 2026-12-11: the repo reached 7.4 GB because of the previews branch
- **Measured** (REST API): repo size 7,438,300 KB. The `previews` branch held 139 commits (all since 2026-12-01) and
  2,660 distinct files totalling 7.73 GB, of which 7.55 GB were MP4s (episode previews 6.97 GB, Shorts in
  `<week>-files/` 0.40 GB, `fetch/` 0.18 GB); its current tree was only 2.43 GB. Video does not compress or delta in
  git, so every preview (30-90 MB, about ten a day) stayed in the history for good. `main` is 66 MB;
  `data/news_watch.json` (7.9 MB, 290 commits since 2026-11-17, 12 a day) packs to about 30 KB per version, so it
  is churn, not size.
- **Cause:** `scripts/preview.sh`'s 2.5 GB cap bounded the branch's tree, not its history.
- **Enforced in:** `scripts/preview_media.py` (videos, Shorts and voice reads are assets of the rolling release
  `preview-media`, replaced in place, the oldest pruned past 20 GB or 900 assets), called by `scripts/preview.sh`
  before the branch push; the branch keeps text and pictures only, an older copy of a moved file leaves it, and a
  video-only preview makes no branch commit. Links: `scripts/review_issue.py`, `scripts/breaking_issue.py`;
  `visual-check.yml` reads the release first. `tests/test_preview_media.py` runs preview.sh against a local remote.
- **Still to do (founder's approval):** the one-off history cleanup of the branch (a force-push); until then the
  repo stays at its size, it just stops growing by the videos.
- **Rule:** nothing binary and recurring is committed; it goes to a release asset (as voice-, listen- and social-
  releases already do).

## 2026-12-11: the 4K final on the founder's Mac, with no key on the laptop (built, not yet run on the Mac)
- **What a missing key used to mean:** without `HEYGEN_API_KEY` or `ELEVENLABS_API_KEY`, the render quietly changed
  route. `eleven` turned off, so the HeyGen voice took over. `faces_on` turned off, so no face clips were attached.
  `voice_week` and `face_week` refused at once, even when every line and clip was kept. Without `PIXABAY_API_KEY`,
  every stock shot became a house shot ("no stock key"). Without `ANTHROPIC_API_KEY`, a director cache miss became
  the rule-based shots. On GitHub the keys are always there, so none of this showed. On a machine without keys the
  result would have been a different video, with no error.
- **Rule:** a key decides whether something can be **bought**, never which route a render takes. With `LOCAL_RENDER=1`
  (`pipeline/local.py`), anything that would have to be bought or asked for stops the run with `local.Stop`. It is a
  `SystemExit`, so no `except Exception` catch-all can turn it into a fallback. The message names the GitHub step
  (`prepare`) that fixes it. A shot that fails to download or draw also stops the run. `--allow-fallbacks` accepts
  the house shot, as GitHub would.
- **Where it is enforced:**
  - `tts.voice_week`, `eleven_tts.voice_week` and `faces.face_week` ask for the key only when something must be bought.
  - `run_pipeline._heygen_preflight` stops on the Mac when anything is pending.
  - `run_pipeline._directed` stops on a director cache miss.
  - `visual_assets.offline_stock` replays the stock answers that `prepare` recorded (`stock_index.json`, every search
    and every pinned or last-picked id). A search it has no answer for stops the run.
  - Tests: `tests/test_local_render.py`.
- **Phase `prepare`** (weekly.yml):
  - It runs the voice and the face clips, the gates and the director, records the stock answers, and renders nothing.
  - It uploads `kit-week-<week>`: the week's folder without media, a few MB, instead of the 0.2–5 GB week artifact.
  - `local_kit.json` holds the reviewed script's SHA, so the Mac refuses a kit made for another script.
- **The Mac's video goes on a DRAFT release `final4k-<week>`:**
  - Why a draft: `voice-<week>` releases are public, and an episode must not be public before its slot.
  - The video is cut into parts under GitHub's 2 GiB file limit, each part and the whole checked by SHA-256. The
    manifest is uploaded last, so an unfinished upload is never published.
  - The publish run takes the video with `local_video=final4k-<week>` (`scripts/local_release.py fetch`).
- **One episode, one upload:** `scripts/publish_guard.py` runs before every publish. It reads `data/releases.json` from
  main through the API, not from the checkout: a queued run's checkout is older than the run before it. It refuses a
  week that already has a live upload, unless this run's own folder carries that same video (only announcing is left)
  or `publish_again` is set.
- **No Apple hardware encoder:** measured on 2026-11-30, it was slower and of lower quality (see that entry).
- **Not verified:**
  - anything on the Mac itself: the setup script, Homebrew's ffmpeg filters, fonts under macOS fontconfig, Whisper
    on arm64;
  - the render and upload times;
  - a side-by-side comparison with GitHub's 4K of the same week;
  - the first `prepare` run on GitHub.
  - Here, only the 1280x720 test render's card and animation passes ran in local mode. The labels pass did not run:
    this machine has a Playwright version mismatch.

## 2026-12-11: two faults that only the merged branches showed

Four branches were green on their own (savings on the model calls, savings on the render, the repo size, the Mac render).
Merged together for one review, two faults appeared that no single branch had.

- **The Mac's 4K final and the announcement (weekly.yml).**
  - What happened: one branch made `publish` upload only the week's small files (`light-week-<week>`). Another made
    `publish` fetch the Mac's 4K final into `output/` (`local_video`). Together, the Mac's video existed only inside
    the publish run. The later `announce` run read the week's older artifact: GitHub's own render, in the draft-first
    flow the 1280x720 draft. That is the video it would have posted to LinkedIn and Facebook.
  - Fix: a publish with `local_video` uploads the whole `output/` as `week-<week>` and skips the two light steps.
  - Enforced by: `tests/test_week_files.py`, the step table for publish with and without `local_video`.
- **Batch deadlines longer than the job that waits (config/settings.yaml `batch:`).**
  - What happened: the batch deadlines were set on one branch, the job limits live in the workflows. inbox waited up
    to 45 minutes in a job with 10 (`inbox.yml`). The judge waited 10 minutes, plus the 90 s grace and the normal
    calls, in jobs with 10 and 15 (`rank-dry.yml`, `explainer.yml`). A job cut off while it waits leaves the batch
    running and billed, and the spend is never recorded.
  - Fix: inbox and ranking_judge wait 4 minutes. radar_extract is off: it saved about 2.5 cents a week and could add
    15 minutes to the weekly script job (90 minutes). The built-in defaults (`batching.DEFAULTS`) equal the settings.
  - Enforced by: `tests/test_batch_and_cache_savings.py`. For every site that is on, the wait plus the grace plus
    4 minutes of headroom must fit the shortest job that starts it. The jobs are read from the workflows' `run:` lines.
- **Rule:** a green branch says nothing about the other open branches. Before merging several, merge them into one
  trial branch, run the tests there and read the combined workflow. A setting that makes a job wait (a deadline, a
  poll) is checked against that job's `timeout-minutes` by a test.
- **Also fixed in the same review:**
  - `explainer_episode.write_series`: one episode whose save failed no longer discards the later episodes' paid scripts.
  - `run_pipeline._prepare_rest`: the stock answers are recorded from the directed script.
  - `scripts/render_local.py`: the model's key is dropped on the Mac like the others. The Mac's final is therefore
    not visually checked there (`docs/LOCAL_RENDER.md`).
- **Looked at and left as it is:** a pronunciation fix does reach a shared face clip. `text_sha` is taken from the
  text sent to the voice after the tables are applied, and it is part of the shared key
  (`tests/test_faces_shared.py` holds this for both voices).

## 2026-12-12 — Instagram through our own Meta app
- **Why:** Reels posted through Composio show only the account's "AI-generated profile" tag, not a per-Reel "AI info"
  label (checked in the app, 11 Dec). Our own app can set `is_ai_generated` itself.
- **What Meta gives a new app:** no Instagram-login setup, only the unified login. Its token is a Facebook-login
  token (`EAA…`), served on graph.facebook.com with the account's id, not `me` on graph.instagram.com.
  `social.Instagram` takes `base` and `uid` for this; `social.instagram_own_app_poster` uses it when
  `INSTAGRAM_GRAPH_TOKEN` is set and answers. Tests: `tests/test_social.py` (own app), `tests/test_announce.py`.
- **A new route must not make posting less reliable:** the token is checked at the start of each run, a refusal
  before publishing falls back to Composio for that Reel, and a failure at the publish call is `unconfirmed`.
- **Moving a Page between business portfolios cuts off Composio** (its Facebook access is per portfolio). The
  `connect` check showed "no Page connected" until AI This Week was ticked under Business integrations.
- **Not yet proven:** a real Reel through the own app, and whether its "AI info" label shows. Check the first one.

## 2026-12-12 — the direct Facebook route sent no AI label
- **Found before it went live:** `FacebookPage.post_reel` (our own Page token) never sent the AI-generated flag;
  only the Composio route did. Setting `FACEBOOK_PAGE_TOKEN` would have dropped the "AI content" label from every
  Page Reel. No Reel went out that way: the token had never been set.
- **Fix:** the finish call sends `is_ai_generated` (the name Composio's tool exposes for the same Graph call; Meta's
  reference was not checked). If Facebook refuses the flag the Reel still posts and the record says
  `ai_label: refused`. `facebook_poster` takes the relay as a fallback for refusals before publishing; a failure at
  the publish call is `unconfirmed`. Tests: `tests/test_facebook.py`.
- **Sign-in link:** `publish_video` removed from `FB_SCOPES` (Meta: "Invalid Scopes: publish_video").
- **Check on the first Reel through the own token:** the "AI content" label on the Page.

## 2026-12-12 — Facebook sign-in accepted, but no Page listed
- **Seen:** `connect` → `facebook` exchanged the code, then stopped: "No Page named like 'ai this week' among: none".
  The consent screen cannot continue with no Page ticked, so a Page was granted and `/me/accounts` still listed none.
- **Likely cause (not confirmed with Meta's reference):** the Page was moved into the AI This Week business portfolio
  the same day; Pages held through a portfolio are left out of `/me/accounts` unless the sign-in has `business_management`.
- **Fix:** `connect.facebook_page` asks for the Page by `social.facebook_page_id` when the list has no match, never
  takes another Page in its place (one listed Page used to be accepted whatever its name), and on failure prints the
  Pages listed, Facebook's answer for the id and the permissions granted. Tests: `tests/test_connect_facebook.py`.
- **If the id lookup is refused too:** add `business_management` to the app's Page use case and to `FB_SCOPES`.

## 2026-12-12 — W50 draft: 15 of 59 stock shots were a plain backdrop, and the visual check named a different few each run
- **Seen:** four draft renders in a row each "fixed" the shots the visual check flagged, and each new check flagged
  others. The check reads one frame per shot and its verdict varies; the render's own record (`shots.json`, notes
  "no stock result") listed all 15 from the first draft on. Two tag fixes also went to the wrong line: a clip that
  runs on into the next sentence belongs to the tag BEFORE the line the check quotes.
- **Cause, measured** (`scripts/stock_diag.py`, workflow `stock-diag`, read-only): the director asks for "city
  skylines of the region" and "people at work", and the footage filter dropped exactly those clips: "Dubai skyline"
  returned 31 Dubai-tagged clips and kept 2 (the rest fell to "cityscape", "sky", "sea"); "retail staff using a
  tablet in a shop" kept 1 of 40 ("woman"). Long descriptive searches also return few on-topic clips at all.
- **Enforced in:** `visual_assets.asked_for`: a search that names a city view or people at work lets those tags
  through for that search only; NEVER, NO_FIGURES, COUNTRIES and the Gulf-place rule are unchanged
  (`tests/test_visual_assets.py::test_a_search_for_a_city_view_or_people_at_work_keeps_the_clips_it_asked_for`).
- **Working rule:** after a draft render, read `shots.json` for "no stock result" before trusting the visual check,
  and fix the tag that owns the clip, not the line under the flagged frame.

## 2026-12-12: the GITEX wrap-up skipped the director and rendered as cards and filler
- **What happened:** the wrap-up was written by hand in a session with its own `[Visual]` lines: 40 of 43 shots
  were title and number cards. A script with shot markers counts as directed (`_directed` / `is_directed`), so the
  director never ran and nothing applied the visual standard. Cards whose narration ran past the 11 s hold were
  padded with a generic house animation. The founder found it plain on release day; it took three renders
  (photos and animations, then the filler slots) to fix, each needing a new upload and a hand edit of
  `data/releases.json`.
- **Fix:** assemble checks the shot list itself before anything is voiced or rendered (`pipeline/post/shot_gate.py`,
  `run_pipeline._shot_gate`, `tests/test_shot_gate.py`): a long video may be at most 75 % cards
  (`post.shot_gate_max_card_share`; directed weeks run 31-61 %), and no card may carry more narration than its hold
  plus one shot. `reviewed/<week>/visuals_ok.txt` with the founder's reason lets one week pass; Shorts and listen
  runs are not checked.
- **Also:** a hand-written or special episode goes through phase `direct` like any week. Episode-folder photos now
  work as `[Visual: photo Local:<file>]` with a credit in `reviewed/<week>/photos/credits.yaml` (the GITEX
  media-centre photos, founder's choice for this episode only).
- **Release-list race:** two publish runs failed to save `data/releases.json` because the release job pushed at the
  same moment; the uploads were fine and were queued by hand. Fixed 2026-12-13 after it hit W50-en too (run
  49081565147): the render's checkout is hours old, the release job rewrites the queue every 20 minutes, and both
  edit one JSON array, so every `git pull --rebase` stopped on a conflict. `scripts/push_main.sh` now registers a
  git merge driver (`scripts/json_merge.py`, files named in `.gitattributes`: the release queue, `stock_used.json`,
  `photos_used.json`) that merges entry by entry; a released entry beats a waiting one. Test:
  `test_push_main_merges_a_release_queue_changed_on_main_meanwhile`. A new JSON file several jobs save goes in
  `.gitattributes` too.
- **Then the purple slides (same day):** after the long cards were split, the founder still found "multiple places
  with a plain purple slide". A shot whose stock search or photo came back empty fell back to the house network
  animation, rationed to 5 % of the picture (`visuals.house.network_share`), then to the still purple backdrop, and
  only a note in an internal list said so. Now every fallback is logged with its time and written to
  `fallbacks.json`; publish refuses a render with a house animation or backdrop in it
  (`shot_gate.publish_faults`, `youtube_upload.run_publish`) unless `visuals_ok.txt` carries the founder's reason.
- **After release (same day):** the Arabic upload went out titled «جايتكس» with the same spelling in one chapter line,
  though `reviewed/<week>/plan.json` already said «جيتكس»: `scripts/apply_reviewed.py` copied the reviewed plan only
  when the output folder had none, and the render reused the earlier run's plan. The reviewed plan now always wins.
  The chapter line comes from the script's `[Section]` title, not the plan: the earlier «chapter heading» fix had
  edited the plan, so the script heading stayed «جايتكس». A written heading is MSA spelling even where the spoken line
  keeps the voice's form.
  The English My View photo (meant as the government hall) was a robot head: a photo is checked by looking at it, not
  by its gallery name. A `Local:` photo replaced under the same name is now made again (the shot cache keys it by its
  bytes, `visual_assets.shot_cache_key`).

## 2026-12-12 — our own B-roll library: 20 clips made in code, and the HeyGen clips lived only on HeyGen's links
- **Seen:** the founder asked for a library every video can pick from. Twenty new clips were made in code (HTML +
  Canvas/WebGL, rendered by headless Chromium and ffmpeg) on one machine, two renders at a time; their sources,
  masters and notes lived only in that machine's folders. The 20 older HeyGen clips existed only as
  `resource2.heygen.ai` links in `config/clip_library.yaml`, which HeyGen may expire. The clips' own notes guessed
  episode names that do not exist (`s2e05-gulf-data-centre-boom`).
- **Now:** sources in `broll/<slug>/` (npm packages listed, never `node_modules`; generated data built by
  `npm run build`), the renderer in `scripts/broll_render.py`, one catalogue `broll/catalog.yaml` (40 clips, real
  reviewed/ folder names in `episodes`, checked by `tests/test_broll_library.py`), and `config/clip_library.yaml`
  generated from it (`scripts/broll_catalog.py`, `--check-urls` for dead links). Masters go on releases, never git:
  `broll-v2` (4K), `broll-v1` (1080p), `broll-heygen` (our copies), by `scripts/broll_publish.py` or the
  `broll-render` workflow (one job per clip). A master counts as finished only when its contact sheet is newer
  than the mp4 and no render is writing it: the mp4 appears first.
- **Library first:** a stock shot whose search names a library clip's subject (two or more shared subject words and
  at least half the search's; colours, light, "data", "animation" do not count) takes the clip before any stock
  search, each clip at most once an episode, shared with the house fallback. A pinned or kept clip stays; clips
  that show one event (an outage, a breach) are `by_key_only`; the director sees every key with its "not under"
  note and may ask by key. A light theme once skipped clips on the house violet ground; since the founder's call
  on 2026-12-13 (paper option C) the paper explainers take them as dark full-screen shots, and the director's
  list marks them so.
- **Blocked in the agent session:** release creation and the HeyGen host were refused there (HTTP 403 from GitHub
  for releases; the session's network for `resource2.heygen.ai`), so the masters were not uploaded from it.
  Working rule: a cloud agent session may not be able to create releases; plan the upload through the workflow
  or a machine where `gh release create` works, and keep the only copy of a render out of a disposable container.

## 2026-12-12 — the GITEX wrap's announce failed twice, for three separate reasons

- **English (#278): a YouTube id can start with `-`.** `--video-url -JWxjh1YUh8` reads to argparse as a new option,
  so the phase died before doing anything. The render step now passes `--video-url=<id>` as one word; a test runs
  the workflow's own line with such an id.
- **Arabic (#281): Facebook refused the episode as one request (HTTP 413)** on the first run of the native Page-video
  path. LinkedIn had already posted. `FacebookPage.post_video` now uploads in the chunks Facebook asks for
  (`upload_phase` start → transfer → finish, in Meta's Page Videos reference), which needs only the Page token.
  Meta's newer Resumable Upload API was not used: its docs show a user token, which the pipeline does not keep.
  Meta documents no single-request size limit. Unverified until the next announce runs.
- **The alert said "failed before the pipeline ran", and it had.** The error quoted the Graph path, which holds the
  Page id; the id is a repo secret, so GitHub dropped the whole `error` output ("Skip output 'error' since it may
  contain secret"). Facebook errors now say `<page>`, and the alert's fallback names both causes.
- Working rule: a value stored as a secret must never appear in an error message, even one that is not secret.

## 2026-12-12 — review of the week's posting code: a token could reach the public queue, and a crash could double-post

- **Token in the queue (H1).** Instagram and Facebook reads send `access_token` in the query string. When a
  connection fails, requests quotes the whole URL, and that text was stored as the record's `error` or relay
  `note` in `data/social_queue.json`, a public file, then copied into issues by `breaking-post.yml`. No token was
  ever committed. `save_queue` now scrubs every posting record (secret-looking environment values, and any
  `access_token=` / OAuth / Bearer value), and `post_due`'s run lines are scrubbed too.
  Still open: moving the token into an `Authorization` header. That needs a live check that graph.instagram.com
  accepts it.
- **Lost posts (H2).** A failed file download for one Short escaped `post_due`, and the hourly run saved the queue
  only at the end, so Shorts already posted that hour were posted again the next hour. A fetch failure now skips
  that Short only (no attempt counted), and `scripts/social.py` saves the queue in a `finally`.
- Still open from the same review: a cancelled job (timeout) still loses unsaved records (H3); Composio and Buffer
  publish errors can be retried into a second post (H4); the settle step rarely runs (M1); a name match can pick
  the wrong Page (M3); the old `INSTAGRAM_TOKEN` route still wins (M4).

## W50 first comments linked the wrong episode (2026-12-13)
- The Arabic W50 comment was in English and linked the English W50 (its own twin); the English one linked the Arabic
  GITEX wrap. `scripts/release.py` took the newest public episode in any language, and the text had no Arabic.
- Fixed: the link is the newest public episode in the same language and not the same story
  (`week_language`, `story_week`); the Arabic edition's comment uses `publish.first_comment.ar` (written Arabic).
  Enforced by `tests/test_release_first_comment.py`. Before pinning a first comment, read it.

## End screens: where the two elements fit on our end card (2026-12-13, W50)
- Added in Studio (Editor → End screen) over the 15 s end card only: start = duration − 15 s.
- Video element "Best for viewer" (not "Most recent upload": that can be the other language's edition), at its
  minimum size, low in the middle between the portrait and the right column.
- Subscribe element in the striped gap above it, between the portrait ring and the title. Not at the right edge: the
  circle is too big for the margin and covers the title or the Subscribe/«اشترك» button (the Arabic column is
  right-aligned, so the bottom-right corner hides «اشترك» entirely).

## Council and x10 made standard (2026-12-13)
- Both caught real faults when run by hand (W47 x10: blank source cards, purple fallbacks, off-tone clips; W50
  council: opening and story logic). Now the council runs on every script in the pipeline
  (`pipeline/scripting/council.py`, tests `tests/test_council*.py`) and the x10 is a session checklist
  (`docs/X10_REVIEW.md`). Outside models see only scrubbed text (`outside.scrub`, tested with diacritics).

## Cinematic opening shot: what worked and what did not (2026-12-13)
- **Seedance (Cinematic Avatar, Pro) refused the presenter's face twice** ("flagged by our moderation system"),
  refunded. HeyGen Video 1 through the same tool made every take at about 1.2 credits a second (6 per 5 s take, 720p,
  delivered 1344x768 at 24 fps).
- **What made it look real:** a scene whose light matches the source photo (soft front light), the wardrobe named in
  the prompt, eye contact from frame one, a slow ~10 % push-in, and a background that does not change. Night skylines
  and backlit sun looked pasted-on; invented Gulf skylines read as fake (and a "waterfront" read as Barcelona or
  Tel Aviv); a flat violet set put too much violet before the violet cards.
- **Kept:** look D's own room, made by passing `look_d_navy_blazer_rest_v4.png` (raw GitHub link) as a reference with
  the "Anchor – navy blazer, white tee (centre)" look: the open cuts into the greeting with no change of room.
- **Sharpness:** HeyGen's 4K upscale (BytePlus) is clearly sharper than an ffmpeg Lanczos upscale (eyes, beard, skin);
  upscale first, then interpolate 24→30 fps (minterpolate mci). Label «نسخة رقمية مولّدة بالذكاء الاصطناعي» on it.
- **Use:** `video.voicefirst.open_clip` (off by default; a week turns it on in `reviewed/<week>/speech.yaml`). It plays
  silent under the music in the lead-in; the face span still starts at 0, so nothing is laid over it.
  Test: `tests/test_voicefirst.py::test_an_opening_shot_plays_in_the_lead_in_and_the_face_follows`.
- **Reaching HeyGen files from a session:** resource2.heygen.ai is blocked here; the `fetch` workflow downloads them
  onto the `fetch-files` branch (replaced each run), which the contents API can read.

## 2026-12-13 — Instagram review (45 Reels, 13 Nov–12 Dec): reach without retention or replies
- **Seen:** 92.5% of views from non-followers, but a 50–65% skip in the first 3 s, 0 comments, 0 shares, 2 saves;
  Reels posted in bursts (3 in 8 minutes on 3 Dec: 120, 7 and 6 views); "Should Gulf governments…?" drew no answers.
- **Spacing:** one clip per 20 h across the whole queue, breaking Shorts first; a story's other language 24 h after the
  first (`social.spacing_ok`, `min_gap_hours`, `twin_gap_hours`); the week's clips are planned one a day, Mon–Sat.
- **Questions:** a forced choice about the viewer's own organisation, and the channel's own pick ("Our pick: …") as
  its first comment on YouTube and Instagram (`breaking.QUESTION`, `translate.ShortHook`, `social.first_comment_line`).
- **Hooks:** the first line states the consequence with its figure; the Gulf angle by the third line (`breaking.SHAPE`).
- **Hashtags:** the Short's own place, company or regulator tags first; `social.topic_only` tags only when named.
- **Carousel:** a question slide about the reader's company, and `carousel` action `instagram` posts the slides.
- Tests: `tests/test_social_spacing.py`, `tests/test_carousel.py`.

- **2026-12-14 — a late platform post restarted the clip gap.** Short 2's TikTok/LinkedIn went out 14 h after its
  YouTube post (approved later), and spacing counted from that, pushing the next three Shorts to 02:00 Gulf.
  Spacing now counts from each clip's first post (`social.first_posted`, test_social_spacing.py).

## 2026-12-14 — TikTok review (53 posts, 17 Nov–14 Dec): viewers leave at 0:01
| Lesson | What happened | Now enforced by |
|---|---|---|
| The opening is the shared fault | All 10 clips reviewed lost most viewers at 0:01-0:02 (avg watch 2.4-6.2 s on 30-40 s); the title band, the line over the picture and the first caption said the same thing at once | Test 1 (A/B/C openings, `post.shorts.hook_test`), `config/platform_playbook.md` |
| Topic sets how far TikTok tests a clip | Security and money stories: median 317-344 views; policy: 112 | TikTok-only topic filter until 28 Dec (`social.per_platform.tiktok`) |
| A side line reads as another story | DoorDash Short: a line on US encryption guidance from the same article; the review took it for a cutting fault. No cutting fault: the line was in the script | `breaking.SHAPE`: one story, one payoff |
| A platform's finding is not every platform's | Founder 2026-12-15 | `config/platform_playbook.md`, `social.per_platform` |

## B-roll loop seams: moving vehicles must all look the same (2026-12-14)
- Two of the 4K v3 masters looped with a visible pop. In `saudi-desert-buildout`, the lead tipper turned from an orange
  cab to a white one at the loop point. In `uae-skyline-dusk`, a white SUV became a dark saloon. The cause: a conveyor or
  `mover()` loop puts instance k at t=1 where instance k+1 stood at t=0. Any per-k palette, or an Object Info
  "Random" paint, therefore changes a vehicle's colour or model at the seam. Fix: one model and one paint per lane. Vary
  colour between lanes or sets, never within a loop. Shipped in broll3d PRs #345 (one truck livery) and #346 (fixed paint
  per car model).
- The whole-frame seam mean diff missed both pops (4.0 vs 4.06/3.84; 3.27 vs 3.13/3.15). The quality gate for any clip
  with moving vehicles is now a zoomed crop of the traffic across frames 298, 299, 0 and 1, checked by eye, plus the
  crop's pair diffs: the seam pair must match its neighbours.

## W51 draft x10: cards, filler and Shorts (2026-12-14)
- **A wrong figure was on screen.** The «6 تريليون» card fired mid-sentence, after «مجموعها [Pause]». Its time snapped
  forward to the next sentence's start, where the next shot begins, so the card had no length and was dropped. The voice
  said 6 trillion over the 5 trillion card. The «100 staff» card came about 3 s late the same way. A marker inside a
  sentence now keeps its own word time (`visuals.mid_sentence`, test `test_a_card_in_mid_sentence_is_not_snapped_onto_the_next_sentence`).
- **The count-up replayed.** A 10 s number card was cut in two by `max_visual_seconds` 9, and the second part counted
  3 → 2 → 3. Cards and photos are never cut now (test `test_a_long_card_or_photo_is_never_cut_into_parts`).
- **Arabic figures read backwards.** «5 تريليون دولار» showed as «تريليون دولار 5». An Arabic figure is now laid out right to left
  (`number_html`, test `test_an_arabic_figure_that_starts_with_a_digit_reads_right_to_left`).
- **About 50 s of empty backdrop, and the draft report named none of it.** Most of it came from stock searches that
  named a place («Gulf office», «Abu Dhabi skyline»). The place rule rejects every clip that does not show that place.
  Places go to our library clips (named by key), and other searches stay generic. A library clip is used once, so a long
  line under it gets a second marker rather than a split that falls back. The draft report now lists every fallback
  (`shot_gate.fallbacks_md`, `fallbacks.md` in the edit comment).
- **Shorts opened on hand-over lines** («طيب، والخبر التاني؟», «وهلّأ نروح للاستثمارات»), inside the section dissolve. A Short
  now starts on the story's own first sentence (`shorts.is_hand_over`).
- **Re-render follow-up (same day).** The 6 trillion card was still lost. The word clock ran a few words late, and the
  next shot snapped back onto the card. Now a mid-sentence card is found where its own words are heard in the captions,
  and no shot may snap back onto the shot before it (test `test_a_mid_sentence_card_is_found_by_its_words_when_the_clock_drifts`).
  The new fallback list then showed two more causes:
  - NEVER bans «rocket», «launch», «microphone» and «orbit» in a stock search, so check new searches against it.
  - A failed search's fallback took a library clip that a later shot named by key. Clips named by key are now kept for
    their shot (`named_clips`).
- **Third draft (same day).** Two more causes:
  - **Library shots cut in two:** the second part found no unused clip of that key, so it fell to a stock search. That
    put the Golden Gate under a Saudi line again, coins under a ChatGPT line, and an empty network at 3:00. The second
    part now continues the same library clip from where the first part stopped (`stock_clip(offset=)`), and an older
    stock pick cached or kept for it is not reused.
  - **Audio peak:** the mix was normalised to −1.5 dBTP, but the AAC encode overshot to +0.2 dBFS in one spot. A
    limiter at −2.05 dBFS now follows loudnorm (`audio.PEAK_CEILING_DB`, test
    `test_normalised_audio_keeps_headroom_for_the_encoder`).
- **Fourth draft (same day).** A stock clip the last render "kept" for a search was taken before the library clip
  that the search named by key. That brought the Golden Gate (and falling coins) back. Now a library clip named by key
  always wins over a kept or cached stock pick. Only a pin the founder set by hand beats it (`library_wins`).

## 2026-12-15: Shorts covers become footage covers
- **The drawn covers said nothing about the story.** A gold star on light rays sat on every breaking Short. The founder
  picked option A: a frame of the Short's own b-roll fills the cover, the company in gold above a one- or two-line
  headline, all inside the centre square. It is the default for `-brk-` Shorts. `cover_shot` in shorts.yaml picks the
  clip (else the first in visuals.yaml) and `cover_at` the second. With no footage the drawn cover returns
  (`short_cover.cover_footage`, tests in `tests/test_short_cover.py`).
- **A photo cover's PNG can pass YouTube's 2 MB limit** (Copilot, 2.08 MB). `set_short_cover` now sends the JPEG copy
  beside it instead (`test_an_oversize_png_cover_is_sent_as_its_jpeg_copy`).

## Five new B-roll clips from the W51 gaps (2026-12-15/16)
- **Clips added:** voice-ai-core, release-hold-gate, team-workshop, agent-training-room and share-order-book are on
  broll-v3 and in `config/clip_library.yaml`. They cover the W51 lines that fell to filler: AI voices, a paused model
  release, Gulf teams, talent training and share allocations. Name them by key in `[Visual: stock <key>]`.
- **People stay silhouettes.** In look-dev every scene with people first came out as clay mannequins: smooth bald
  heads, thin necks, a figure in a thobe like a statue. What fixed it:
  - light linking so the room lights miss the people, who are lit only by screens, windows and a rim;
  - strand-like hair and real cloth folds;
  - shallow depth of field;
  - dropping any figure that still reads as a sculpture.

  Review people at 100% zoom before landing a scene.
- **Two records at once collide.** Two render runs that finish close together both write `broll/catalog.yaml` and
  `config/clip_library.yaml`. The second run's "Save the catalogue" step fails with a merge conflict, although its
  master is on the release. The next run records the whole release again and heals it. To fix it by hand, run
  `python scripts/broll_publish.py --from-release v3` and commit.
- **A runner chunk shifts the grain.** A seam diff about twice its neighbours, spread evenly over the whole frame
  (static walls included), is the denoise grain of a chunk rendered on another runner. It is invisible. A real pop is
  local: zoom on what moves.
- **Render time varies about 2x by runner CPU.** For example, 71 s vs 139 s per 1440p frame for the same scene. The
  slowest chunk sets when the master lands. The 300-minute job limit was never at risk.
- **Refinement in one targeted pass works.** The founder asked for one on share-order-book. A written list (light and
  fill the empty side; bars filled by gold streams, not a chart; a real LED pixel grid; dressed desks) fixed it in one
  round. The new master replaced v1 under the same asset name, so the library key and link did not change.

## 2026-12-16: packaging is checked by code, not only by the prompt
- Titles and thumbnails (both editions) now go through `python -m pipeline.publish.packaging_check <week folder>` (one story per title, MSA and Arabic-only words with Western digits, the question on A, B present, 1920x1080 with a picture behind the words, no sensitive bait, launch verbs as CONSIDER, YouTube's length limits); weekly.yml prints it on assemble and publish and posts it on the review issue. Warning only until the founder decides it blocks.

## Arabic captions showed their closing bracket or quote at the front (2026-12-16, W51 draft)
- **Cause:** libass lays a line out left to right unless the style says otherwise, so in 24 of W51's 258 captions «(Claude)»
  or a closing «»» at the end of the line jumped to its start. The caption style never set a direction, so earlier
  Arabic episodes and Shorts with burned-in captions are likely to have it too.
- **Fix:** `TEXT_DIRECTION` (`Encoding=-1`, direction read from the text) in every burned-in style (`pipeline/post/subtitles.py`,
  `shorts.py`); `pieces.VERSION` 2, so pieces kept with the old captions are encoded again. Enforced by
  `tests/test_caption_direction.py`, which draws real captions where ffmpeg has libass.
- **A short quoted phrase never breaks** across two lines of a title card (`keep_quotes_whole`).
- **An on-screen label goes before the sentence it belongs to.** Placed after it, the label stays up over the next subject.
- **A green render does not refresh the preview.** Without `chain`, `preview-media` keeps the previous draft: take the video
  from the run's own artifact.

## 2026-12-16: the x10 review becomes automatic at every stage
- **A checklist a session must remember is not a check.** The x10 pass (docs/X10_REVIEW.md) was a manual run on a
  rendered draft, and nothing stopped a final when it was skipped. The founder: "I need the X10 review to be automatic
  at every stage". It now runs in weekly.yml after the script (and score/polish), after every draft or preview render,
  and after the 4K final, for both editions (`pipeline/review/x10.py`, tests in `tests/test_x10.py`). Each stage writes
  `x10_<stage>.md`, a ranked fix list with every item **fix now** or **pipeline change**, to the log, the run summary
  and the review issue.
- **Code first, a model only for judgement.** Picture, sound and words are measured in code (ffmpeg once for the sound,
  once for a frame every 2.5 s, numpy for the rest). The script stage makes one structure read on the aux model and is
  handed the critic's, council's and rules check's findings so it adds what they missed instead of repeating them.
  The draft stage's only call sorts Whisper's name differences. The final stage calls no model.
- **Only clear-cut faults gate.** The final gate holds the chain to publish for loudness more than 2 LU off, a true peak
  above −1 dBTP, 4 s of dead air, 5 s of black, an unreadable file, filler shots and the visual check's code flags;
  `reviewed/<week>/x10_ok.txt` with a reason lets it pass. It fails after the artifact upload, so a held 4K render is
  kept, and phase publish reads the same verdict (a Mac render is checked there). A crashed review never holds.
- **The joins were invisible.** Nothing recorded where one voice chunk ends and the next begins, so a level jump or a
  swallowed breath at a join could only be found by ear. `voicefirst.assemble` now writes `voice_joins.json`.


## 2026-12-16: Arabic models blind test (Jais, Falcon, Claude)
- **Result:** Claude 16 of 28 judged lines, Jais 3 7B 8, Jais Chat 4 (of 9 four-way lines, against Claude's 5),
  Falcon 0. Claude stays the writer; Falcon is out; Jais's wins became wording lessons in
  `config/lessons_editorial.md`. Full record: `experiments/arabic_models/2026-12-16/RESULTS.md`.
- **Thinking models spend the answer budget on thinking.** Jais 3 returned empty answers twice: the server's reasoning
  switch did not stop it, and its tags are its own (`<ifm|think>`). It answers once the reply is started past an
  empty thinking block and the raw text is read (`--reasoning-format none`). Claude, at `max_tokens` 600, left five
  lines blank or cut off mid-word; the founder had judged three of them before it was seen. Give a thinking model room
  (4,000), and flag `stop_reason == "max_tokens"` and empty answers instead of passing them on.
- **Check every writer's answers before the page goes out.** A blank or cut-off option loses by default and skews the
  tally. Count empty and unfinished answers per writer first.
- **Save each answer as it comes.** A CPU run hit the 2-hour limit with every answer held in memory and lost all 16;
  the script now writes after each line and prints each answer to the log.
- **Gated models need the terms accepted and a token.** Jais 2 (8B, 70B) downloads only after the founder accepts its
  terms on Hugging Face and adds `HF_TOKEN`; a refused download is now a clear error, not a 139-byte "model".
- **Model output can carry broken characters** (U+FFFD in one Falcon line); strip or mark them before publishing.

## 2026-12-16: the first minute is measured
- **No check measured whether viewers stay.** 25 checks guard correctness and polish; the channel's average view was
  about a minute (66 s on 16 Dec). The retention curve was already fetched, but only for the two newest episodes and
  only as a line in the weekly report. Every channel read now writes `data/dashboard/first_minute.csv` and
  `first_minute.md` (`pipeline/publish/first_minute.py`): the share still watching at 0:15, 0:30 and 1:00 for each
  recent episode, both editions, and the share left when the first story starts (the first chapter after 0:00). The
  script writer reads the page (`scripting.first_minute_feedback`).
- **Small numbers stay labelled.** An episode under 30 views is listed but kept out of the summary, and no pattern is
  stated under three readable episodes.

## 2026-12-17: S2 ep 6 drafts (a legal topic with almost no stock footage)
- **A third of the first draft was a plain backdrop.** 73 of about 210 shots (Arabic) had no stock result: the
  director had asked Pixabay for scenes it does not hold ("inspector reviewing files at a desk", "officials reviewing
  draft amendments", Gulf city views). For a legal or policy episode, write the shot list from what exists: the clip
  library by exact key (`config/clip_library.yaml`, each once an episode), then cards (title, list, number,
  `gulfmap`), and stock only for subjects Pixabay plainly has. 70 shots were replaced that way.
- **Run the whole shot check, not part of it.** A local check with `shot_gate.search_faults` passed a script that
  `shot_gate.faults(script, cfg)` refused in the render (a card carrying 14 to 16 s of narration; a card holds 11).
  Use `faults`, the function the render uses.
- **A photo search by name can return a namesake.** `photo Daniel Patterson` (the QFC commissioner) took a Commons
  picture of a 19th-century US Navy officer's gravestone. For a living official who is not a public figure, use a
  name card; the x10 draft stage caught this one.
- **A dark clip reads as black.** The orbit-at-night library clip was reported as 8 s of black picture, which the
  final gate would hold. On a light theme, give such a line a card or a brighter clip.
- **Transcript flags on Arabic names are not proof.** "SDAIA" heard as "Sadoi" and "Abu Dhabi" as "a Boudebi" came
  from Whisper, on names the English voice says the Arabic way on purpose. Send the founder a clip of the moments;
  change a pronunciation only on their ear. "Said twice in a row" also fires when the script ends one sentence and
  starts the next with the same words.
- **Voice chunks are levelled before they are joined** (`voicefirst.level_gains`, `video.voicefirst.level_chunks`):
  each chunk is brought to the chunks' median loudness, at most 8 dB, never past -1.5 dBTP. The joins had jumped
  4 to 5 dB, which the master's loudnorm does not even out.

## 2026-12-17: one TikTok Short posted four times (the open H3 from the 12 Dec review)
- **What happened.** `2026-12-15-brk-ai-encryption-weaknesses-en#1` ("Anthropic Finds Encryption Flaws") went out on
  TikTok at 13:29, 14:26, 15:26 and 16:26 UTC on 17 Dec (17:29-20:26 Gulf). The founder found four identical tiles on
  the profile. The three later copies were deleted on 17 Dec, keeping the 14:26 UTC one (most likes); the queue
  record now points at it (`7720280213258587444`, attempts 4, with a note).
- **Cause, from the runs.** The `social` runs 50064089091, 50075493728 and 50088231865 were each cancelled at the
  job's 15-minute `timeout-minutes`. In each one `Buffer.post` had created the TikTok post, then sat in its status
  loop, which waits up to `wait_s=900` (15 minutes) for Buffer to say `sent`. The loop's budget equals the job's,
  so with setup time it can never end inside the job. The run was killed, the Python process was terminated as an
  orphan after the save step, `post_due` never recorded anything (the record is written only when `Buffer.post`
  returns or raises), and `save_queue.sh` found no change to commit. Each next hourly run saw `queued` and posted
  again. The fourth run (50100787893) got `sent` within a minute and recorded the post with `attempts: 1`, which
  hid the three earlier attempts.
- **Why the earlier fixes did not catch it.** The 12 Dec `finally` save (H2) only helps when Python unwinds; a job
  timeout kills it. The attempt counter lives in memory, so `max_attempts` never trips. The 11 Dec settle step only
  finds posts already marked `unconfirmed`, and these were never marked.
- **Fixed 17 Dec, with no step left to a person (founder: nothing posted by hand):**
  1. `post_due` writes the record as `sending` (attempts counted, the route in `via`) and saves the queue to disk
     before every call (`persist`, from `scripts/social.py`); the "Save the queue" step commits it even when the job
     is cancelled. The moment Buffer or TikTok gives the post an id, `social.created()` writes it to the record and
     saves again, before any waiting. `save_queue` writes a temp file and swaps it in, so a kill mid-write leaves
     the old file whole.
  2. `Buffer.post` waits 120 s for `sent` (was 900, the job's whole limit); still sending, it is `unconfirmed`.
  3. The next run never posts a `sending` or `unconfirmed` record (`DONE`). `settle_unconfirmed` asks Buffer by id;
     with no id (killed before Buffer answered) it searches the channel's recent posts for the same text
     (`Buffer.find`); not in Buffer after 45 minutes, it is an ordinary `failed` and the usual retry applies.
     A Buffer post still sending stays `unconfirmed` and is asked again every hour (`social.yml` now runs the job
     for it even when nothing else is due).
  4. Before a TikTok post through Buffer, `Buffer.post(dedupe_days=7)` looks for a post with the same text: sent,
     it is recorded and not sent again; still sending, it is `unconfirmed`.
  5. Tests: `tests/test_social_inflight.py` (a killed run leaves the Buffer id on disk; the next run settles it and
     posts nothing; the text search; the dedupe; no poster's wait can outlast the job).
- **Still a person's call:** a run killed mid-post on a route that is not Buffer (YouTube, Instagram and Facebook on
  their own apps, TikTok's own app) is left `unconfirmed`, as before. TikTok goes through Buffer.

## 2026-12-18: the director refused its own correct first answer under `face_mode: openers`
- **What happened (17 Dec, phase `direct`, series 1 explainers):** in 9 of 13 runs the log read `Director attempt 1
  refused: the presenter's face is full-frame for 2% of the runtime; the standard asks for 10%–20%`, then
  `Director: N shots (attempt 2)`. Each run paid for two calls of about 40,000 output tokens ($0.53 to $0.97). One
  run (S1 ep 7 English) spent $0.44 on the refused attempt and was stopped by the daily budget before the second.
- **Why:** `_screen_time` in `pipeline/scripting/director.py` applied the 10% floor of `visuals.face_share` in every
  face mode. `lint()` in `pipeline/post/visuals.py` already dropped the floor for `minimal` and `openers`; the
  director's own check did not, so two checks of one standard disagreed.
- **Now enforced by:** `_screen_time` drops the floor for `minimal` and `openers` and keeps the upper bound.
  `tests/test_visual_edit.py::test_openers_face_mode_accepts_a_face_only_at_the_open_and_sign_off` pins one call
  under `openers` and `minimal`, two under `normal`, and two when the face share is too high.
- **Lesson:** a rule checked in two places needs both to read the same setting; a retry that costs a full
  generation should be counted in the logs before it is trusted.

## 2026-12-18: one miscopied word refused the director's whole answer

- **What happened (18 Dec, phase `direct`, series 1 Arabic):** 3 of 6 Arabic runs refused attempt 1 with
  `spoken words changed`, each for a single word: `آي` came back as `آي{AGBI}` (ep 2), `المرات` as `المرضات`
  (ep 3), `حكومية` as `حكومي` (ep 5). Ep 5's second answer put a Latin comma after `2027` for the Arabic one, so
  both were refused and the run ended green on the rule-based shots with nothing kept. Each second call cost
  about $0.30 to $0.40. The six English runs had no slip.
- **Why:** the director retypes the whole script (about 2,500 words) to add its markers, and the check refuses the
  answer for any difference. The check was right; asking for 50,000 tokens again to fix one word was not.
- **Now enforced by:** `_restore_words` in `pipeline/scripting/director.py` puts back up to `MAX_SLIPS` (5) words
  swapped one for one, logs each, and leaves anything larger (a word added or dropped, more than five) to be
  refused as before. When both answers are refused, the run carries a GitHub warning saying the shots are the
  rule-based ones. `tests/test_visual_edit.py::test_a_few_miscopied_words_are_put_back_and_accepted_on_the_first_answer`
  pins the four real slips at one call and the rewrite cases at two.
- **Lesson:** when a model must copy a long text, repair what can be proved against the original instead of
  paying for the whole copy again; and a fallback that changes the result must show on a green run.

## 2026-12-18: the Arabic video showed an English title that read like the English edition's

- **What happened:** S2 ep 4 Arabic (`yHl2aeQ2C6Y`) showed "What Is Sovereign AI? Why the Gulf Wants Its Own" and
  an English description to a signed-out English browser, on both `hl=en` and `hl=ar`. The video's own title is
  Arabic (YouTube's oEmbed returns it). The English edition (`pNq31I-gyOw`) carries nearly the same English title.
- **Why:** an Arabic episode is uploaded with an English translation of its title and description
  (`publish.localizations`), and YouTube picks the translation by the viewer's own language, not by `hl`. The
  translation's title did not say the video is spoken in Arabic.
- **Now enforced by:** `mark_arabic` in `pipeline/publish/description.py` ends an Arabic episode's English title
  with `(Arabic)`. `scripts/youtube_mark_arabic.py` (workflow `youtube-mark-arabic`, preview or apply) does the
  same for a video uploaded before and changes nothing else.
  `tests/test_packaging.py::test_an_arabic_episodes_english_title_says_arabic` pins both.
- **Lesson:** a translated title is seen by viewers who cannot tell which language the video is spoken in; say it
  in the title. `hl=` on a watch link does not show what an Arabic viewer sees.

## 2026-12-19: W51's final, the founder could not always hear where one story ended and the next began
- **What happened:** stories opened with soft bridges («وهلّأ نروح للاستثمارات», «هلّأ نروح عالوكلاء») under a
  source card or footage, so a change of story sounded like the next sentence. Small wording slips in the same
  render changed the meaning («بتوقع معه» heard as "sign", «الموديلات السيادي»).
- **Fix:** every story in W51 (both editions) now opens with a numbered spoken line and a numbered title card
  («الخبر 3 من 7: …» / "Story 3 of 7: …"); the radar counts its three items.
- **Now enforced by:** the rule in `config/lessons_editorial.md` (Story handovers), which the writer, the reviewer
  and the critic read on every run. Not yet checked by code: a shot-list check that each `[Section]` opens with a
  numbered title card is still to build.
- **Lesson:** a handover has to be said and shown, not implied.

## 2026-12-20: cards on one background read as one long card, and nothing said so

- **What happened:** the 18 Dec Anthropic breaking episode (Arabic) opened with 24 s of violet cards. Its plan
  listed three shots (a number, a photo, a photo); both photos had fallen back to name cards, so the viewer saw
  one plate with the words changing. Measured with a cut detector on 7 finished edits (73 minutes): 53 stretches
  over 12 s with no change of background, 45% of the runtime of six of them, the longest 58 s (S2 ep 6 English).
  42 of the 53 were in no report.
- **Why:** the checks count planned shots. The picture check looked for a frame that stands still; a card whose
  words change is not still. The plan's "N digital shots in a row" gives no seconds and no place.
- **Now enforced by:** `same_background` in `pipeline/review/media.py`. The x10 draft and final reviews report
  "One background for about N s: K shots change only what is written on it", from the frames they already sample
  (no new dependency). The presenter on camera, the sting and the end card are left out; the opening is counted.
  On the same 7 edits it finds 64 of the detector's 66 stretches and 8 more of 10 to 12 s. It is a report, not a
  gate. `tests/test_x10.py::test_cards_on_one_background_are_said_as_one_long_stretch` pins it.
- **Lesson:** check what the viewer sees on the rendered file, not what the plan says was placed; a fallback that
  turns a picture into a card changes the picture count without changing the shot count.

## 2026-12-20: three cards in a row read as one long card, and the plan was full of them

- **What happened:** of the time 6 finished edits spent on one unchanged background, 59% (33 of 53 stretches,
  672 s) was planned that way: the script asked for card after card and no picture. W50's script has 47 title
  cards against 42 stock shots, with three title cards in a row over 25 s. Counted on the 52 directed scripts in
  `reviewed/`: 48 hold a run of three or more source, number, title or list cards, 684 runs in all, the longest 31
  (GITEX wrap, English), 26 (S1 ep 6) and 16 (W51).
- **Why:** the standard said a concept gets a title card and set no limit on cards in a row. The director's one
  round of feedback was about the face share only, and the shot list counted "digital shots in a row", where a card
  and an animation are the same thing. The house animation that takes over from a long card sits on the card's
  ground, so it does not break the run for the viewer.
- **Now enforced by:** `visuals.max_cards_in_a_row` (2). `config/visual_standard.md` states the rule; the director's
  first answer goes back once when it holds a longer run (`_card_runs`, beside the face-share feedback); what is
  left is flagged in the shot list ("N cards in a row from Ns", `card_runs` in `pipeline/post/visuals.py`).
  `tests/test_visual_edit.py::test_a_third_card_in_a_row_is_sent_back_once_and_flagged_in_the_shot_list` pins it.
- **Lesson:** a rule the plan never states cannot be kept by the planner; and count what the viewer sees (cards
  on one plate), not the kinds the plan names.

## 2026-12-21: the series is introduced at the start of every evergreen episode
- **What happened:** reviewing S2E5 and S2E6, the founder asked for a segment after the welcome saying what the series
  is, what was already covered, and that links to each earlier episode and to the weekly news are below. This replaces
  the 17 December rule that named the series only at the sign-off. He also ruled out stating how many episodes the
  series has.
- **Now enforced by:** the rule in `config/lessons_editorial.md` (Evergreen series). The description lists the earlier
  episodes and the weekly link from `publish.series.<SERIES>.released` (`earlier_lines`, pinned by
  `tests/test_packaging.py::test_a_series_episode_lists_the_earlier_ones_and_the_weekly_link`).
- **Not yet done:** the description still says "episode N of 7"; the weekly link is the channel page until the weekly
  playlist's own link is set (`publish.weekly_url_ar` / `weekly_url_en`); the evergreen scripts not yet voiced have no
  segment.
- **Lesson (stock footage):** `stock-diag` says a search is usable when clips pass the metadata rules, but the render
  drops clips again after download (green screen). A search with fewer than about five passing clips can still end
  as a blank shot; prefer a library clip, or a search with many candidates.

## 2026-12-21: a search found nothing while we owned the clip, under another word

- **What happened:** «microchip close-up under light» (S2 ep 2, S1 ep 1 and 3) and «semiconductor wafer in a
  cleanroom» (S2 ep 2) found no stock and were replaced by hand, the first with a list card. The library held a chip
  macro, a glide over a chip surface and a wafer clip. In all, 73 distinct searches were replaced between 12 and 17
  December; the library answers 24 of them on topic.
- **Why:** `library_pick` wants two shared subject words (one shared word once put pills under "retail tablet"), and
  the keys say "chip" and "silicon" where the searches say "microchip" and "semiconductor". A search of one subject
  word can never match.
- **Now enforced by:** catalogue field `also` (`broll/catalog.yaml`): the other searches a clip answers.
  `library_pick` takes a clip when every subject word of a listed phrase is in the search and they are at least half
  of the search's own. Three clips list phrases for the chip searches.
  `tests/test_broll_library.py::test_a_search_the_catalogue_lists_under_a_clip_takes_that_clip` pins it. The subjects
  the library does not hold are in `broll/BRIEF-2026-12-batch-4.md`.
- **Lesson:** when a matcher must stay strict, give it a curated list of names rather than loosen it.

## 2026-12-21: fifteen more failed searches had a clip under other words

- **What happened:** all 73 searches that found no stock between 12 and 17 December were mapped against the 72
  library clips. 14 already reached a clip. 15 more had a clear fit whose key uses other words ("government employees
  in a training workshop" is the trainees at laptops). 11 are near fits, 2 name a Gulf city, 31 have no clip.
- **Why:** the same cause as the entry above: the key describes the picture, the search describes the script line.
- **Now enforced by:** `also` phrases on seven clips (`agent-training-room`, `team-workshop`, `regulation-chamber`,
  `data-centre-hall`, `sovereign-data-vault`, `heygen-mobile-network-towers-over-city`, `voice-ai-core`), pinned by
  `tests/test_broll_library.py::test_the_fifteen_failed_searches_with_a_clear_fit_reach_the_clips_we_already_own`.
  The near fits were left out on purpose: the clip shows something close but not the same.
- **Lesson:** map every failed search against what is owned before briefing a new clip. A listed phrase must cover
  at least half of the search's subject words, so a two-word phrase does not reach a five-word search.

## 2026-12-21: two 4K masters were cancelled at 150 minutes, and the recording step recorded nothing

- **What happened (broll-render run 50783001826, four new clips):** `phone-assistant-chat` and `code-monitors-audit`
  rendered in 15 and 27 minutes. `search-field-typing` and `phone-basket-courier` were still drawing at the job's
  150-minute limit and were cancelled. The `record` job then failed with «chip-export-gate: the catalogue already
  has a blender clip of that name», so the two finished masters sat on the release and none of the four reached
  the catalogue.
- **Why:** (1) both slow pages set `ctx.filter = blur(...)` on each soft sheet, so every shape was filtered across
  the whole 4K canvas: 13.9 s and 9.5 s a 4K frame, against 1.8 s for the fastest clip. The 480x270 preview does
  not show that cost. (2) `--from-release v2` stopped at the first code master whose entry Blender has replaced;
  the workflow had not run since those replacements (13 Dec).
- **Now enforced by:** both clips draw their soft layers into a quarter-size canvas and blur each layer once
  (13.9 s → 2.3 s, 9.5 s → 3.4 s a 4K frame; SSIM 0.998 against the old drawing; loop scores 0.00).
  `broll_publish.superseded` makes both recording paths leave such a master alone and carry on;
  `tests/test_broll_blender.py::test_a_code_master_blender_has_replaced_does_not_stop_the_recording` pins it.
- **Lesson:** time one frame at 4K before starting a master; a preview's speed says nothing about a blur's cost.
  A step that runs rarely needs a test with the catalogue as it is now, not as it was when the step was written.

## 2026-12-21: eight clips were drawn in code after the founder had already rejected code-drawn clips

- **What happened:** four screen clips were made as `broll/<slug>/clip.html`, merged, rendered at 4K and recorded
  in the catalogue; four legal-paper clips followed in the same style. The founder on seeing them: "these look
  primitive, and I don't like the purple, it looks like AI slop". The screen clips were withdrawn from the catalogue
  and their sources removed the same day (no reviewed script would have picked them); the legal clips never merged.
- **Why:** the brief and the work followed `broll/README.md` (code clips, violet grounds) and never read
  `broll3d/README.md`, whose first lines say the founder rejected the code-drawn clips on 12 December ("I need them
  to be production level") and that Blender is the route since. Each clip was reported as "flatter than the best
  library clips" and shipped anyway.
- **Now enforced by:** `broll/BRIEF-2026-12-batch-4.md` says the batch is to be made in Blender. The four masters
  stay on the `broll-v2` release, unlisted: with no `broll/<slug>/` folder the recording step does not pick them up.
- **Lesson:** before making an asset, read every README of the library it joins, and find the newest decision on
  how such assets are made. "Flatter than the standard" is a reason to stop and show one, not a caveat on eight.

## 2026-12-22: a rendered screen read as "AI slop" until its text looked like type

- **What happened:** the Blender look tests for the phone chat and the code monitors were rejected twice, the
  second time after every listed weak spot had been fixed ("no it looks ai slop"). The founder passed a third
  version of the code clip (`broll3d/code-line-flagged/`) that is a different picture.
- **Why:** the screens showed fat coloured pill bars standing in for text, and the shots were whole-device views
  (three monitors in a dark room, a phone seen from above). Better light and props did not change that. The
  contract clip he had approved draws its "type" as glyph-sized cells and is a low, close shot with one sharp detail.
- **Now enforced by:** nothing in code. `broll/BRIEF-2026-12-batch-4.md` records it for the screen clips still to make.
- **Lesson:** when a look is rejected, compare it with the look that was approved before fixing a list of weak
  spots. For anything with text on it: marks the size of letters, in words and lines, never bars.


## 2026-12-22: B thumbnails had overlapping and clipped words

- **What happened:** the founder found the W50 B "Approve" pill sitting on the headline, and the W51 B thumbnails
  "very plain". The first rebuild clipped "UNCERTAIN" at the frame edge and wrapped "ORDERS FOR YOU" to three lines.
- **Why:** headline sizes were fixed numbers chosen by eye, and the text boxes were narrower than the words.
  Nobody checked the thumbnails at full size after rendering.
- **Now enforced by:** `pipeline/post/thumb_layout.py` measures every thumbnail phase post renders (words over words,
  words on the face, words cut by the frame or their box) into `thumbnail_layout.json`; the packaging check turns it
  into FAIL lines, and its `--look` pass (on in `weekly.yml`) has the aux model read every thumbnail image, hand-made
  ones included. The approved versions (commit 446f3076) shrink each headline until its longest line fits its box.
- **Lesson:** fit text to its box when rendering. Never trust a fixed font size. Look at every thumbnail at full size
  before sending it. A B variant needs a different angle from A, not just a different layout, plus the presenter's face.

## 2026-12-22: the social queue held fresh news behind week-old twins, and TikTok's test got no posts

- **What happened:** from 19 to 22 Dec no Short went to TikTok. Seven clips were waiting behind the queue-wide
  one-clip-per-20-h rule, oldest first. That put the Arabic twins of 12-13 Dec stories ahead of 22 Dec news, and
  none of the waiting clips passed TikTok's security/money filter for its tests.
- **Why:** `min_gap_hours: 20` applies across the whole queue, and breaking clips go out by due time, so a backlog
  ages. The Arabic money words had «أسهم» but not «سهم», so «السهم يهبط» (Oracle) was not seen as money.
- **Now enforced by:** `social.topic_words.money` includes سهم. The three stale Arabic clips were retired by hand
  (founder 2026-12-22). Nothing in code stops a backlog from aging; putting the newest news first is an open decision.
- **Lesson:** when a platform test goes quiet, check the queue's backlog and the topic word lists before blaming
  the platform. Test each topic word against the Arabic title as written: the singular, and the form with «ال».

## 2026-12-22, S2E3 English draft: a named library clip that never reached its shot
- The campus shot (17:06) was given our campus clip by its exact key and still rendered blank. An earlier loose search
  («desert construction site aerial») had already taken it: named clips were held back only from the last-resort
  fallback, not from the first library pick.
- **Now enforced by:** `unreserved` in `pipeline/post/visual_assets.py`, used by both picks and the stock prefetch
  (test: `test_a_loose_search_leaves_a_named_clip_for_the_shot_that_named_it`).

## 2026-12-23: recording a finished clip turned a test on main red

- **What happened:** the passport clip's master was recorded in the catalogue by the `broll-blender` workflow, and
  `tests/test_broll_library.py` failed on main: it still expected «passport and identity card close-up» to find nothing.
- **Why:** the test pinned a missing subject that was already on the list of clips to make. The workflow saves the
  catalogue straight to main, so no pull request check ran on it.
- **Now enforced by:** nothing new. The test now names a subject we do not plan to make (an embassy entrance).
- **Lesson:** when a clip is about to be made, look for tests that expect its search to find nothing, and change them
  in the clip's own pull request.

## 2026-12-23: a finished clip was left out of the library because its run had waited in a queue

- **What happened:** the consent form's master rendered and was published, then the `broll-blender` run failed at its
  last step («push_main: main was not updated after 3 tries»). The clip was missing from the catalogue until the next
  clip's run recorded both.
- **Why:** the workflow renders one run at a time. This run was queued before the phone clip's entry reached main, and
  a checkout without a `ref` takes the commit the run was queued on. It added its entry to the old catalogue at the
  same place in the file, so every rebase conflicted.
- **Now enforced by:** the `record` job checks out `main`;
  `tests/test_broll_blender.py::test_the_recording_starts_from_main_as_it_is_now` pins it.
- **Lesson:** a job that writes to main after a long wait must start from main as it is then.

## 2026-12-23, the vowelled reading scripts never reached the voice

- The voice text comes from `script.md`, and `speakable` strips vowel marks, so no Arabic episode had been voiced with
  its vowels. A week's `speech.yaml` can now say `vowels: true`: `eleven_tts.vowelled` puts the marks of
  `reviewed/<week>/reading_script.txt` on the same words. Entries in `config/pronunciation_eleven.yaml` and Latin names
  still win. The run stops, with nothing spent, when the two texts do not say the same words.
- Vowel marks are billed as characters: about 26,000 to 29,000 per episode, against 18,000 to 20,000 without.

## 2026-12-23: a photo search put a stranger under a named person

- **What happened:** the Arabic Short about Google's Gemini testers showed a black-and-white press photo of two men, one
  with a rifle, for five seconds under the name «Melvin Johnson, Gemini post-training lead». The founder had not
  posted it yet. The English version, built from the same tag, found no photo and showed a name card.
- **Why:** a `photo` tag takes the first reusable Wikimedia Commons result for the name; only heads of state and
  royals need a hand-checked pin. The visual check flagged the shot but does not block an edit.
- **Now enforced by:** `needs_pin` (`pipeline/post/photos.py`): every person is shown only from a hand-checked file
  (`config/photo_pins.yaml`, or an exact `File:`/`Local:` photo in the script), otherwise a name card, and nothing is
  searched (founder, the same day). `tests/test_photo_fallback.py` draws this case in both languages.
- **Lesson:** a name match is not an identity check. A private person's name is shared by many others.

## 2026-12-23: Arabic captions showed 100,000 as 000,100

- **What happened:** two captions of the Arabic Gemini testers Short read «000,100». The spoken line, the number card
  and the caption file were right; only the burned-in captions were wrong. Times («8:55») and «24/7» flipped too.
- **Why:** `isolate_latin` kept names and decimals together inside an Arabic line, but not a figure with a comma, a
  colon or a slash: its two halves became separate items, which a right-to-left line lays out in reverse. No check
  reads the captions as drawn.
- **Now enforced by:** `isolate_latin` keeps such a figure whole; `tests/test_caption_direction.py` compares the
  drawn picture. `pieces.VERSION` went up, so an episode's kept pieces are encoded again.
- **Lesson:** look at an Arabic frame with a figure in it, not only at the caption file.
- Founder, on the full S2E6 recording: it shifts between classical Arabic, Ammani and Lebanese. Blind listen
  (`dialect-check.yml`, Gemini, two passes a clip): no marks, voiced by sentence: one dialect in all four stretches
  (consistency 9 to 10). Marks, one request: Ammani (9), heard on the two-minute opening only. Marks, voiced by sentence:
  MSA, Ammani and Lebanese mixed in three of four stretches (3 to 6 on the worst passes). So the fault is full marks
  together with one request per sentence. Mark only the words that were misread (`config/pronunciation_eleven.yaml`).
- The council's readers contradict each other on single words (هَلَّأ, هُون, عَم): take none without the founder's ear.

## 2026-12-23: the visual check took our own office clip for a stranger's chart

- **What happened:** the English Gemini testers Short and the Arabic Xbox Short were held for «chart or figure that is
  not ours»: the dashboard on the screen in `office-ai-work`, a Blender clip of our own library.
- **Why:** the model sees one frame and the word `stock`; nothing told it whose clip it was.
- **Now enforced by:** the edit's note names every shot that shows an active library clip, also one listed in
  `visuals.yaml`; the check passes that on and drops an `invented_chart` flag on such a shot, a remembered one too.
  Every other problem still counts, and so does a chart in stock footage or in a clip from another link
  (`tests/test_visual_check_cost.py`).
- **Lesson:** tell a checker what the code already knows.

## 2026-12-24: two faults in B-roll loops that a still cannot show, or that nobody had looked for

- **What happened:** in `search-field-typing` the older text lost half its brightness in one frame (57); the look-test
  stills were fine. For `wafer-inspection-light`, a test still expected the wafer search to find nothing, which
  would have turned `main` red once the master was recorded, as the passport clip did on 23 December.
- **Lesson:** measure the difference between every pair of neighbouring frames of a motion test, over the whole frame and
  in tiles, and look at any step far above both its neighbours. Before a clip's pull request, search `tests/` for the
  searches it answers: the catalogue changes on `main` after the render, when no pull request is there to fail.

## 2026-12-25: invented letters look like real, badly written ones
- **What happened:** the first stills of `log-lines-monitor` and `processor-tray` carried slanted, invented characters meant
  to be unreadable. They read as mirrored Latin, runes or handwriting, and both clips had to be drawn again.
- **Lesson:** make unreadable text from plain upright strokes and dots, one weight, on straight baselines at one pitch, as in
  `code-line-flagged`. Look at it at 200% before the still is shown.

- **2026-12-25 — HeyGen's audio links die after a week.** The S2 ep 2 4K stopped (403) on two one-sentence lines voiced
  eight days earlier: only lines of several sentences were copied to the week's release. Now every line is
  (`tts.keep_lines`), and a dead link takes the same take from the last render's `narration.wav`
  (`voicefirst._retake`), only when the link and the length match its record.
- **2026-12-24 — a face clip can count wrong on its fingers.** Four fingers on "Three institutions". Check the hands
  against any number said in a face clip; `reviewed/<week>/face_motion.yaml` remakes that clip alone (`faces.motion_notes`).

## 2026-12-25: the ranking cut the Claude Opus 5.6 launch before anyone judged it
- **What happened:** the W52 ranking left out the Claude Opus 5.6 launch (20 outlets), the US chip export bill, OpenAI
  Voyager and Altman's agency proposal. 4,380 items were cut to 20 stories by the score of each story's best headline, which
  rewards keywords; one event (OpenAI's "wedding" agents) held about nine of the 20 places under different headlines, and
  the three places for flagged stories were given out in the same order. The founder noticed.
- **Fix:** `ranking.wide_seats` (16) adds the AI stories most tier A and B outlets carry, whatever their headline scored
  (`pipeline/ranking/cluster.py`). The judge then joins the headlines that are one event. Its reply limit went from 16,000
  to 32,000 tokens, because a cut-off reply drops the week to keyword scores. Tests in `tests/test_ranking.py`.
- **Lesson:** a cut made before judging must keep the widely carried stories, and must not let one event take the list.

## 2026-12-26: three pictures in the W52 Arabic final that the checks passed
- **What happened:** an English headline showed in the Arabic episode, although its translation was in `headlines_ar.yaml`.
  The outlet has no tier, so it may not be credited; the plain card used instead ignored the translation. Two stock clips
  were off topic: a branding whiteboard under "your data and your team", one smiling woman under "hundreds of researchers".
- **Fix:** `visual_assets.uncredited_title` uses the translation. Test in `tests/test_sourcing.py`.
- **Lesson:** look at a frame of every generic stock search ("team collaborating", "people working at computers") in the
  draft, and read any writing in it. The automatic check passed all three.

## 2026-12-26: a Short lost its first words and stopped mid-sentence (Arabic TAMM)
- **Fault:** the Short opened on "…News و Economy Middle East" and ended on the first two words of the next sentence.
- **Cause:** the voice service reports some sentences 0.08 s longer than their recording. Added up over 33 sentences,
  the captions ran 0.96 s behind the voice at that story (1.1 s by the end of the part), and a Short is cut by the
  caption times.
- **Fix:** `eleven_tts.voice_week` places each sentence by its recording's own length
  (`test_a_sentence_starts_where_its_recording_starts_not_where_the_service_said`). Parts voiced before this keep their
  old times until they are joined again.
- **Check before sending a Short:** compare its first and last sentence with their recordings, not only the pictures.

## 2026-12-26: a lamp that switches off inside a Blender loop shifts the grain of the whole picture
- **What happened:** in `fibre-light-pulse` every pixel's grain changed at frames 79 and 229, where a small helper lamp was
  hidden (`hide_render`). More samples made it smaller, not gone. The stills looked fine; the frame-to-frame check found it.
- **Lesson:** never hide a lamp or set it to exactly 0 during the loop. Keep it on at 1e-5 of its power or more.

## 2026-12-26: the W52 Arabic final said 301 instead of 331, and no check noticed
- **What happened:** the founder heard about 25 wrong or unclear words in a final that every check had passed. The x10's
  "heard against the script" measure reads about 0.01 for every Arabic episode (0.98 in English), so it says nothing for
  Arabic. Some of the founder's own corrections also misfired in the audio: «ماخد موافقة» was heard as «ما أخد» (did not take).
- **What worked:** workflow `listen-check` (free, `lang: ar`) on the listen file, read line by line against the script. It
  showed «السعة» as "the hour", «لتصمد» as "to be silent", «عطى المهمة» as "disrupted" and «بدولة واشنطن» as "Washington State".
- **Rule:** after every Arabic `voicelisten`, run `listen-check` and read it before the founder listens. Where a word has a
  sound-alike with another meaning, change the word, not the vowel marks.
- **Still to do:** repair the Arabic heard-against-script measure, so the draft stage reports it by itself.

## 2026-12-26: two weeks of Facebook Reels were seen by one person each
- **Seen:** Meta Insights showed 0-6 views and 1 viewer on every Facebook Reel since 13 Dec (21 Reels). Before, on
  Composio (26 Nov - 12 Dec, 35 Reels), the median was 23 plays and the best 297. The Instagram copies of the same
  Reels, through the same app, kept 10-190 views. Business Support listed no account or Page issues.
- **Cause:** the own Meta app "AI This Week Publisher" (id 1171001005891391) was in Development mode, as
  `docs/SOCIAL.md` told us to keep it. Meta: data an app creates in Development mode, posts included, is seen only by
  people with a role on the app. The route switch on 13 Dec (Composio to `FACEBOOK_PAGE_TOKEN`) moved every Facebook
  Reel and, from 25 Dec, every Story behind that wall.
- **Fix:** the app was switched to Live on 26 Dec (privacy, terms and data-deletion links and a category added
  first). `docs/SOCIAL.md` now says Live. Meta says earlier posts become visible once the app is Live, but they have
  missed their first days of distribution.
- **Check:** the first Reel after 26 Dec 22:00 Gulf time should show more than one viewer within a day. A new
  publishing route is not proven until a post shows viewers outside the team, not only a post id.

## 2026-12-26: the WhatsApp relay could lose an alert
- **What was wrong:** (found in a code review, not from a missed alert) `scripts/mac_alert_relay.py` looked back 10
  minutes only, so an alert was lost when WhatsApp was down for longer, and its phone alarm never rang. It read one
  page of issues and comments. It checked who wrote a comment but not who opened the issue it quotes.
- **Fix:** unsent alerts wait in the state file, the alarm does not depend on WhatsApp, every page is read, and only
  titles by the owner or the bot are quoted (`tests/test_mac_alert_relay.py`).
- **Lesson:** record an alert as handled only when it was delivered. The Mac runs a copy: run
  `scripts/install_mac_alert_relay.sh` after a change here.
- **Later the same day (founder):** the relay sends channel-security alerts only and never writes to the calendar. The
  older entries here about failed-run, health, episode and breaking-Short messages no longer apply.

## 2026-12-26: a Blender screen that breathes made the whole room jump
- **What was wrong:** in `lecture-hall-laptop` the light in the room jumped in one frame, twice a loop. The laptop screens
  brighten and dim by 10%; on AUTO, Cycles starts or stops sampling a mesh as a light when its strength crosses a threshold.
- **Fix:** `material.cycles.emission_sampling` is set to `'FRONT'` on the screens.
- **Lesson:** on every material whose glow changes during the loop, set `emission_sampling` to `'FRONT'` or `'NONE'`, never
  leave it on AUTO. Two jumps exactly half a loop apart point to something that crosses its middle value.

## 2026-12-27: two thirds of the Firecrawl reads were pages it had already read
- **Seen:** the account's log showed 13 of the last 19 good reads were repeats; one WAM article was read 10 times in a
  day. The news watch keeps nothing between runs, so the same two pages took both slots of every run and the other
  missed pages were never tried.
- **Fix:** `firecrawl_fetch` remembers a page for `remember_days` (5). The text lives in the Actions cache only: this repo
  is public, so article text is never committed.
- **Also added (founder 2026-12-27):** Google searches a month in the keyword list
  (`pipeline/publish/search_volume.py`; at most 16 calls a month) and TikTok's public view counts every morning
  (`scripts/tiktok_views.py`, `data/dashboard/tiktok_daily.csv`). All on Firecrawl's free credits; when they run out the
  figures are missing and nothing else stops.
- **Rule:** a fallback with a small budget needs a memory, or its first items use the budget up on every run.

## 2026-12-27: a passer-by's shadow in a Blender clip looked like a flicker
- **What was wrong:** in `shop-counter-tablet` an unseen figure crosses the sun. Its hard shadow edge darkened the small hanging
  tag in one frame (45 of 255 in one step, 18 times its neighbours) and the paper roll in four others.
- **Tried first:** fading the rounded figure by its facing angle. The fade is squeezed into the rim, so the step only fell to 31.
- **Fix:** a flat sheet whose transparency ramps across its width, so the shadow takes about 12 frames to arrive. The largest step
  is then about 18, mostly the tag's own swing.
- **Lesson:** anything unseen that throws a shadow in a clip is a graded sheet, never a solid shape. Check small near objects tile
  by tile: the whole-frame average did not show this.

## 2026-12-28: two small motions in Blender clips were too fast for 30 frames a second
- **What was wrong:** in `steel-shield-test` the shield shook with a cycle of about 6 frames after each hit. The steps
  between frames went large, small, large, and it looked like a stutter. In `pitch-room-panel` the water's ripples had cycles of
  10 and 7 frames, so the window's bright reflection broke into new rings on almost every frame and flickered.
- **Fix:** the shake has a cycle of about 14 frames and a softened start; the ripples have cycles of 33 and 23 frames and are a twelfth of the height.
- **Lesson:** a shake needs about 12 frames or more per cycle and a start that eases in. Ripples under a bright reflection need
  20 or more, and a height of a few hundredths of a millimetre. Look at neighbouring frames of water and glass close up: the
  whole-frame average hid both faults.

## 2026-12-28: English breaking posts on LinkedIn linked the Arabic episode
- **What was wrong:** `scripts/breaking_post.py` writes its own LinkedIn caption and asked for the newest episode without naming a
  language. The Arabic edition is released after the English one, so it was the newest: 12 English posts from 13 to 27 December
  link to it. The shared captions had been fixed on 12 December (`social.py`); this second caller was missed.
- **Fix:** it now passes the Short's language, with a test for both languages (`tests/test_release_status.py`).
- **Lesson:** when a helper gains a language option, search for every caller and change them all in the same pull request.

## 2026-12-28: Monday's Facebook slides repeated a line the news had overtaken
- **What was wrong:** the slides are written from the weekend script, which says Trump will sign the chip bill (true on Thursday).
  On Sunday he said he won't sign it but will let it become law. The figure check passed: it compares with the script, not the news.
- **Fix:** the line was corrected in both editions' `carousel.json` before anything was approved. No automatic check covers this.
- **Lesson:** before the founder approves Monday's posts, search the news for each story on the slides that was still open when the script was written.

## 2026-12-28: wet ground in a Blender clip fizzed, and more samples did not cure it
- **What was wrong:** in `data-centre-exterior-night` the wet asphalt glittered at random between frames. It looked like grain from
  the 16-sample preview, but a crop at the final 2560x1440 and 64 samples fizzed too: a deep, very fine bump under a glossy
  surface seen at a low angle turns every stone into a tiny mirror, smaller than a pixel.
- **Fix:** stone bump 6 mm to 2.2 mm, roughness at least 0.34, standing-water waves a third lower. The leftover change between
  neighbouring frames on the asphalt fell 70 to 85%, and the ground still looks damp.
- **Lesson:** when a preview glitters, render three neighbouring frames of that spot at final size and samples before calling it
  preview grain. Follow the camera's shift when comparing them: real texture moves along, fizz does not.

## 2026-12-28: "Last 7 days" per video fell to about zero every Monday
- **Fault:** the dashboard's per-video "Last 7 days" was the change since the last weekly report. The Monday report moves that
  starting point, so the column's total went from 1,078 to 6 between two runs on Monday 28 Dec.
- **Fix:** `dashboard.views_7_days_ago` keeps one reading a day in `data/dashboard/youtube_views_daily.csv` (14 days, seeded from the
  committed files) and measures every run from the day 7 days back. The weekly report's "This week" uses the same figure.
- **Lesson:** a number labelled with a period is measured over that period on every run, not since the last time a job ran.

## 2026-12-28: far cranes in a Blender clip read as toys
- **What was wrong:** in the first still of `construction-cranes-dusk` the two cranes far behind the hook had plain blocks for
  counterweights and cabs, and streaky clouds. Even out of focus they looked like a model.
- **Fix:** stacked uneven slabs with gaps, a glazed cab with a dim warm interior, softer clouds. It cost no render time.
- **Lesson:** blur hides surface detail, not shape. Build the real outline of anything the viewer knows, however far back it stands.

## 2026-12-28: a frame looked different depending on where its render batch started
- **What was wrong:** `confidential-file-drawer` stored positions only for the frames of the current run plus three either side, to save
  time. Frame 142 rendered alone differed from the same frame rendered from 133 or 140 (0.1 of 255 on average, up to 118 on thin
  edges). The final render works in sections of 15 frames, so neighbouring sections would not have matched exactly.
- **Fix:** positions are stored for the whole loop in every run, as in the other clips. The same frame is now identical either way.
- **Lesson:** before a clip goes to the repository, render one frame alone and compare it with the motion test: anything but zero
  needs a cause, however small it looks.

## 2026-12-28: two backup HeyGen routes still called an API that ended on 31 October
- **What was wrong:** phase `video` (the whole script as one avatar video), phase `import` by HeyGen video ID and `heygen-assets` called
  HeyGen's v1 and v2 endpoints. The weekly voice-first route was already on v3, so nothing showed it. The note beside `face_engine`
  said to remove the line to go back to Avatar IV; from 1 Jan 2027 that would give Avatar 6.
- **Fix:** all three use v3. Phase `video` sends one "studio" video and names its engine (`full_render_engine: avatar_iii`, the cheapest).
  A photo look renders at 1080p, because HeyGen allows 4K only for filmed avatars on Avatar III. `tests/test_heygen_v3.py` fails if
  a retired endpoint comes back. Checked against HeyGen's documentation, not with a paid render.
- **Lesson:** a route nobody uses breaks silently. When a provider announces an end date, search the whole repository for the old
  address, and always name the engine or model: a default can change, and the price with it.

## 2026-12-28: face clips of full episodes are bought in 2K (founder, after a side-by-side test)
- **Test:** the same line, picture and audio on Avatar 6. At 4K size the 2K clip (2542x1440) shows beard hairs, skin and cloth that the
  1080p one (1906x1080) blurs; at normal size they look almost the same. $1.01 for 7.92 s, $0.128 a second, against $0.09 to $0.10.
- **Rule:** `face_resolution: 2k` for full episodes; Shorts (`-brk-`, `-short-`) stay at 1080p. A clip already bought is reused at its own
  size, shared ones included, so the switch buys nothing again (`tests/test_faces_2k.py`).
- **Cost:** about $7 an episode for 54 s of face, and the prepaid wallet must hold that plus 25% before any clip is started.

## 2026-12-28: the episode tracker never showed W52 as public
- **Fault:** `dashboard.episode_steps` read the first release record of the week. W52 had two replaced uploads and a held one before
  the one that went out, so "Public" stayed waiting, and "Script approved" stayed next because the approval came by chat.
- **Fix:** replaced and deleted uploads are ignored, a public one wins, and a step before a completed one counts as done.
- **Lesson:** where a file keeps every attempt, pick the record by its state, never by its place in the list.

## 2026-12-28: face clips can be paid from the HeyGen plan's unused credits, with a yes each time
- **What was wrong:** the Pro plan's 1,000 credits a month sat almost unused while every face clip came out of the prepaid API wallet,
  which had fallen to $4.91, too little for one episode. The API key cannot spend plan credits; the connector in a Claude session can.
- **Fix:** a render started with approved credits (`face_credits`) orders its clips on the branch `face-orders`, the Claude session
  makes them, and the render picks them up (`pipeline/video/face_orders.py`, `docs/FACE_ORDERS.md`).
- **Founder:** "I want to be asked for now". A scheduled task that spent credits by itself was built, tested and not switched on.
- **Lesson:** before topping up a balance, check whether something already paid for each month covers the same work. And offer a
  spend that repeats as ask-first; automatic is the founder's choice to make, not the default.

## 2026-12-28: a turning fan sets off the jump check, and that is not a fault
- **What happened:** the motion check of `data-centre-cooling-fans` flagged 91 jumps in small areas, far more than any clip before it.
- **Why:** each blade crosses the same spot every sixth frame. The flags came at exactly that rhythm and only on the fans.
- **Lesson:** for turning parts, look at the spacing of the flagged frames first. Then measure the still parts separately (here at most
  1.6 of 255, fins included) and follow one blade over six frames to see that it turns forward.
- **Also:** a loose cloth strip on the fan guard read as a stray wire, and coarse glossy hammer paint on `emergency-stop-button` read as
  crumpled foil. Both looked right in the plan and wrong in the picture.

## 2026-12-29: a chain can flicker although every frame is right
- **What happened:** the first motion test of `water-pipe-valve` had no jumps, but its drive chain changed back and forth by 15.6 of 255
  at the worst spot. The other two clips tested with it stayed under 1.
- **Why:** the chain moved about a third of a link per frame, so about 9 bright links and dark gaps passed each point every second.
  The flicker comes from speed, not picture size, so the 4K version would have had it too.
- **Fix:** half the speed. The change fell to 6.3 and the links read as steady travel.
- **Lesson:** for repeating parts (chains, belts, grilles, teeth), work out the travel per frame against the spacing before the motion
  test. A third of the spacing was too fast; about a seventh was fine.

## 2026-12-29: Blender's kept render data can leave wrong shading on parts that stop
- **What happened:** with `use_persistent_data` on, the valve's wheel and stem kept wrong shading once they stopped, up to 222 of 255
  against the same frame rendered alone. The final render works in sections, so neighbouring sections would not have matched.
- **Fix:** it is off in all three new scenes. Many older scenes have it on; those that were compared, alone against reached from earlier
  frames, showed no difference, so they stay as they are.
- **Lesson:** leave it off in new scenes, and compare a frame where the moving part has already stopped, not only one where it moves.
- **Also:** don't run two copies of one scene from the same folder at once. A frame of `approval-stamp-press` came out pink that way,
  most likely because both runs were writing the same texture files. Rendered alone, it was right.

## 2026-12-29: An Arabic timeline row that began with an English name read backwards (S2E2 Arabic)
- **What happened:** the chart text took its direction from its first letter, so «Microsoft تستثمر … في G42» showed as G42 investing in
  Microsoft. Five rows were affected, only in this episode.
- **Fix:** `charts.py` uses `text_dir` for every text, as the other cards already did (test in `tests/test_charts.py`).
- **Lesson:** read every row of an Arabic chart at full size before a render goes to the founder; a small frame hides this.

## 2026-12-29: the rescue for a dead audio link skipped the episode's last line
- **What happened:** S2 ep 3's English draft stopped on its sign-off. HeyGen's audio links last a week, and `_last_takes` cut every
  other expired line from the last render's narration but left the last one out, because the closing silence follows it.
- **Fix:** the closing silence has a known length, so the last line ends where it starts (`tests/test_last_takes.py`). Nothing is
  voiced again: it is the take the founder heard. Lines voiced since 25 Dec are kept on the release and cannot expire.

- **2026-12-29, S2 ep 3: removing one footage marker failed the render.** The episode sat at the 75% card limit, so dropping a
  single stock line tipped it over, and only the render said so. After any edit to `[Visual]` lines, run
  `pipeline.post.shot_gate.faults` on both editions before starting a render (settings through `apply_language(cfg, week)`).
  Footage over a line shorter than 3 s is folded into the card before it: let one clip run over two short lines.

## 2026-12-29: the Arabic Shorts were translated word for word, and their card lines touched
- **What the founder heard and saw** (Codex, Indian banks and Gemini encryption): openings that kept the English sentence; «كلها» said
  "killa" (Lebanese) instead of "kullha"; «فرق الحماية» said "farq" (difference) instead of "firaq" (teams); and the dots of one title
  line touching the next, so «…جيميناي من / كسر التشفير» could be misread.
- **Why:** the translator was told that each line "says exactly what the English says", and nothing checked for stiff wording. «كلها»
  already had a respelling, which did not hold. Arabic card text used the line height of a Latin headline (1.05 to 1.1).
- **Fix:** meaning first in the translator's prompt, with these three openings as examples; its checker lists word-for-word lines and
  sends them back once (`pipeline/breaking_ar.py`). «كلها» is refused in a spoken line; «فرق الحماية» and «فرق الأمن» are marked. Arabic
  card text has a line height of 1.4 (`visual_assets.leading`). Tests: `tests/test_arabic_shorts_meaning.py`.
- **Also found:** the Codex caption said «زر قلب» ("heart button") for a flip button; the source describes a trick in a snowboarding game.
- **Same day, the Gemini Short:** «بيوثق» (trusts) was said as "documents", which has the same letters. Its replacement
  «مطمّن» came out wrong too, and «بيضعف» (weakens) was heard as «بيضاعف» (doubles), the opposite. The lines now say «عنده ثقة بـ» and
  «تخلّيه أضعف», and the translator refuses all three. The transcript cannot catch these: it follows the script's spelling, so only a
  listen does.
- **Same day, the Indian banks Short:** the name cards read "State Bank" and "Bank" in both languages, because the card's name was cut at
  "of" (`visual_assets.photo_card_text`). It now stops only at a place word. The automatic visual check passed them: a short name
  is not a visible fault to it, so read every card against its line.
- **Lesson:** a rule in the style guide does not reach a translator whose own instructions say the opposite; read both together.

## 2026-12-29: no Arabic explainer had ever had its source and legal checks
Phase `score` refused them (no `critique.json`, a plan without segments), and the render only warned "claims were not
audited". The Arabic S2E4, S2E5 and S2E6 were uploaded that way. `score` now runs just the two checks on an explainer
(`run_pipeline.audit_explainer`, `tests/test_audit_explainer.py`) and only reads the script. Run it on each Arabic
explainer before its 4K. Much of what it flags is noise: it misses figures written as Arabic words, and the second look
does not see an article's date.

## 2026-12-29: a fine pattern that slides past looks like flicker to the motion check
- **What happened:** the rows of folder tabs in `hospital-records-shelves` measured 8.5 of 255 for there-and-back change, more than a valve
  chain that had passed (6.3) and towards one that had really flickered (15.6).
- **What it was:** real movement. With neighbouring frames lined up by the pattern's own shift, the figure on the tabs fell from 7.1 to 2.5.
- **Lesson:** for stripes, tabs and rows that move across the picture, line the frames up before judging the figure, and look at three
  neighbouring crops. The rule on travel per frame against spacing still comes first (here 0.15 of the spacing).

## 2026-12-29: two everyday words in a clip's key are enough for a wrong match
- **What happened:** "archived medical files in a hospital records room" would have answered "hospital corridor with medical staff",
  "hospital medical records system on a monitor" and "medical data backup on a hospital server", none of which it shows.
- **Fix:** the key became "archived patient files on shelves in a records room"; it still answers the search it was made for.
- **Lesson:** test a new key against every stock search in the scripts, not only the past failed ones, before the clip goes to the repo.
- **Spacing, found while releasing these Shorts:** the gaps between posts counted only `posted`, so a post still being confirmed
  (`unconfirmed`) let the next Short go out in the same minute (TikTok, 28 Dec 13:28 UTC). They now count a post in flight too
  (`social.OUT`). Tests: `tests/test_social_unconfirmed_spacing.py`.

## 2026-12-29: small shiny things under a small lamp twinkle, for two different reasons
- **What happened:** in the first motion test of `planning-notes-glass-wall` a tumbler on the table flashed at about ten frames. In
  `server-memory-modules` the blurred solder dots at the edge of the picture did the same.
- **What it was:** both mirror the lamp as a point too small to sample evenly. The glass was close to a mirror (roughness 0.12) and was a fault in
  the scene; at 0.5 its largest jump fell from 53 to 3 of 255. The solder dots held steady at 64 samples, so that was only the test's 16.
- **Lesson:** before changing a scene for a twinkle, render five frames of that spot at 1920x1080 and 64 samples (`--border`, about a
  minute). If it stays, make the thing less shiny; if it goes, leave the scene alone.
- **Keys again:** "computer memory chips on modules in a server board" would have answered about ten searches for AI, graphics and phone
  chips. "Computer", "chip", "server" and "board" are in too many searches; the key now says what is seen.

## 2026-12-31: hashtags are checked for what is in use, just before each Short posts
- **Fault:** every Arabic Short carried the same tags whatever its story, LinkedIn's three never changed, and TikTok put
  #CyberSecurity on stories that had nothing to do with it.
- **Fix:** `pipeline/publish/trending.py`, rules in `config/platform_playbook.md`. A general trends chart is not used: TikTok's
  public one shows three US tags whatever country is asked for (#christmaseve, #clinteastwood).
- **Never pick a trend from its name alone:** the model that clears an off-topic tag is shown what the posts say.

## 2026-12-31: lips ahead of the voice in S2E6 Arabic (viewers: "the voice is not synced to the lips")
- **What was wrong:** the welcome line (0:27 to 0:37) was voiced again on 23 Dec with the same words. Clips are kept by the
  line's text (never pay twice), so the clip made from the earlier recording stayed under the new one: the lips ran up to
  0.18 s ahead. The clip dated from before the store noted which recording a clip follows, so nothing showed it.
- **Fixed:** `faces.own_take` puts the clip's own recording back under it (free), and `voicefirst.lips_match` listens to
  every face clip in the assembly: a clip made from another recording stops the render. Measured on 41 clips: 1.00 for the
  clip's own recording, 0.07 for the other take.
- **Measured and fine:** on every other presenter clip checked (W51, W52, S2E2, S2E4, S2E5, W50 English, S2E6 English)
  picture and sound in the finished video sit within one frame of HeyGen's clip, from its first to its last second.
- **To render an old episode again without buying anything:** pronunciation fixes made since change its lines, which would
  voice them again. Commit the voice.yaml of the approved render to `reviewed/<week>/`: it is used exactly as it is.
- GITEX wrap (both languages) and four English Shorts were measured afterwards too: in sync within one frame.
- The corrected S2E6 Arabic upload is `JSLGn5Ls1qA`; it replaced `VsPL5dNKw_M` before release.
- One-off videos made by hand through the HeyGen connector (the New Year greeting, v6) use **Avatar 6 Turbo** unless
  `engine: {"type": "heygen-avatar-6"}` is sent; the episodes use the Pro engine. Name the engine in every such order.
- **HeyGen's own lips run 1-2 frames ahead of the voice, corrected in every render since** (founder 2026-12-31, by eye on a
  side-by-side). Measured with SyncNet on 10 HeyGen clips, 15 readings: Arabic 40-80 ms early, English 40-60 ms; three
  filmed people gave 0, 20 ms late and 60 ms early, so the tool alone does not settle it. The "within one frame" checks
  above compare our render with HeyGen's clip, so they could not see this. `voicefirst.lips_later` holds each face clip's
  first frame: `lips_later_ar: 0.08`, `lips_later_en: 0.04` (settings.yaml, `video.voicefirst`), in the clip's own time;
  0 turns it off. The founder's own filmed clips are left alone. Shorts are assembled by the same code, so they get it too.
  Free: no clip is bought again. A one-off made by hand in HeyGen needs the same hold (ffmpeg `tpad=start=2` / `start=1`).
- **A stock clip's tags can name the wrong city, and a flag can come late.** S2E2 Arabic showed a South Asian city from
  above on its New York line (`pixabay_343478`); the picture check passed it once and flagged it on the next render. When a
  line names a real city, look at the frame before the 4K. A pin alone does not replace a clip already in the shot cache
  (the cache goes by the search words): change the search words in `script.md` and pin the new words in `stock_pins.json`.
- **Two editions that publish at the same minute race for `data/`.** S2E2 English was uploaded but its line in
  `releases.json` was lost to a merge conflict in `stock_used.dates.json`. Dispatch the second 4K some minutes later, and
  after a publish check that the new id is in `releases.json`.

## 2026-12-31: the presenter opening had never worked
- **What was wrong:** the TikTok test's opening B (the presenter speaks first) always fell back to C. `opener_face` ran
  ffmpeg wrongly, and the log line about it read like a missing clip. Behind it sat a second fault: every story's sound was
  uploaded as `opener_edited_0.wav`, so HeyGen could have answered with an earlier story's face.
- **Fixed:** the call, and the sound is named by its own content. `presenter_ok: yes` in `reviewed/<week>/shorts.yaml` is
  now needed before any opening clip is bought: presenter clips come last, after the narration is approved.
- **Lesson:** a test variant that falls back in silence is not being tested. Check the first post of each variant by eye.

## 2026-12-31: a reply, a check and a title that said yes to everything (reviews of 31 December)
- **"Approve" with a capital published.** GitHub's own test ignores capitals and the step after it did not, so whatever was
  not exactly "approve" went to `publish`: the paid 4K render, then the upload. Now only the word itself, in any case and
  alone on its line, starts anything; every other reply gets an answer and starts nothing (`tests/test_approve_reply.py`
  runs the real step). No case of it is known.
- **The Shorts check passed a frozen, a black, a soundless, a sideways and an unreadable file.** It added a fault only when
  it could read a value, and ffmpeg reports a freeze only when it ends. Now each of them holds the Short, and so does one
  under 15 seconds (`tests/test_short_check.py` makes each file). No broken Short is known to have gone out.
- **The Arabic episode's page in English** (W52): the title stopped inside a word, the description had no hashtags, and the
  search tags said ChatGPT and Gemini on an episode about chips. Titles are cut at a comma or a whole word, the other
  edition's hashtags go in, and a company in the channel's default tags stays only when the episode names it.
- **Lesson:** a check that cannot read its value must fail, and a command that is not understood must do nothing.

## 2026-12-31: a clean motion test can still move wrongly
- **What happened:** the first motion test of `rack-network-cables` passed every number (no jumps, no flicker, a closed loop), yet the cables swung
  almost 10 mm, more than their own thickness, 5 to 9 times in 10 seconds. It looked as if a hand was shaking the rack, not as if fans were blowing.
- **Fix:** about 2 to 3 mm, 2 to 4 times a loop, nothing at the plug or where the cable joins the bundle, so the bend keeps its shape.
- **Lesson:** the check scripts only find flicker and jumps. For anything that hangs or sways, also cut out one spot every 12th frame, lay the
  crops side by side and ask what would have to push it. Compare the travel with the thickness of the thing before the full test, not after.

## 2026-12-31: a story the founder asks for had no way onto the Ranking list
- **What happened:** the founder asked for the G42 chip-approval deadline as a candidate. It was in the news log from two outlets, but the list
  takes the 20 best scores, `/story` only moves a story already listed, and marking it as big gives no promise (three seats, over 1,300 marked).
- **Fix:** `data/ranking/picks.yaml` holds the founder's candidates by week. `pipeline/ranking/picks.py` puts them on the list, and the Ranking
  issue names one that got no slot, with the `/story` line that brings it in. Tests: `tests/test_ranking_picks.py`.

## 2026-12-31: a flicker number says little when the thing itself moves
- **What happened:** the there-and-back number of the motion test (flicker) was 0.1 to 0.2 on still scenes and 1.03 on `chip-production-line`, with
  40 tile steps. Nothing flickers: the row of carriers moves up to 4 mm a frame and a dark machine is behind the moving head.
- **Lesson:** where the subject moves, crop four to six neighbouring frames at the worst tiles and look; judge the number only on parts that stand still.
  Small repeated parts can also seem to run backward when their spacing is close to one frame's travel: look at them at full speed.

## 2027-01-01: every motion number passed while the cursor lay on the text
- **What happened:** the first motion test of `text-on-dark-screen` had no flicker, no violet and a clean loop. By eye, the cursor lay on the finished
  line for two or three frames at each scroll, and the left edge cut the first letters for about a second.
- **Cause:** the cursor jumped to its new row before the page had scrolled up, and the frame followed the cursor too closely.
- **Lesson:** the numbers measure change between frames, not whether the picture is right. Where something happens in a clip (a scroll, a jump, a cut by
  the frame edge), look at nine frames in a row at every one of them before calling it passed.

## 2027-01-01: two things only the repo's own checks caught before a 6-hour render
- **What happened:** `data-center-corridor` had the same key as a retired HeyGen clip, so the catalogue would have refused it when the masters were
  recorded. `network-lines-globe` carried a 4.9 MB shape file; a scene folder may hold 2 MB a file.
- **Fix:** the key is now "data center corridor in blue light" and the old wording sits under `also`. `trim_geo.py` drops the land the camera never sees
  (1.45 MB, same picture).
- **Lesson:** retired clips still hold their keys. Before opening the pull request, add the new clips to a copy of the catalogue and run
  `scripts/broll_catalog.py`: it must end without a PROBLEM line.

## 2027-01-01: lines that scored 10 for Arabic still did not make sense to the founder's ear
- **What happened:** the W53 Arabic listen came back with five lines to rewrite («موافقة الشرائح الأمريكية», «بيستاهل ينسأل», «منساها», «بشو حلّك
  أحسن من حل عادي», «كيف رح تنحمى»), four to say right, and one fact behind the news: the script said China had not said how it would answer, while
  Reuters had reported on 23 December that it was weighing rare-earth curbs (from sources, no official decision).
- **Fix:** the lines rewritten as who does what; the rule with these examples is in `config/style_guide.md` §pronunciation and wording.
- **Lesson:** "it has not said yet" is a claim too. Search for it on the day, as for any figure, and say what is reported and what is official.

## 2027-01-01: a small step in the glow that more samples did not remove
- **What happened:** the first motion test of `ai-model-lattice` (55 small lamps that change brightness on a turning sphere) took a small step at frames 190, 278
  and 300, about 1.5 times the change between their neighbours. It looked like preview noise, but it was the same at 64 and at 256 samples.
- **Cause:** Cycles' light tree puts lamps in groups. As their levels and places change it groups them differently from one frame to the next, and the soft glow
  shifts with it.
- **Fix:** `use_light_tree = False` with `sample_clamp_direct = 400`. With the clamp at 8 the metal went flat. It was also faster: 132 s a 1080p frame, not 173 s.
- **Lesson:** in a scene with many small changing lamps, switch the light tree off from the start. Before calling a flagged frame noise, render it and its
  neighbours again at final quality: these steps stayed, while two glints that blinked in the same clip's 16-sample preview were steady.

## 2027-01-01: every Arabic breaking Short ran long
- **Measured on the posted files:** seven Arabic Shorts of 14 to 31 December ran 46 to 61 s (54 typical), the English ones about 38. Muse, Instagram's
  assistant, had noticed two of them. `post.shorts.max_seconds` applies only to clips cut from an episode, never to a breaking Short.
- **Cause:** the twin translated every English line, and clear Arabic needs more words: 98 spoken words typical, 121 at most, against 78.
- **Fix (founder):** `breaking.arabic_twin.max_words: 65`. `breaking_ar.shorten` leaves out supporting lines before the translation; what stays is
  said in full, because clipped Arabic could not be followed by ear (2026-12-11). A twin that is still long gets one more try, then goes to the founder.
- **Open:** compare the next five on watch time and views with those seven. Longer Arabic Reels had been out-viewing the English ones on Instagram.

## 2027-01-01: blurred shelf edges came back as the fat bars the founder had rejected
- **What happened:** the first still of `open-model-library` had long shelf edges running away from the lens in the dark behind the block. Out of focus they
  spread into pale diagonal bars, the look turned down before. Nothing in the scene was a bar: the blur made it.
- **Fix:** one standing rack across the aisle, facing the lens, with file boxes on it, and a door frame.
- **Lesson:** judge the background after the blur, not in the model. Long bright edges that run towards or away from the lens turn into bars; use things that
  face it and break into short, uneven shapes.
- **2027-01-01, S2 ep 2: a changed line beside old sentences stopped on HeyGen's dead link.** A single-sentence line had
  its copy on the release, but sentences joined into a longer line stayed on HeyGen's link, which lasts a week. Now each
  joined sentence is copied to the release (`tts.keep_sentences`), and one whose link is already dead is voiced again
  alone (`tts.voice_week`, test in `tests/test_tts.py`).
