# The x10 review: a full pass on every rendered draft

Founder 2026-12-13: standard on every episode. Run in a Claude session when a draft lands (it needs the video
watched and listened to, so it is not in the pipeline). First used on W47 (2026-11-20). The script-level review
(the council, with GPT / Gemini / DeepSeek) runs in the pipeline and is in `council.md`; read it first so the x10
does not repeat it.

Review the version that will be judged: the newest draft or preview, not an older render.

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
