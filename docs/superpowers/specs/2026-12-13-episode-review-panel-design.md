# Episode review panel: council + outside models on every script (design, 2026-12-13)

## Why
The council (five advisors, anonymous peer review, a chairman's verdict) caught real logic and flow faults in
the W50 scripts, and the x10 pass on the rendered draft has caught faults on every episode it ran on. Both were
run by hand in chat. The founder wants them as standard on every episode, with GPT, Gemini and DeepSeek as
independent readers beside Claude.

## Decided (founder, 2026-12-13)
- **Split.** The council runs inside the pipeline on the script, before the draft render. The x10 stays a
  session step (it needs the rendered video watched and listened to), run when a draft lands.
- Outside models: GPT, Gemini, DeepSeek, as reviewers.
- `/ultrareview` is not used for episodes (it reviews code branches; the founder starts it).

## Goals
- Every weekly episode (Arabic script phase, English translate phase) and every explainer episode gets a
  `council.md` beside its script, and its verdict at the top of the review issue.
- Advisory only: the panel never edits the script, never blocks a render, never fails the run. The founder
  decides what to change (working rule: change only what was discussed).

## Non-goals
- No automatic rewrite from the verdict. No score gate. No review of Shorts or breaking Shorts.
- The x10 is not automated.

## Anti-goals
- Any number a model produces reaching the script or a card (global guardrail: models narrate, code computes).
- The founder's name or the channel name sent to an outside model (standing rule).

## Approaches considered
1. **Panel module in the script phase (chosen).** `pipeline/scripting/council.py` runs the five advisors, the
   anonymous peer reviews and the chairman on the Anthropic API, adds the outside models' reviews as extra
   anonymous responses, and writes `council.md`. Fits the existing pattern (critic, second look, legal): a file
   beside the script, a line in the review issue.
2. A separate workflow triggered after the script job. More moving parts and a second artifact to find; no gain.
3. The outside models only (no council in code). Loses the peer-review round, which is where the W50 council
   found its best points.

## How it works
- Input: the script as written (plus, for context, the episode plan and the critic's last scores).
- Advisors: Contrarian, First Principles, Expansionist, Outsider, Executor — the council skill's five lenses,
  each told the channel standards (`config/style_guide.md` summary, the playbook's three beats per story).
  Claude, `scripting.council.advisor_model` (default Sonnet, effort medium).
- Outside readers: each of GPT / Gemini / DeepSeek gets the same reviewer brief as a sixth/seventh/eighth
  response, ONLY when its key is set (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `DEEPSEEK_API_KEY`); a missing key
  is listed as "not run", never an error. They see the script with the host's name and the channel name
  replaced by neutral placeholders (code, before the call; a test checks nothing leaks).
- Peer review: every response anonymised (letters shuffled), five Claude reviewers answer the skill's three
  questions. Chairman (Opus, effort high) writes the verdict in the skill's structure: agrees / clashes / blind
  spots / recommendation / one thing first, citing script lines.
- Output: `council.md` (verdict on top, every response and review below in `<details>`), usage recorded in the
  spend ledger like every other call. Outside replies are fenced as untrusted text for the chairman.
- Review issue: a "Council verdict" block after the listener review (clipped), full file in the artifact.
- Failure of any call: that response is marked "not run (reason)"; if the chairman fails, `council.md` says so.

## Settings
`scripting.council: {enabled: true, advisor_model, chairman_model, outside: [openai, gemini, deepseek],
openai_model, gemini_model, deepseek_model, timeout_s}` — model ids for the outside providers are set when the
keys are added (fetched from each provider's docs then, not guessed now).

## The x10 (session step)
`docs/X10_REVIEW.md`: the checklist used on W47 (picture every 2–3 s, sound levels and joins, subtitles vs
script, pronunciation, pacing, structure and the three beats, packaging, Shorts), ending in a ranked fix list
marked "fix now" or "pipeline change". The project CLAUDE.md gets one line: when a draft lands, run the x10.

## Open for the founder
- DeepSeek's API stores data in China; drafts are unreleased. Adding its key is the opt-in.
- Spend: about 11 Claude calls per edition plus one per outside model; the ledger reports the real cost.

## Left to the builder
Prompt wording, the exact placeholder words, the issue block's layout, the order of calls.
