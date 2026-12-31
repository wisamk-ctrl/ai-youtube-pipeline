"""What viewers in the other language see of an episode, and its search tags (2026-12-31, W52 Arabic)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.config import load_settings  # noqa: E402
from pipeline.publish.description import DESC_LIMIT, localizations, mark_arabic, video_tags  # noqa: E402
from scripts.apply_reviewed import apply_meta  # noqa: E402

CFG = load_settings()
W52 = "US Congress tightens AI chip exports and remote access, and Trump says he will sign it"


def test_a_long_title_that_already_says_arabic_is_never_cut_inside_a_word():
    assert mark_arabic(f"AI Week (Arabic): {W52}") == "AI Week (Arabic): US Congress tightens AI chip exports and remote access"
    assert mark_arabic("Short title (Arabic)") == "Short title (Arabic)"


def test_the_english_description_of_an_arabic_episode_carries_the_english_editions_hashtags():
    plan = {"episode_title_en": W52, "hashtags": ["#الخليج"], "hashtags_en": ["#AIChips", "#NVIDIA", "#الخليج"]}
    assert localizations(plan, [], CFG)["en"]["description"].endswith("\n\n#AIChips #NVIDIA")
    plan.pop("hashtags_en")
    assert localizations(plan, [], CFG)["en"]["description"].endswith("#AI #AINews #ArtificialIntelligence")


def test_a_long_source_list_never_pushes_the_hashtags_out():
    src = [{"title": f"Story {i} " + "x" * 80, "url": f"https://example.com/{i}"} for i in range(80)]
    d = localizations({"episode_title_en": W52}, src, CFG)["en"]["description"]
    assert len(d) <= DESC_LIMIT and d.endswith("#ArtificialIntelligence")


def test_the_arabic_description_of_an_english_episode_carries_arabic_hashtags():
    d = localizations({"episode_title_ar": "عنوان", "hashtags_ar": ["#الخليج"]}, [], CFG, lang="en")["ar"]["description"]
    assert d.endswith("#الخليج")


def test_the_plan_gets_the_other_editions_hashtags_up_to_their_limit(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for week, tags in {"2026-W52": ["#الخليج"], "2026-W52-en": ["#A", "#B", "#C", "#D"]}.items():
        (tmp_path / "reviewed" / week).mkdir(parents=True)
        (tmp_path / "reviewed" / week / "meta.yaml").write_text(json.dumps({"hashtags": tags}), encoding="utf-8")
        (tmp_path / "output" / week).mkdir(parents=True)
        (tmp_path / "output" / week / "plan.json").write_text("{}", encoding="utf-8")
    apply_meta("2026-W52")
    apply_meta("2026-W52-en")
    plan = lambda w: json.loads((tmp_path / "output" / w / "plan.json").read_text(encoding="utf-8"))  # noqa: E731
    assert plan("2026-W52")["hashtags_en"] == ["#A", "#B", "#C"]
    assert plan("2026-W52-en")["hashtags_ar"] == ["#الخليج"]


def test_search_tags_carry_the_story_and_no_company_it_does_not_name():
    plan = {"episode_title_ar": "رقائق الذكاء الاصطناعي", "cold_open_hook_en": "Claude and OpenAI",
            "hashtags": ["#رقائق_الذكاء_الاصطناعي", "#إنفيديا"], "tags": ["HUMAIN"]}
    tags = video_tags(plan, CFG, "ar")
    assert tags[:3] == ["HUMAIN", "رقائق الذكاء الاصطناعي", "إنفيديا"]
    assert "Claude" in tags and "OpenAI" in tags
    assert "ChatGPT" not in tags and "Gemini" not in tags
