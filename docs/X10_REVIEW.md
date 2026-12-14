# The x10 review: a full pass on every rendered draft

Founder 2026-12-13: standard on every episode. Run in a Claude session when a draft lands (it needs the video
watched and listened to, so it is not in the pipeline). First used on W47 (2026-11-20). The script-level review
(the council, with GPT / Gemini / DeepSeek) runs in the pipeline and is in `council.md`; read it first so the x10
does not repeat it.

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
