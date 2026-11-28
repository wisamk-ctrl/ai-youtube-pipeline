

def test_english_weeks_refuse_arabic_on_screen():
    """W48-en went to review with Arabic title and number cards (founder 2026-11-28)."""
    from pipeline.scripting import director
    script = "[Visual: title ماذا يعني ذلك؟]\nWhat does it mean?\n[Visual: number 80% | Huang's own figure]\nSo.\n"
    assert director.wrong_language(script, {"language": "en"})
    assert director.wrong_language(script, {"language": "ar"}) == []
    assert director.wrong_language("[Visual: title What it means]\nSo.\n", {"language": "en"}) == []
    assert "{language}" not in director.SYSTEM.format(standard="", language="English")
