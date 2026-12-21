from scripts.youtube_series_links import week_lines, with_series_block


def test_the_series_paragraph_is_replaced_whole_and_nothing_else():
    old = "Hook.\n\nThis video is episode 5 of 7 in the series \"AI in the Gulf\": x.\nWatch the whole series: L\n\nSources:\n- a\n\n#AI"
    new = with_series_block(old, ["This video is part of the series \"AI in the Gulf\": x.", "Earlier:", "- A: u"])
    assert new == "Hook.\n\nThis video is part of the series \"AI in the Gulf\": x.\nEarlier:\n- A: u\n\nSources:\n- a\n\n#AI"


def test_a_description_without_the_paragraph_gets_it_after_the_first_one():
    assert with_series_block("Hook.\n\nRest.", ["S"]) == "Hook.\n\nS\n\nRest."


def test_the_arabic_paragraph_is_found_too():
    old = "خطّاف.\n\nهذا الفيديو هو الحلقة 5 من 7 من سلسلة «س».\nشاهدوا: L\n\nباقي"
    assert with_series_block(old, ["جديد"]) == "خطّاف.\n\nجديد\n\nباقي"


def test_s2e5_lists_the_sovereign_ai_episode_before_it():
    en = week_lines("2026-s2e05-gulf-data-centres-en")
    assert any(line.startswith("- Sovereign AI: https://youtu.be/") for line in en)
    assert not any("of 7" in line for line in en)
