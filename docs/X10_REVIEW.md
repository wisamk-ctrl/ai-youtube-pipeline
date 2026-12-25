# The x10 review: a full pass at every stage

Founder 2026-12-13: standard on every episode. First used on W47 (2026-11-20). Founder 2026-12-16: "I need the X10
review to be automatic at every stage". The script-level review (the council, with GPT / Gemini / DeepSeek) runs in
the pipeline and is in `council.md`; the x10 reads it so it does not repeat it.

## What is automatic now (pipeline/review/x10.py, 2026-12-16)
Three stages, Arabic and English alike. Each writes `output/<week>/x10_<stage>.md` (the ranked fix list, every item
**fix now** or **pipeline change**) and `.json`, prints it in the job log and the run summary, and comments it on the
week's review issue (explainer weeks have none: the log is enough). Run one by hand with
`python -m pipeline.review.x10 <script|draft|final> <week>` (`--no-model` for the code checks only).
The script stage on an explainer edition: workflow `x10-script` (input `week`).

| Stage | When (weekly.yml) | What it checks | Model |
|---|---|---|---|
| script | after the script job, and after phase score / polish | the shape in code: each section's length from its words, the first 30 s, the opening (`lint_opening`), the length against the playbook, the view, «What it means» in deep stories, the bottom line, the sign-off's ask. Then one read for structure and retention: does the hook land, story order and length, the three beats, the view and the call to action, pacing per section. It is given the critic's, the council's and the rules check's findings and told not to repeat them | one call, `scripting.aux_model` (`x10.script_model`), about $0.10 |
| draft | after a draft or preview render (phase assemble / post / import) | **picture**: a small frame every 2.5 s for black stretches, a picture standing still over 12 s, one background held 10 s or more while only the words on it change, and two shots showing the same picture; card reading time (1.5 s + 1 s per three words); the visual check's verdicts (a frame of every shot beside its line, already run in the edit) folded in; filler shots (`shot_gate.publish_faults`). **sound**: EBU R128 loudness against −14 LUFS, true peak, loudness range, dead air in the mix, the voice's long pauses, each join between voice chunks (gap and level jump, `voice_joins.json`), the music bed under the voice. **words**: captions against the approved script, what Whisper heard against it (doubled words, words not heard, names heard differently: `scripts/transcript_report.compare`), the delivery pace per section | at most one small call that sorts Whisper's name differences into likely real mispronunciations and spelling noise, about $0.02 |
| final | after the 4K final (`final4k`), before the chain to publish | the draft checks on the file that will be published, its resolution, each Short (`scripts/short_check.py`) and the packaging check (`pipeline.publish.packaging_check`, when that module is in the checkout; otherwise a note) | none |

**Gate vs report.** Only the final stage holds anything, and only for faults code states without judgement: loudness
more than 2 LU off target, a true peak above −1 dBTP, 4 s or more of dead air, 5 s or more of black, a file with no
picture or sound, a filler shot, and the visual check's code-found flags (an empty photo shot, Arabic on an English
card). The workflow's "x10 review, the final gate" step fails after the artifact is saved, so the chain to publish
does not start, and phase publish checks the same verdict (a final rendered on the Mac is checked there, sound and
file only). `reviewed/<week>/x10_ok.txt` with the founder's reason lets it pass. Everything a model judges, and every
other code finding, is a report. A review that crashed or could not run never holds an episode, and says so.

## What still needs a human (and why)
- **The founder's listen**: delivery, tone, and how names sound. Whisper only points at candidates, and a voice can be
  understood by Whisper and still sound wrong ("listen, do not read").
- **Face clips**: framing, lip sync, how the last second ends. Sampled frames do not show motion or sync.
- **Is it the right person** in a photo: the visual check never names a face (post/photos.py checks the name).
- **Figures on screen against the source map** beyond what `scripts/number_check.py` reads from the cards.
- **Taste in the package**: whether a title or thumbnail draws a click; credits for licensed photos in the description
  when the packaging check is not in the checkout.
- **The outside readers' web failover** below, when an API reader did not run.

## Outside readers failover (founder 2026-12-14)
If `council.md` lists GPT, Gemini or DeepSeek under **Not run** (an API failure, e.g. no credit), get that
reader's view through its web chat instead, in the founder's Chrome (Claude in Chrome):
1. `python -m pipeline.scripting.council --web-prompt reviewed/<week>` prints the same prompt the API reader gets,
   with the host's and the show's names already removed. Paste only that text; add nothing about the founder.
2. Open the provider's own chat (chatgpt.com, gemini.google.com, chat.deepseek.com), paste it, wait for the reply.
3. Save the reply to a scratch file and run
   `python -m pipeline.scripting.council --add-web-reply reviewed/<week> <openai|gemini|deepseek> <file>`.
   It goes under "Outside readers (web)" in `council.md`; it is not in the chairman's verdict, so summarise it
   for the founder beside the verdict. Commit `council.md`.
Fallback only: the chat sites' terms restrict automated use, and consumer chats may be used for training unless
the founder turned that off. To test the API readers (key, model, credit) without a panel, run the `council`
workflow with `check_only` ticked.

Review the version that will be judged: the newest draft or preview, not an older render. The checklist below is
what the stages above run; a session pass on top of them starts from `x10_<stage>.md` and covers what still needs a
human.

## Picture (frames every 2–3 s across the whole episode)
- Every face clip: framing, lip sync, how its last second ends.
- Every photo, card and stock shot: on topic for the sentence under it (CLAUDE.md "every visual relates"),
  no repeats, no off-tone or decorative shots, no empty fallback animation, cards readable in their time.
- Figures on screen match the script and the source map.
- Credits for licensed photos.

## Sound
- Loudness (target −14 LUFS) and peaks; loudness range.
- Silences and pause lengths; joins between voice chunks; the music bed under the voice.
- Pronunciation of names (listen, do not read).

## Words
- Subtitles against the approved script.
- Pacing per segment; where it drags.

## Structure and retention
- The first 30 seconds: does the hook land.
- Story order and length; each story's three beats (what happened, why it matters, the regional lens —
  `config/monetisation_playbook.md`).
- The presenter's views and the call to action.

## Packaging
- Title, thumbnails, chapters, description and credits, hashtags.
- The Shorts: hook, cut points, cover, ending.

## Output
A ranked list of fixes, each marked **fix now** (this episode, before publish) or **pipeline change** (for every
week, test-first). Follow the working rules: change only what the list names; hear a voice change before
rendering it; re-renders reuse every unchanged part. Add what the pass teaches to `docs/LESSONS.md`.
