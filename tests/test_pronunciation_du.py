# Founder 2026-12-13 (W50 drafts): the telecom company du ("doo") was unclear in both voices. The Arabic voice said
# the Latin gloss «du» of «دو{du}»; the English voice had no entry.
from pipeline.video import eleven_tts, tts


def test_the_arabic_voice_says_du_as_doo_even_where_the_script_glosses_it():
    names = {"دو": "du"}                                    # from «ودو{du}» in the script
    fixes = {**names, **eleven_tts.eleven_fixes()}
    said = eleven_tts.respell("ودو، شركة الاتصالات الإماراتية", fixes)
    assert said.startswith("ودُو،") and "du" not in said


def test_the_english_voice_says_du_as_doo():
    said = tts.pronounced("And du, the UAE telecom company, launched a sub-brand.")
    assert "/duː/" in said or "doo" in said.lower()
    assert "during" in tts.pronounced("during the week")    # whole word only
