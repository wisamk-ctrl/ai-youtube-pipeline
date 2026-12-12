# Founder 2026-12-13 (W50): "speed up the narration by 1.2". The voice-first tempo (pitch kept, no re-voicing) can now
# be set for one week in reviewed/<week>/speech.yaml, as lead_in and lead_out already could.
import run_pipeline as rp
from pipeline.video import voicefirst


def _cfg(lang):
    return {"language": lang, "video": {"voicefirst": {"tempo": 1.0, "tempo_en": 0.94}}, "post": {}}


def test_a_weeks_tempo_wins_over_the_channel_setting_in_either_language():
    for lang, want in (("ar", 1.2), ("en", 1.13)):
        cfg, style = _cfg(lang), {"tempo": want, "tag": "warm"}
        rp._timing_from_style(cfg, style)
        assert voicefirst.placing(cfg)["tempo"] == want
        assert "tempo" not in style and style["tag"] == "warm"     # a timing key, not a speech option


def test_without_a_tempo_the_channel_setting_stays():
    cfg = _cfg("en")
    rp._timing_from_style(cfg, {"lead_in": 1.2})
    assert voicefirst.placing(cfg)["tempo"] == 0.94 and voicefirst.placing(cfg)["lead"] == 1.2
