"""The Arabic voice reads the vowelled reading script when speech.yaml says `vowels: true` (founder 2026-12-23)."""
import pytest

from pipeline.video import eleven_tts as el

READING = """# على الكاميرا
أَهْلًا فِيكُم، مَعْكُم كْلُود. ⏸
قَانُون (DIFC) بْأَبُو ظَبِي سَنِة أَلْفِين وْسِتَّة وْعِشْرِين.
"""


def _chunks(second="قانون بأبوظبي سنة 2026."):
    return [{"id": "01-face", "role": "face", "text": 'أهلاً فيكم، معكم كلود. <break time="0.8s"/>'},
            {"id": "02-voice", "role": "voice", "text": second}]


def test_marks_numbers_breaks_and_fixes():
    out = el.vowelled(_chunks(), READING, {"كلود": "Clawed"})
    assert out[0]["text"] == 'أَهْلًا فِيكُم، مَعْكُم Clawed. <break time="0.8s"/>'     # the fix wins, the pause stays
    assert out[1]["text"].split() == "قَانُون بْأَبُو ظَبِي سَنِة أَلْفِين وْسِتَّة وْعِشْرِين.".split()
    assert [c["id"] for c in out] == ["01-face", "02-voice"]


def test_a_stale_reading_script_stops_the_voice():
    with pytest.raises(ValueError, match="does not say what the script says"):
        el.vowelled(_chunks("قرار بأبوظبي سنة 2026."), READING, {})


def test_off_unless_asked_for():
    out = el.voice_text(_chunks(), {"كلود": "Clawed"}, {"provider": "elevenlabs"}, "no-such-week")
    assert out[0]["text"].startswith("أهلاً فيكم، معكم Clawed.")


def test_a_week_that_asks_for_vowels_says_what_its_script_says():
    from pathlib import Path

    import yaml

    from pipeline.config import load_settings
    from pipeline.script_format import latin_name_map
    from pipeline.video import voicefirst
    cfg = load_settings()   # no week asks for them since 2026-12-23 (docs/LESSONS.md); any that does is checked
    for f in Path("reviewed").glob("*/speech.yaml"):
        style = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        if style.get("vowels"):
            script = (f.parent / "script.md").read_text(encoding="utf-8")
            fixes = {**latin_name_map(script), **el.eleven_fixes()}
            assert el.voice_text(voicefirst.pack(script, cfg), fixes, style, f.parent.name)
