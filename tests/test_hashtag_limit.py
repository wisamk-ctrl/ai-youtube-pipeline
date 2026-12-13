# Founder 2026-12-13 (W50): "search top hashtags and include them this time". A week's meta.yaml may carry more than
# the channel's three (hashtag_limit); YouTube still shows the first three above the title.
import json
import yaml
from pipeline.publish import description as d
import scripts.apply_reviewed as ar

TAGS = ["#AI", "#UAE", "#DataCenter", "#AIAgents", "#ArtificialIntelligence", "#NVIDIA", "#TechNews", "#Cybersecurity", "#AINews"]


def test_a_weeks_hashtag_limit_lets_more_tags_into_the_description():
    out = d.build_description({"cold_open_hook_en": "Hook.", "hashtags": TAGS, "hashtag_limit": 9}, [],
                              {"publish": {"hashtag_limit": 3}}, lang="en")
    assert out.rstrip().endswith(" ".join(TAGS))
    short = d.build_description({"cold_open_hook_en": "Hook.", "hashtags": TAGS}, [], {"publish": {"hashtag_limit": 3}}, lang="en")
    assert short.rstrip().endswith("#AI #UAE #DataCenter")


def test_the_limit_in_meta_yaml_reaches_the_plan(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "reviewed" / "w").mkdir(parents=True)
    (tmp_path / "output" / "w").mkdir(parents=True)
    (tmp_path / "reviewed" / "w" / "meta.yaml").write_text(yaml.safe_dump({"hashtags": TAGS, "hashtag_limit": 9}))
    (tmp_path / "output" / "w" / "plan.json").write_text("{}")
    ar.apply_meta("w")
    plan = json.loads((tmp_path / "output" / "w" / "plan.json").read_text())
    assert plan["hashtag_limit"] == 9 and plan["hashtags"] == TAGS
