"""The panel runs after every episode script is written (Arabic script phase, English translate phase, explainer
episodes), in the script's own language, and a failure there never stops the phase."""
from pathlib import Path

from pipeline.scripting import council

ROOT = Path(__file__).resolve().parents[1]


def test_run_safely_picks_the_language_and_reads_script_md(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(council, "run", lambda script, out, cfg, lang, **k: seen.append((script, lang)))
    (tmp_path / "script.md").write_text("مرحبا بكم\n", encoding="utf-8")
    council.run_safely(tmp_path, {})
    council.run_safely(tmp_path, {}, script="Hello there")
    assert seen == [("مرحبا بكم", "ar"), ("Hello there", "en")]


def test_run_safely_never_raises(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("network down")
    monkeypatch.setattr(council, "run", boom)
    assert council.run_safely(tmp_path, {}, script="x") is None
    assert council.run_safely(tmp_path / "missing", {}) is None      # no script.md


def test_every_episode_path_calls_the_panel():
    rp = (ROOT / "run_pipeline.py").read_text(encoding="utf-8")
    body = lambda name: rp.split(f"def {name}(")[1].split("\ndef ")[0]
    assert "council.run_safely(" in body("phase_script") and "council.run_safely(" in body("phase_translate")
    ex = (ROOT / "pipeline" / "explainer_episode.py").read_text(encoding="utf-8")
    assert "council.run_safely(" in ex.split("def _save(")[1].split("\ndef ")[0]


def test_review_issue_shows_the_council_verdict():
    wf = (ROOT / ".github" / "workflows" / "weekly.yml").read_text(encoding="utf-8")
    assert "council.md" in wf and "Council verdict" in wf


def test_the_script_steps_pass_the_outside_readers_keys():
    for wf in ("weekly.yml", "explainer-scripts.yml"):
        text = (ROOT / ".github" / "workflows" / wf).read_text(encoding="utf-8")
        for key in ("OPENAI_API_KEY", "GEMINI_API_KEY", "DEEPSEEK_API_KEY"):
            assert f"{key}: ${{{{ secrets.{key} }}}}" in text, (wf, key)
