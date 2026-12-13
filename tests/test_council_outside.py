"""Outside readers (GPT, Gemini, DeepSeek): the founder's name and the channel name never leave in a request,
a missing key or model means "not run", and a failing provider never stops the panel."""
import json

import pytest
import requests

from pipeline.scripting import outside

TERMS = ["Wissam Kishek", "Wissam", "Kishek", "وسام كشك", "وسام", "كشك", "AI This Week", "أسبوع الذكاء الاصطناعي"]


def test_scrub_removes_names_in_both_languages_even_with_diacritics():
    ar = outside.scrub("معكم وسام كِشِّك في أسبوع الذكاء الاصطناعي", TERMS)
    for t in ("وسام", "كشك", "أسبوع الذكاء الاصطناعي"):
        assert t not in ar
    assert outside.scrub("I'm Wissam Kishek on AI This Week", TERMS) == "I'm the host on the show"


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


BODIES = {
    "openai": {"output": [{"type": "reasoning", "summary": []},
                          {"type": "message", "content": [{"type": "output_text", "text": "gpt notes"}]}]},
    "deepseek": {"choices": [{"message": {"content": "ds notes"}}]},
    "gemini": {"candidates": [{"content": {"parts": [{"text": "gemini notes"}]}}]},
}


@pytest.fixture
def keys(monkeypatch):
    for env, _ in outside.PROVIDERS.values():
        monkeypatch.setenv(env, "test-key")


def test_no_model_or_no_key_means_not_run_and_no_call(monkeypatch, keys):
    called = []
    text, status = outside.review("openai", "brief", "script", None, 10, post=lambda *a, **k: called.append(1))
    assert status.startswith("not run") and not called
    monkeypatch.delenv(outside.PROVIDERS["gemini"][0])
    text, status = outside.review("gemini", "brief", "script", "m", 10, post=lambda *a, **k: called.append(1))
    assert status.startswith("not run") and not called


def test_timeout_and_server_error_are_not_run(keys):
    def slow(*a, **k):
        raise requests.Timeout()
    assert outside.review("openai", "b", "s", "m", 10, post=slow)[1] == "not run: timeout"
    assert outside.review("deepseek", "b", "s", "m", 10, post=lambda *a, **k: Resp(500, {}))[1] == "not run: HTTP 500"


@pytest.mark.parametrize("prov", ["openai", "gemini", "deepseek"])
def test_each_provider_gets_the_script_and_returns_its_text(prov, keys):
    sent = {}

    def post(url, headers=None, json=None, timeout=None):
        sent["body"] = json
        return Resp(200, BODIES[prov])
    text, status = outside.review(prov, "brief", "the script body", "m", 10, post=post)
    assert status == "ok" and text.endswith("notes")
    assert "the script body" in str(sent["body"])


def test_run_sends_only_scrubbed_text(keys):
    sent = []

    def post(url, headers=None, json=None, timeout=None):
        sent.append(json)
        return Resp(200, BODIES["openai"])
    outside.review("openai", "brief", outside.scrub("Hi, I'm Wissam Kishek on AI This Week", TERMS), "m", 10, post=post)
    dumped = json.dumps(sent, ensure_ascii=False)
    assert "Wissam" not in dumped and "AI This Week" not in dumped


def test_openai_uses_the_responses_api(keys):
    sent = {}

    def post(url, headers=None, json=None, timeout=None):
        sent.update(url=url, body=json)
        return Resp(200, BODIES["openai"])
    outside.review("openai", "the brief", "the script", "m", 10, post=post)
    assert sent["url"].endswith("/v1/responses")
    assert sent["body"] == {"model": "m", "instructions": "the brief", "input": "the script"}
