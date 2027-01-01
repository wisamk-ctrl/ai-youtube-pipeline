# CLAUDE.md — ai-youtube-pipeline

Weekly Arabic AI-news YouTube show, «أسبوع الذكاء الاصطناعي», presented by Wissam's digital twin.

## Channel standards (founder decisions — follow them in every change)
- **Language:** Jordanian colloquial Arabic (urban Ammani), never formal MSA. Source of truth:
  `config/style_guide.md`; the critic rubric (`config/critic_rubric.md`) enforces it.
- **Translate the meaning, never the words** (founder 2026-12-26, every script, both editions, all our work). Take in what
  the source says, then say it as an educated Ammani would tell a friend. No sentence may keep the English word order or
  idiom, and no story may start in formal Arabic and drift into Ammani. If a line needs a second read to be understood,
  rewrite it. A word the voice keeps saying wrong is replaced by another word, not marked again. Rules and examples:
  `config/style_guide.md` section 1.
- **Explain the meaning in simple terms, always** (founder 2027-01-01, every video we produce: Shorts, weekly episodes,
  explainers, phone clips, both languages). After what happened, say in everyday words what it means for an ordinary person.
  The test: someone outside tech hears it once and can retell it. A term most people do not use gets its plain meaning in
  the same line. Short of room, cut a name or a figure, never the meaning; and the meaning never adds a fact. One text:
  `breaking.MEANING`; also `config/style_guide.md` section 1, both critic rubrics and `config/lessons_editorial.md`.
- **Look:** premium explainer, not a talking head. Face at the open, each story's start and
  the sign-off (`visuals.face_mode: openers`, 2026-11-21; short, because of the avatar's lip sync); no corner circle;
  tech/AI/computer animation is the house look (Pixabay animations, generated tech motion,
  source/number/title cards); our own generated music only, never licensed. Source of truth:
  `config/visual_standard.md`; the director pass and the shot-list check enforce it.
- **Fingers match the number** (founder 2026-12-26): when the presenter says a number, the hand shows that number of
  fingers or no fingers; never an open hand on "one". The avatar cannot count reliably, so a clip whose line has a number
  gets a "hands low, no finger counting" note in `reviewed/<week>/face_motion.yaml`, and its frames are checked.
- **Presenter clips are bought last** (founder 2026-12-26): only after the founder has heard the whole narration and said
  yes. Every changed line in a face stretch is a new paid clip, because the lips follow the audio.
- **Facts:** every claim traces to a source item; `source_map.md` lists any that do not.
- **Never** prescribe investments, never invent figures, never use third-party video clips.
- **Every visual relates to what is being said** (founder 2026-12-01, all our work). Each stock clip, animation,
  photo or generated shot must connect to the sentence under it; nothing decorative or off-topic (a "Page Rank" SEO
  clip under an AI council line, a birthday title, a cartoon hen). An analogy is not filmed literally unless it is
  the founder's choice (the UAE airline comparison uses Etihad for Abu Dhabi and Emirates for Dubai). When no
  on-topic footage exists, use a card or chart, never a filler. Enforced by the director prompt, the NEVER words in
  `pipeline/post/visual_assets.py` and `config/visual_standard.md`.
- **Monetisation playbook** (founder 2026-11-17, applies to every episode): `config/monetisation_playbook.md`.
  Episode length, the three beats per story (what happened, why it matters, the regional lens), what the
  digital twin may and may not say, packaging, Shorts and the Sunday 17:00 Gulf publish slot.
- **Platform playbook** (founder 2026-12-15): `config/platform_playbook.md`. A finding from one platform's review applies
  to that platform only unless the playbook lists it under every platform. TikTok tests run 16 Dec to 4 Jan.

## Working rules (founder 2026-11-29)
- **Change only what was discussed.** On review notes, edit just those lines and shots; never rewrite or re-direct the
  whole episode. Re-renders reuse every unchanged part: unchanged lines keep their audio and face clip
  (`tts.voice_week`, `eleven_tts.voice_week`), unchanged shots keep their clip (`visual_assets.build`, shot cache in
  `card_cache/`), so a fix costs only the parts it touches.
- **4K only for the version that goes out.** Previews render at 1080p with no 4K master. The founder's `publish` reply
  starts a native-4K render (`weekly.yml` input `final4k`, `FINAL_4K`), which publishes when it finishes, so reply
  `publish` about 3 hours before the slot.

- **Ask before spending HeyGen plan credits** (founder 2026-12-28), every time: say how many credits the missing face clips
  need, and start the render with `face_credits` only after a yes. Steps: `docs/FACE_ORDERS.md`.
- **Hear a voice change before rendering it** (founder 2026-11-30). After any change of words, delivery or
  pronunciation, run phase `voicelisten` first: it voices only the changed lines and returns one audio file. Render
  only after the founder has heard it.
- **Review every episode twice** (founder 2026-12-13). The script gets the review panel in the pipeline
  (`council.md`: five advisors, peer review, a chairman's verdict, plus GPT / Gemini / DeepSeek when their keys
  are set; advisory, on the review issue). The x10 review runs by itself at every stage (founder 2026-12-16):
  after the script, after every draft or preview render, and after the 4K final (`pipeline/review/x10.py`,
  `docs/X10_REVIEW.md`). Read its `x10_<stage>.md` on the run and the review issue and act on the "fix now" items;
  the final stage holds the publish for clear-cut faults. `/ultrareview` is for pipeline code changes only.

## Current state
Read `docs/STATUS.md` first: this week, what is scheduled, open tests and the founder's open items (one short page;
the older record is `docs/STATUS_HISTORY.md`).
Then `docs/LESSONS.md`: every past run's faults and where each fix is enforced — apply them, and add
to it whenever a run teaches something (script lessons also go in `config/lessons_editorial.md`,
which the writer, reviewer and critic read on every run).

## Render routes
- **Voice-first (default):** `voice_pack.md` (phase `voicepack`, also written by script/direct) → speech per chunk
  + Avatar 6 (`video.heygen.face_engine`) only for the face chunks via the HeyGen connector → `reviewed/<week>/voice.yaml` → phase `assemble`.
- Automatic: phase `video` (needs HeyGen API credits).
- Manual: the review issue's paste pack → HeyGen web app → phase `import`
  with the video's ID or link → post-production runs automatically.
- Presenter avatar and voice IDs live in `config/settings.yaml` under `video.heygen`.

## Commands
- `python -m pytest -q tests`
- `python run_pipeline.py <phase> --week <week>` (phases: ingest script polish score direct video import post voicepack assemble publish all)
- Secrets: ANTHROPIC_API_KEY, YOUTUBE_API_KEY, HEYGEN_API_KEY, PIXABAY_API_KEY (stock footage), Google OAuth for publishing.
- **Draft first (founder 2026-11-29).** A new video is first rendered as a draft (`weekly.yml` input `draft`, `DRAFT`):
  1280x720, voice and visuals, no paid presenter clips. The founder listens and gives notes; face clips and the full
  size come only once the words are settled. Explainer episodes render from `reviewed/2026-s<series>e<nn>-<slug>-en/`.
