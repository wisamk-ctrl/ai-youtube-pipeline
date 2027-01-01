"""Every video explains the meaning in simple terms (founder 2027-01-01)."""
from pathlib import Path
from types import SimpleNamespace

from pipeline import breaking, breaking_ar, explainer, explainer_episode
from pipeline.scripting import prompts, rules, translate


def test_every_writer_and_both_critics_carry_the_rule():
    for text in (breaking.SYSTEM, explainer.SYSTEM):
        assert breaking.MEANING.strip() in text
    for text in (breaking_ar.SYSTEM, prompts.WRITER_SYSTEM, translate.SYSTEM, explainer_episode.SYSTEM):
        assert "meaning in simple terms, always" in text
    assert "what it means for an ordinary person" in prompts.REVIEWER_SYSTEM
    for f in ("critic_rubric.md", "critic_rubric_en.md"):
        assert "what they mean for an ordinary person" in Path("config", f).read_text(encoding="utf-8")
    assert "اشرح المعنى بكلام بسيط" in Path("config/style_guide.md").read_text(encoding="utf-8")
    assert any("Explain the meaning in simple terms" in str(r) for r in rules.load())


def _run(monkeypatch, verdicts):
    line = breaking.Line(text="OpenAI fixed a bug.", visual="title: Fixed", sources=["a"])
    asked = []

    def draft(items, library, model, client, feedback="", *a):
        asked.append(feedback)
        return breaking.Draft.model_construct(newsworthy=True, title="t", hook="h", lines=[line, line], event_date="", question="q?")
    monkeypatch.setattr(breaking, "draft", draft)
    monkeypatch.setattr(breaking, "mechanical", lambda *a: [])
    monkeypatch.setattr(breaking, "verdict", lambda *a: verdicts.pop(0))
    from pipeline.scripting import second_look
    monkeypatch.setattr(second_look, "options", lambda cfg: None)
    return breaking.make([], {}, SimpleNamespace(), []), asked


def test_an_unclear_draft_is_sent_back_with_plain_words(monkeypatch):
    bad = breaking.Verdict(unsupported=[], unclear=[1], meaning_missing=True, unclear_notes="Say who it touched.")
    d, asked = _run(monkeypatch, [bad, breaking.Verdict(unsupported=[])])
    assert d and len(asked) == 2
    assert "not clear to someone outside tech" in asked[1] and "everyday words" in asked[1] and "Say who it touched." in asked[1]


def test_a_true_story_is_not_dropped_for_its_wording(monkeypatch):
    bad = lambda: breaking.Verdict(unsupported=[], meaning_missing=True)
    d, asked = _run(monkeypatch, [bad(), bad()])
    assert d and "Still unclear to someone outside tech" in d._checks


def test_a_false_line_still_drops_it(monkeypatch):
    bad = lambda: breaking.Verdict(unsupported=[1])
    d, _ = _run(monkeypatch, [bad(), bad()])
    assert d is None
