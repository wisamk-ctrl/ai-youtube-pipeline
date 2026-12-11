"""The episode's keyword list (founder 2026-12-07)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.publish import keywords as k  # noqa: E402

PLAN = {"tags": ["الإمارات", "كلود", "UAE", "AI agents"], "episode_title_en": "The UAE's Plan for AI Agents",
        "episode_title_ar": "خطة الإمارات", "segments": [
            {"headline_en": "Frontier AI moves on-premises", "headline_ar": "الذكاء الاصطناعي المتقدّم بيدخل عندك"},
            {"headline_en": "Nvidia under oath", "headline_ar": "خطة الإمارات: تمانين ألف موظف ووكلاء أذكياء جدد اليوم"}]}

SUGGEST = {"UAE": ["uae ai", "uae news"], "AI agents": ["ai agents explained"], "Nvidia": ["nvidia stock"],
           "الإمارات": ["الإمارات اليوم"], "الذكاء الاصطناعي": ["الذكاء الاصطناعي 2026", "الذكاء الاصطناعي شرح"],
           "ذكاء اصطناعي": ["ذكاء اصطناعي مجاني"]}


def fake(term, lang, region):
    return SUGGEST.get(term, ["something else"])


def test_seeds_are_the_episodes_terms_per_language_without_sentences():
    s = k.seeds(PLAN)
    assert s["en"][:2] == ["UAE", "AI agents"] and "Nvidia" in s["en"] and "The UAE" not in s["en"]
    assert "كلود" in s["ar"] and "الذكاء الاصطناعي" in s["ar"]
    assert not any(len(t.split()) > 4 for t in s["ar"])          # a whole headline is not a search


def test_a_term_is_searched_only_when_a_suggestion_starts_with_it():
    res = k.check({"en": ["UAE", "Nvidia oath"]}, ["AE", "SA"], fake, pause=0)
    uae, oath = res["en"]
    assert uae["searched"] and uae["interest"] == 4 and uae["regions"] == ["AE", "SA"]
    assert not oath["searched"] and oath["answered"]


def test_the_report_gives_tags_hashtags_spelling_and_a_title_check():
    res = k.check(k.seeds(PLAN), ["AE"], fake, pause=0)
    text = k.report(res, PLAN, "2026-W49")
    assert "**UAE**" in text and "carries UAE" in text and "#الذكاء_الاصطناعي" in text
    assert "«الذكاء الاصطناعي» 2 vs «ذكاء اصطناعي» 1 → use «الذكاء الاصطناعي»" in text


def test_no_answer_is_said_not_guessed():
    res = k.check({"en": ["UAE"]}, ["AE"], lambda *a: [], pause=0)
    assert "did not answer" in k.report(res, PLAN, "2026-W49")


def test_whole_words_only_and_no_section_without_a_title():
    res = k.check({"en": ["Frontier AI"], "ar": ["كلود"]}, ["AE"],
                  lambda t, l, g: ["frontier airlines", "كلوديا", "كلودا الشمالي"], pause=0)
    assert not res["en"][0]["searched"] and not res["ar"][0]["searched"]
    res = k.check({"en": ["UAE"], "ar": ["الإمارات"]}, ["AE"], fake, pause=0)
    text = k.report(res, {"episode_title_en": "UAE plan"}, "2026-W49-en")
    assert "### English" in text and "### Arabic" not in text and "at most 20" in text


def test_title_notes_say_when_the_searched_term_comes_late_or_the_title_runs_long():
    """Channel strategy 2026-12-06: the keyword in the first 40 characters, about 60 in all. Notes only."""
    assert k.title_notes("The UAE's Plan for AI Agents", ["UAE"]) == []
    late = "What a very long week of announcements means for teams in the UAE"
    notes = k.title_notes(late, ["UAE"])
    assert any("65 characters" in n for n in notes) and any("«UAE» starts at character 63" in n for n in notes)
    assert k.title_notes("Short title", []) == []                 # no searched term: the report already says so


def test_the_report_carries_the_notes_on_the_written_post_when_the_week_has_one():
    res = k.check(k.seeds(PLAN), ["AE"], fake, pause=0)
    assert "LinkedIn and Facebook post" not in k.report(res, PLAN, "2026-W49")
    plan = {**PLAN, "linkedin_post_en": "New episode is out! {url} #AI #UAE #GCC #Tech"}
    text = k.report(res, plan, "2026-W49")
    assert "LinkedIn and Facebook post: the first 140 characters announce an episode" in text and "4 hashtags" in text
