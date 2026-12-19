"""social.topic_words on the real settings (founder 2026-12-18): a security story must not miss TikTok for want of a word."""
from pathlib import Path

import yaml

from pipeline.publish import social

S = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "settings.yaml").read_text(encoding="utf-8"))["social"]


def test_the_gemini_titanium_short_reads_as_security_and_a_plain_launch_does_not():
    titanium = {"title": "Google Launches Gemini Titanium", "question": "Would your security team let AI write its patches?"}
    assert social.topic_of(titanium, S) == "security"
    assert social.topic_of({"title": "OpenAI ships a new voice mode", "question": "Would you talk to it daily?"}, S) == ""
    assert social.topic_of({"title": "Anything", "question": "?", "topic": "money"}, S) == "money"   # the clip's own topic wins
