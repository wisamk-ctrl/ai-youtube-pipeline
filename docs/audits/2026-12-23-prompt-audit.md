# Prompt audit, 23 December 2026

**Assumptions.** Scope: the prompts the pipeline sends (script, critic, rules, council, fact checks, translation, director,
breaking and explainer Shorts, explainers, publishing) and the rule files they load, plus `CLAUDE.md`. Target model: Claude
Opus 5.6. Git history on this checkout starts on 7 December, so older rules are dated by the date written beside them.
.env files, credential files, private keys, and a coding agent's settings and MCP files are outside this audit, so a prompt
or model ID kept in one may not have been checked. `docs/LESSONS.md` is not sent to any model by the pipeline; it was not
audited line by line.

**Summary.** The prompts carry little dated wording. The problem is rules that disagree: the writer, the reviewer and the
critic read five rule files together, and newer founder decisions were added without removing the ones they replaced. The
most costly fault is outside the prompts: the review panel's answers were cut off (finding 1).

This audit did not run your code or prompts, so it has not measured what any change does on your project. Test each change before you rely on it.

Counts: Group 1 (dated text) 1 · Group 2 (conflicts and stale facts) 12 · Group 3 (tools) not applicable · Group 4 (request
settings) 3 · for the founder to decide 6.

## High confidence

| # | Where | What is wrong | Evidence | Action |
|---|---|---|---|---|
| 1 | `council.py` `_ask` | 4,000 output tokens, thinking included | None of 26 saved verdicts is complete; W51's is empty | Fixed in PR #478 |
| 2 | `weekly.yml`, `packaging_check.py` | The thumbnail look (#457) never opened an image: no Pillow in the step, and 400 tokens to answer in | Two run logs of 23 Dec: "No module named 'PIL'" | Fixed in PR #478 |
| 3 | `prompts.py` editor | "Include at least one" story from Africa and Türkiye, against "No quota" | Both reach the same call | Rewrite: no quota |
| 4 | `lessons_editorial.md` "English stays English" (19 Nov) | Write names in Latin, against Arabic with the Latin in braces (6 Dec, style guide §3) | W51 has 60 braced names; the critic marks bare Latin down | Rewrite to the 6 Dec rule |
| 5 | Writer prompt, style guide §4, critic rubric | Soft signposts («هلّأ نروح عالوكلاء») are asked for; since 19 Dec they are not enough | W51 opens each story «الخبر الأول: …» | Rewrite to the numbered line |
| 6 | Style guide §4, critic rubric (2 lines) | A [Pause] before a number, even mid-sentence, is "house style"; since 14 Dec it is a fault | Lesson "A figure stays inside its sentence" | Rewrite |
| 7 | Playbook sign-off (17 Dec) | Never name the series at the start; since 21 Dec it is required | The lessons file says the older rule "no longer holds" | Rewrite |
| 8 | `explainer_episode.py` | The 21 Dec series segment never reached the explainer writer | S2E7 has the segment, added after the draft | Add |
| 9 | Playbook, `rank.py` | The opening teases three stories, against one story, one number, one question | The opening check flags several stories | Rewrite |
| 10 | Writer prompt, lessons | «كيشك», against the agreed «كِشِّك» (6 Dec) | `config/pronunciation.yaml`, W50 and W51 scripts | Rewrite |
| 11 | Writer prompt, style guide §4 | The sign-off leaves out the like (29 Nov) | W51's sign-off has it | Rewrite |
| 12 | `visual_standard.md`, `CLAUDE.md` | Face only at the open and sign-off, against `face_mode: openers` (21 Nov) | `config/settings.yaml` | Rewrite |
| 13 | `founder_views.md` | The California view for W47 still goes into every script call | The file says to delete it once published | Remove (kept in git) |

## Medium confidence

| # | Where | What is wrong | Action |
|---|---|---|---|
| 14 | `lessons_editorial.md` "Each story's first sentence is a hook" (14 Dec) | Reads as a ban on the numbered line of 19 Dec | Rewrite: the hook comes after that line |
| 15 | `monetisation_playbook.md`, from Packaging down | More than half the file is publishing, Shorts and breaking-news operations, sent to the episode writer, reviewer and critic every time | Flag: split the file; not in the diff |
| 16 | `critic.py`, the plan, `source_map.py`, `director.py` | No effort is set, so a model change alters the depth without notice (Sonnet 5.5 defaults to high, Sonnet 5.6 to medium) | Flag: set it when the model changes |

## For the founder to decide (not in the diff)

1. **Personal view.** Style guide §7 bans the presenter's opinion on companies or people; the playbook requires «رأي وسام» in
   every episode. **Decided 24 December:** the ban stays for the region's companies and people, inside the view too; an
   opinion on global ones is allowed inside «رأي وسام».
2. **Share prices.** Style guide §7 bans them. The Oracle Short's title was its 61% fall. Suggested: allow a reported past
   move with its source, never a forecast.
3. **Thumbnail A.** The lesson of 23 November pairs two stories with a slash; since W50 the packaging check asks for the
   episode's question. The title prompt also does not say Modern Standard Arabic.
4. **Lessons against the rubric.** The lessons tell the critic to treat a repeat as a major defect; the rubric tells it that
   anything the rubric does not name is not a defect.
5. **Title length.** The plan allows 70 characters; the playbook asks for 50 to 60.
6. **Place of the welcome.** S2E6 tests hook, first fact, then welcome, while every rule still says hook, then welcome.

## What was left alone

The bans on advice and invented figures, the notes about untrusted text, the attribution rules, the official-sources rule,
and the spoken-word examples. These are the show's own standards, or guard against faults that really happened.
