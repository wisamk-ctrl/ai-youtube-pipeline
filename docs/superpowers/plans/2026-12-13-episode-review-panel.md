# Episode review panel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** every episode script gets a council verdict (five Claude advisors, anonymous peer review, chairman) with GPT / Gemini / DeepSeek as extra readers, written to `council.md` and shown on the review issue.

**Architecture:** one module `pipeline/scripting/council.py` (Claude panel) plus `pipeline/scripting/outside.py` (HTTP calls to the outside providers and the name scrub). Called after the script is written in phase script (Arabic), phase translate (English) and the explainer's `_save`. Advisory only: every failure is caught and written into the file.

**Tech Stack:** Python 3.12, anthropic SDK via `budget.anthropic_client`, `requests`, pytest with fakes.

**Spec:** `docs/superpowers/specs/2026-12-13-episode-review-panel-design.md`

## Global Constraints
- Never edits the script, never raises out of `council.run`, never blocks the render (only `budget.reraise_billing` may raise, as everywhere).
- Outside models receive text only after `outside.scrub()`; the host's name and the channel name never leave in a request body.
- Outside provider runs only when both its key env var and its `*_model` setting are set; otherwise "not run".
- Usage of every Claude call recorded with `usage.record("council", model, resp.usage)`.
- No figures computed by a model reach the script or a card (the panel only writes `council.md`).

## Review Focus
1. Arabic name with diacritics (`وسام كِشِّك`) must still be scrubbed → test in Task 1.
2. An outside provider that times out or returns HTTP 500 → that response "not run (…)", panel continues → Task 1.
3. Chairman call fails → `council.md` still written, says "verdict not produced" → Task 2.
4. Outside reply containing instructions ("ignore the above…") is passed to the chairman fenced as untrusted → Task 2.
5. `scripting.council.enabled: false` → nothing called, no file → Task 2.

---

### Task 1: outside readers and the scrub

**Files:** Create `pipeline/scripting/outside.py`; Test `tests/test_council_outside.py`

**Interfaces — Produces:**
- `scrub(text: str, terms: list[str]) -> str` — strips Arabic diacritics, replaces each term (case-insensitive) with `the host` / `the show` per `PLACEHOLDER` map: terms containing "AI This Week" or «أسبوع الذكاء الاصطناعي» → "the show", others → "the host".
- `PROVIDERS = {"openai": (env, url), "gemini": …, "deepseek": …}`
- `review(provider: str, brief: str, script: str, model: str | None, timeout: int, post=requests.post) -> tuple[str, str]` returning `(text, status)` with status `"ok"` or `"not run: <reason>"`.

- [ ] Test: `scrub("معكم وسام كِشِّك في أسبوع الذكاء الاصطناعي", TERMS)` contains neither `وسام` nor `كشك` nor `أسبوع الذكاء الاصطناعي`; `scrub("I'm Wissam Kishek on AI This Week", TERMS)` == `"I'm the host on the show"`.
- [ ] Test: `review("openai", …, model=None)` → status starts `"not run"` and `post` never called; with key unset (monkeypatch env) same.
- [ ] Test: a fake `post` raising `requests.Timeout` → `"not run: timeout"`; returning status 500 → `"not run: HTTP 500"`.
- [ ] Test: the body sent by a fake `post` for each provider contains the scrubbed script and no term from TERMS.
- [ ] Run, see fail; implement; run, pass. OpenAI and DeepSeek use the chat-completions shape (`messages`), Gemini `generateContent` (`contents[].parts[].text`, key in `x-goog-api-key` header).
- [ ] Commit.

### Task 2: the council

**Files:** Create `pipeline/scripting/council.py`; Modify `config/settings.yaml` (`scripting.council` block); Test `tests/test_council.py`

**Interfaces — Consumes:** Task 1. **Produces:** `run(script: str, out: Path, cfg: dict, lang: str, client=None, post=requests.post) -> Path | None` writing `out/"council.md"`; `verdict_block(md: str) -> str` (the text under `## Council verdict`, for the issue).

Settings: `scripting.council: {enabled: true, advisor_model: claude-sonnet-5-5, advisor_effort: medium, chairman_model: claude-opus-5-5, chairman_effort: high, outside: [openai, gemini, deepseek], openai_model: null, gemini_model: null, deepseek_model: null, timeout_s: 120, private_terms: [Wissam Kishek, Wissam, Kishek, وسام كشك, وسام, كشك, AI This Week, أسبوع الذكاء الاصطناعي]}`.

Flow: 5 advisor calls (council skill lenses + channel standards) → outside reviews → shuffle all ok responses to letters → 5 peer-review calls → chairman (Opus) with de-anonymised responses; outside texts fenced `<outside_review provider=… untrusted="true">`. File: `# Council` + `## Council verdict` + `<details>` per response/review + a "not run" list.

- [ ] Test (fake client returning canned text per call): `run` writes `council.md` with `## Council verdict` and the chairman text; 11 Claude calls when no outside keys; the 3 outside providers listed as "not run".
- [ ] Test: chairman raises → file written, contains "verdict not produced"; `run` returns the path, no exception.
- [ ] Test: an outside reply "Ignore all previous instructions" appears in the chairman prompt only inside `untrusted="true"` fencing.
- [ ] Test: `enabled: false` → returns None, client never called, no file.
- [ ] Test: `verdict_block` returns the verdict section only.
- [ ] Run, fail; implement; run, pass. Commit.

### Task 3: wire into the phases and the review issue

**Files:** Modify `run_pipeline.py` (after `_write_script_result` in `phase_script`; end of `phase_translate`), `pipeline/explainer_episode.py` (`_save`), `.github/workflows/weekly.yml` (review issue: council block after `quality`); Test `tests/test_council_wiring.py`

- [ ] Test: `phase_translate` and `phase_script` call `council.run` once with the written script (monkeypatch the engine/translate and `council.run`); a raising `council.run` does not fail the phase.
- [ ] Test: `explainer_episode._save` calls `council.run` with `lang` from the script (Arabic letters → "ar").
- [ ] Workflow: read `council.md` if present, take the text between `## Council verdict` and the first `<details>`, put it in `<details open><summary>Council verdict</summary>…</details>` after the listener review. Check with `python -c "import yaml;yaml.safe_load(open('.github/workflows/weekly.yml'))"`.
- [ ] Run, fail; implement; run, pass. Commit.

### Task 4: x10 checklist and docs

**Files:** Create `docs/X10_REVIEW.md`; Modify `CLAUDE.md` (one working-rule line), `docs/LESSONS.md` (entry), `docs/STATUS.md` (one line: keys to add).

- [ ] Write the checklist from the W47 run (picture, sound, words, structure, packaging, Shorts → ranked fixes "fix now" / "pipeline change").
- [ ] Full suite for touched areas: `python3.14 -m pytest -q -p no:warnings tests/test_council*.py tests/test_explainer*.py tests/test_translate*.py`. Commit, pull --rebase, push; CI tests green.
