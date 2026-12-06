from pathlib import Path

import pytest
import yaml

from pipeline.video import eleven_tts as e


class _Http:
    def __init__(self, left=100000, today=0):
        self.left, self.today = left, today

    def get(self, url, timeout, headers, params=None):
        class R:
            pass
        r = R()
        if "subscription" in url:
            r.json = lambda: {"character_limit": 131000, "character_count": 131000 - self.left}
        else:
            r.json = lambda: {"usage": {"All": [self.today]}}
        return r


CFG = {"video": {"elevenlabs": {"max_chars_per_run": 5000, "daily_cap": 20000}}}


def test_sentences():
    assert e.sentences("أول جملة. تاني جملة؟ وتالت!") == ["أول جملة.", "تاني جملة؟", "وتالت!"]


def test_budget_allows_a_small_run(monkeypatch):
    monkeypatch.delenv("ELEVEN_APPROVED_CHARS", raising=False)
    e.budget_check(1200, CFG, "k", http=_Http())


def test_budget_stops_a_big_run_until_approved(monkeypatch):
    monkeypatch.delenv("ELEVEN_APPROVED_CHARS", raising=False)
    with pytest.raises(e.BudgetStop, match="9,000"):
        e.budget_check(9000, CFG, "k", http=_Http())
    monkeypatch.setenv("ELEVEN_APPROVED_CHARS", "9000")
    e.budget_check(9000, CFG, "k", http=_Http())


def test_budget_stops_past_the_daily_cap_and_the_balance(monkeypatch):
    monkeypatch.delenv("ELEVEN_APPROVED_CHARS", raising=False)
    with pytest.raises(e.BudgetStop, match="daily limit"):
        e.budget_check(3000, CFG, "k", http=_Http(today=18000))
    with pytest.raises(e.BudgetStop, match="left"):
        e.budget_check(3000, CFG, "k", http=_Http(left=1000))


def test_a_one_word_fix_voices_one_sentence(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(e, "budget_check", lambda chars, cfg, key: spent.append(chars))
    monkeypatch.setattr(e, "join_mp3", lambda parts, dest: (dest.write_bytes(b"x"), 3.0)[1])
    spent, voiced = [], []

    def speak(text, voice, key, settings, previous_text="", next_text=""):
        voiced.append(text)
        return b"mp3", 1.0, [{"word": "w", "start": 0.0, "end": 0.5}]

    publish = lambda files, tag: {f.name: f"https://r/{f.name}" for f in files}
    cfg = {"video": {"elevenlabs": {}}}
    dest = tmp_path / "2026-W50" / "voice.yaml"
    dest.parent.mkdir()
    first = [{"id": "01-voice", "text": "جملة أولى. جملة تانية. جملة تالتة."}]
    e.voice_week(first, cfg, dest, "2026-W50", key="k", speak_fn=speak, publish_fn=publish,
                 style={"eleven_voice_id": "v"})
    assert len(voiced) == 3
    voiced.clear()
    monkeypatch.setattr(e, "_fetch", lambda url, d: (d.write_bytes(b"old"), d)[1])
    fixed = [{"id": "01-voice", "text": "جملة أولى. جملة تانية مصلّحة. جملة تالتة."}]
    e.voice_week(fixed, cfg, dest, "2026-W50", key="k", speak_fn=speak, publish_fn=publish,
                 style={"eleven_voice_id": "v"})
    assert voiced == ["جملة تانية مصلّحة."]
    assert spent[-1] == len("جملة تانية مصلّحة.")
    data = yaml.safe_load(dest.read_text(encoding="utf-8"))
    assert data["01-voice"]["audio"].startswith("https://r/")
