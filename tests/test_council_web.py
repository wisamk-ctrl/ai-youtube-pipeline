"""Outside readers' failover (founder 2026-12-14): a cheap key check, and when an API reader is "not run" the same
scrubbed prompt goes to that provider's web chat in a session (Chrome); the reply is added to council.md."""
from pathlib import Path

from pipeline.scripting import council, outside

ROOT = Path(__file__).resolve().parents[1]
CFG = {"scripting": {"council": {"outside": ["openai", "gemini", "deepseek"], "openai_model": "m1",
                                 "gemini_model": "m2", "deepseek_model": "", "timeout_s": 30,
                                 "private_terms": ["Wissam Kishek", "Wissam", "AI This Week"]}}}


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


def test_check_reports_each_provider_with_a_tiny_prompt(monkeypatch):
    for env, _ in outside.PROVIDERS.values():
        monkeypatch.setenv(env, "test-key")
    sent = []

    def post(url, headers, json, timeout):
        sent.append(json)
        if "openai" in url:
            return Resp(429, {"error": {"code": "insufficient_quota", "message": "You exceeded your quota."}})
        return Resp(200, {"candidates": [{"content": {"parts": [{"text": "OK"}]}}]})

    got = outside.check(CFG["scripting"]["council"], post=post)
    assert got["gemini"] == "ok"
    assert got["openai"].startswith("not run: HTTP 429") and "insufficient_quota" in got["openai"]
    assert got["deepseek"] == "not run: no deepseek_model in settings"
    assert len(sent) == 2 and all(len(str(b)) < 600 for b in sent)       # a ping, not a script


def test_web_prompt_is_the_scrubbed_brief_and_script(tmp_path):
    (tmp_path / "script.md").write_text("Hi, I'm Wissam Kishek and this is AI This Week.\n", encoding="utf-8")
    text = council.web_prompt(tmp_path, CFG)
    assert "Wissam" not in text and "AI This Week" not in text
    assert "the host" in text and "the show" in text
    assert "independent reviewer" in text and text.index("independent reviewer") < text.index("the host")


def test_add_web_reply_appends_once_per_provider_and_keeps_the_verdict(tmp_path):
    md = tmp_path / "council.md"
    md.write_text("# Council (en)\n\n## Council verdict\n\nKeep it.\n\n**Not run:**\n- openai: not run: HTTP 429\n",
                  encoding="utf-8")
    council.add_web_reply(tmp_path, "openai", "First reply.")
    council.add_web_reply(tmp_path, "openai", "Second reply.")
    council.add_web_reply(tmp_path, "deepseek", "DS reply.")
    text = md.read_text(encoding="utf-8")
    assert text.count("## Outside readers (web)") == 1
    assert "Second reply." in text and "First reply." not in text and "DS reply." in text
    assert "not in the chairman's verdict" in text
    assert council.verdict_block(text).strip().startswith("Keep it.")
    assert "Second reply." not in council.verdict_block(text)


def test_add_web_reply_needs_a_council_md(tmp_path):
    assert council.main(["--add-web-reply", str(tmp_path), "openai", str(tmp_path / "r.txt")]) == 2


def test_cli_web_prompt_and_add_reply(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("pipeline.config.load_settings", lambda: CFG)
    (tmp_path / "script.md").write_text("Wissam says hello.\n", encoding="utf-8")
    assert council.main(["--web-prompt", str(tmp_path)]) == 0
    assert "the host says hello" in capsys.readouterr().out
    (tmp_path / "council.md").write_text("# Council (en)\n\n## Council verdict\n\nOk.\n", encoding="utf-8")
    (tmp_path / "r.txt").write_text("Web notes.", encoding="utf-8")
    assert council.main(["--add-web-reply", str(tmp_path), "deepseek", str(tmp_path / "r.txt")]) == 0
    assert "Web notes." in (tmp_path / "council.md").read_text(encoding="utf-8")


def test_council_workflow_can_run_the_key_check_alone():
    wf = (ROOT / ".github" / "workflows" / "council.yml").read_text(encoding="utf-8")
    assert "--check" in wf and "check_only" in wf


def test_x10_checklist_has_the_chrome_failover_step():
    doc = (ROOT / "docs" / "X10_REVIEW.md").read_text(encoding="utf-8")
    assert "--web-prompt" in doc and "--add-web-reply" in doc and "Chrome" in doc
