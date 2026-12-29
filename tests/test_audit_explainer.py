"""phase score on an Arabic explainer: the source map and the legal flags, and nothing else (2026-12-29)."""

import json
from datetime import datetime, timezone

import run_pipeline
from pipeline.config import load_settings
from pipeline.models import NewsItem
from pipeline.scripting import second_look, source_map

SCRIPT = "[Section: البداية]\n[Visual: title عنوان]\nجي فورتي تو شركة من أبوظبي. مين بيبني؟\n\n[Section: النهاية]\nمع السلامة."


def _week(tmp_path, monkeypatch, segments=()):
    monkeypatch.setattr(run_pipeline, "ROOT", tmp_path)
    out = tmp_path / "output" / "2026-s9e01-x"
    rev = tmp_path / "reviewed" / out.name
    out.mkdir(parents=True)
    rev.mkdir(parents=True)
    item = NewsItem("G42", "rss", "About G42", "G42 is an Abu Dhabi company.", "https://g42.ai", datetime.now(timezone.utc))
    (out / "items.json").write_text(json.dumps([item.to_dict()]), encoding="utf-8")
    (out / "plan.json").write_text(json.dumps({"language": "ar", "segments": list(segments)}), encoding="utf-8")
    (rev / "script.md").write_text(SCRIPT + "\n", encoding="utf-8")
    (out / "script.md").write_text("نص قديم\n", encoding="utf-8")
    return out, rev, item


def test_an_arabic_explainer_is_checked_against_all_its_items_and_its_script_is_only_read(tmp_path, monkeypatch):
    out, rev, item = _week(tmp_path, monkeypatch)
    seen = {}

    def build(script, sources, model, client, lang="ar", second=None):
        seen.update(script=script, ids=[s.id for s in sources], lang=lang)
        sents = source_map.sentences(script)
        return sents, source_map.SourceMap(sentences=[
            source_map.Attribution(n=1, kind="claim", item_ids=[item.id], support="direct")])
    monkeypatch.setattr(source_map, "build", build)
    monkeypatch.setattr(second_look, "options", lambda cfg: None)
    monkeypatch.setattr("pipeline.budget.anthropic_client", lambda **k: object())
    run_pipeline.phase_score(load_settings(), out)          # no critique.json, a plan without segments
    assert seen == {"script": SCRIPT, "ids": [item.id], "lang": "ar"}      # the reviewed script, every item
    assert (out / "source_map.md").exists() and (out / "legal.md").exists()
    assert (rev / "script.md").read_text(encoding="utf-8") == SCRIPT + "\n"
    assert (out / "script.md").read_text(encoding="utf-8") == "نص قديم\n"
    assert not (out / "critique.json").exists()


def test_a_weekly_episode_still_goes_through_the_critic(tmp_path, monkeypatch):
    out, _, item = _week(tmp_path, monkeypatch, segments=[{"item_ids": ["a"]}])
    assert not run_pipeline._no_script_run(out)
