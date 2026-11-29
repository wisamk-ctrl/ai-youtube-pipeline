"""The founder's rules as a checklist (pipeline/scripting/rules.py): every lesson in config/lessons_editorial.md
is a line a reviewer must answer for each script, so a note given once does not have to be given twice."""
from types import SimpleNamespace as NS

from pipeline.scripting import rules

MD = """# Lessons

Intro text that is not a rule.

1. **A name is said once.** W45 voiced it twice.
   Write the Arabic form with the Latin in braces.
2. **No English in brackets.** They are read aloud.

- **One introduction per episode (founder, W48-en, 2026-11-29).** The welcome is said once.
  No second greeting.
- **Ask for a like, not a Hype (founder, W48-en, 2026-11-29).** The word "Hype" is not used.
"""
SCRIPT = "[Face]\nMira has a launch date.\n\nHi everyone, welcome to AI This Week. I'm Wissam.\n\nGive it a Hype."


def test_every_lesson_in_the_file_becomes_one_rule():
    rs = rules.parse(MD)
    assert [r.id for r in rs] == ["1", "2", "one-introduction-per-episode", "ask-for-a-like-not"]
    assert rs[0].title == "A name is said once." and "Latin in braces" in rs[0].text
    assert rs[2].title == "One introduction per episode" and "No second greeting" in rs[2].text
    wrapped = rules.parse("- **Thumbnail words: a plain fact (YouTube's own, founder\n  2026-11-23).** Two words.\n  No metaphor.\n")
    assert [(r.id, r.title) for r in wrapped] == [("thumbnail-words-a-plain-fact", "Thumbnail words: a plain fact")]
    assert "No metaphor." in wrapped[0].text
    real = rules.load()
    assert any(r.id.startswith("thumbnail-words") for r in real)
    assert len(real) >= 20 and len({r.id for r in real}) == len(real)          # ids are unique in the real file
    assert any("Hype" in r.text for r in real)


class Client:
    def __init__(self, answers, stop="end_turn", boom=None):
        self.answers, self.stop, self.boom, self.calls = answers, stop, boom, []
        self.messages = NS(parse=self.parse)

    def parse(self, **kw):
        self.calls.append(kw)
        if self.boom:
            raise self.boom
        return NS(stop_reason=self.stop, parsed_output=rules.Answers(rules=self.answers), usage=None)


def A(i, verdict, quote="", fix=""):
    return rules.Answer(id=i, verdict=verdict, quote=quote, fix=fix)


def test_the_reviewer_answers_for_every_rule_and_code_checks_what_it_quotes():
    c = Client([A("1", "pass"), A("2", "na"),
                A("one-introduction-per-episode", "fail", "Hi everyone, welcome to AI This Week.", "Cut the second welcome."),
                A("ask-for-a-like-not", "fail", "give it a hype!", "Say like."), A("made-up-rule", "fail", "x", "y")])
    rep = rules.check(SCRIPT, rules.parse(MD), "opus", c, "en")
    assert rep.ran and [f.id for f in rep.fails] == ["one-introduction-per-episode", "ask-for-a-like-not"]
    assert rep.unchecked == [] and rep.passed == 1 and rep.na == 1
    assert all(f.located for f in rep.fails)                       # case and punctuation aside, both quotes are in the script
    kw = c.calls[0]
    assert kw["model"] == "opus" and kw["output_config"] == {"effort": "high"} and "English" in kw["system"]
    text = kw["messages"][0]["content"]
    assert "[one-introduction-per-episode] One introduction per episode" in text and "Give it a Hype." in text
    c = Client([A("1", "fail", "a sentence that is not in the script at all", "fix")])
    rep = rules.check(SCRIPT, rules.parse(MD), "opus", c, "en")
    assert rep.fails[0].located is False and rep.unchecked == ["2", "one-introduction-per-episode", "ask-for-a-like-not"]


def test_the_report_and_the_instruction_for_the_rewrite():
    c = Client([A("1", "pass"), A("2", "pass"), A("ask-for-a-like-not", "fail", "Give it a Hype.", "Say like.")])
    rep = rules.check(SCRIPT, rules.parse(MD), "opus", c, "en")
    md = rules.render_md(rep)
    assert md.startswith("# Rules check") and "⚠️ **1 rule broken**" in md and "1 not checked" in md
    assert "Ask for a like, not a Hype" in md and "Give it a Hype." in md and "Say like." in md
    ins = rules.as_instruction(rep)
    assert "Ask for a like, not a Hype" in ins and "Say like." in ins and "Give it a Hype." in ins
    clean = rules.check(SCRIPT, rules.parse(MD)[:1], "opus", Client([A("1", "pass")]), "en")
    assert "✅ **All 1 rules kept**" in rules.render_md(clean) and rules.as_instruction(clean) == ""


def test_an_outage_is_reported_and_never_stops_the_script():
    rep = rules.check(SCRIPT, rules.parse(MD), "opus", Client([], boom=RuntimeError("529")), "en")
    assert rep.ran is False and rep.fails == [] and "did not run" in rules.render_md(rep) and "529" in rules.render_md(rep)
    rep = rules.check(SCRIPT, rules.parse(MD), "opus", Client([], stop="refusal"), "en")
    assert rep.ran is False and "refusal" in rep.why


def test_the_settings_turn_the_checklist_on_with_one_rewrite():
    import yaml
    cfg = yaml.safe_load((rules.ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    assert rules.options(cfg) == {"model": cfg["scripting"]["model"], "revise": True}
    assert rules.options({"scripting": {"model": "m"}}) is None
