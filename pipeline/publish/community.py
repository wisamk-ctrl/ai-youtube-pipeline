"""The weekly YouTube community poll kit (founder 2026-12-07, from the per-channel strategy: "Thursday poll: which
story leads Sunday").

YouTube offers apps no way to create community posts, so this hands the founder a ready poll every Thursday, on a
GitHub issue: the question in English and Arabic and four options, taken from the week's biggest stories in the news
watch (data/news_watch.json: the stories it flagged, ranked by how many outlets carried them). Each option links its
sources so it can be checked before posting. The founder may reword or swap any option."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

OPTIONS = 4            # within YouTube's poll limit
OPTION_CHARS = 60      # kept short: a poll option is a single line

import re

# The story is about the region when a headline names it (an item's `region` is its outlet's, not the story's).
REGION = re.compile(r"\b(UAE|Emirat\w*|Dubai|Abu Dhabi|Saudi\w*|Riyadh|KSA|Qatar\w*|Doha|Bahrain\w*|Kuwait\w*|"
                    r"Oman\w*|Gulf|GCC|Middle East|MENA|Egypt\w*|Cairo|Jordan\w*|Amman|Lebanon|Morocc\w*|"
                    r"T[uü]rki?y?e?\w*|Turkey|Turkish|Arab\w*|G42|HUMAIN|GITEX)\b|الإمارات|السعودية|الخليج|مصر|الأردن",
                    re.I)

# The show is about AI: a story whose headlines never name AI or its makers is not a poll option (2026-12-07: an F-16
# crash in the Middle East was among the week's biggest flagged stories).
AI = re.compile(r"\b(AI|A\.I\.|artificial intelligence|agent\w*|model\w*|LLM\w*|chip\w*|GPU\w*|data cent\w*|"
                r"inference|OpenAI|ChatGPT|Anthropic|Claude|Gemini|DeepMind|Nvidia|Groq|xAI|Grok|DeepSeek|Mistral|"
                r"Copilot|Llama|robot\w*|semiconductor\w*|G42|HUMAIN)\b|الذكاء الاصطناعي", re.I)

QUESTION_EN = "Which story should lead Sunday's episode?"
QUESTION_AR = "أي خبر نبدأ فيه حلقة الأحد؟"


def short(title: str, limit: int = OPTION_CHARS) -> str:
    """A headline cut to a poll option at a word boundary, without a dangling source tag."""
    t = " ".join(title.replace("Exclusive-", "").split())
    for sep in (" | ", " - ", " — "):
        t = t.split(sep)[0]
    if len(t) <= limit:
        return t
    cut = t[:limit - 1].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def candidates(now: datetime, days: int = 6, n: int = OPTIONS) -> list[dict[str, Any]]:
    """The week's biggest flagged stories: [{title, option, outlets, links}], most outlets first."""
    from pipeline.ingestion import news_watch as nw
    flagged = {k for k, v in nw.load().get("items", {}).items() if v.get("flagged")}
    items = [i for i in nw.kept_items(now - timedelta(days=days)) if i.id in flagged]
    stories = []
    for c in nw.clusters(items):
        if not any(AI.search(i.title) for i in c):
            continue
        lead = max(c, key=lambda i: i.score)
        outlets = {i.source for i in c}
        links = list(dict.fromkeys(i.url for i in sorted(c, key=lambda i: -i.score) if i.url))[:1]
        regional = any(REGION.search(i.title) for i in c)
        stories.append({"title": lead.title, "option": short(lead.title), "outlets": len(outlets), "links": links,
                        "score": lead.score, "regional": regional})
    stories.sort(key=lambda s: (s["outlets"], s["score"]), reverse=True)
    picked = stories[:n]
    if stories and not any(s["regional"] for s in picked):   # the show leads with the region: keep its biggest story
        local = next((s for s in stories if s["regional"]), None)
        if local:
            picked = [*picked[:n - 1], local]
    return picked


def kit(stories: list[dict[str, Any]], day: str) -> str:
    """The issue body: the poll ready to paste, the sources behind each option, and how to post it."""
    if not stories:
        return f"**Community poll, {day}**\n\nThe news watch flagged no big story this week: no poll suggested."
    opts = "\n".join(f"{i}. {s['option']}" for i, s in enumerate(stories, 1))
    src = "\n".join(f"{i}. **{s['title']}** ({s['outlets']} outlets): " + " · ".join(s["links"])
                    for i, s in enumerate(stories, 1))
    return f"""**Community poll, {day}: ready to post**

Question (English, then Arabic on a second line):
```
{QUESTION_EN}
{QUESTION_AR}
```
Options:
```
{opts}
```

**Check before posting:** each option comes from the week's biggest stories in the news watch, ranked by how many
outlets carried them. Reword, translate or swap any option; drop one that is not right for the show.

<details><summary>Sources for each option</summary>

{src}
</details>

**How to post (about a minute):** YouTube app → **Create (+)** → **Post** → **Poll** → paste the question and the
options → **Post**. Or YouTube Studio on the web → **Create** → **Create post** → **Poll**.
The result tells us what viewers want first on Sunday; mention it in the episode when it fits.

YouTube gives apps no way to post this, so the last tap is yours."""
