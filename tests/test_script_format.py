

def test_opening_lint_flags_a_crowded_cold_open_and_an_early_welcome():
    from pipeline.script_format import lint_opening
    bad = """[Section: Opening]
[Face]
Microsoft has some of the most advanced AI in the world. So how did its email, its meetings and its AI assistant go down for days?
[Visual: title The Biggest IPO]
This week also brought the largest IPO in history, and Gulf investors made big paper gains from it.
[Visual: title California vs. OpenAI]
California is suing OpenAI over AI safety. And Google and Alibaba are fighting a price war on AI models.
Let's get into it.

[Section: Welcome]
Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East.

[Section: The Day Microsoft Stopped]
Let's start with the full story.
"""
    rules = {f.rule for f in lint_opening(bad)}
    assert rules == {"hook-words", "hook-cards", "welcome", "intro-missing"}


def test_opening_lint_passes_a_short_hook_and_flags_a_welcome_anywhere():
    from pipeline.script_format import lint_opening
    good = """[Section: Opening]
Microsoft's email and AI assistant went down for days. In Britain, hospitals went back to paper.
How much of your company runs on one provider? Also coming: a record IPO and a lawsuit against OpenAI.

[Section: The Day Microsoft Stopped]
The outage began on Monday, Reuters reports, and lasted three days.
Hi everyone, welcome to AI This Week, I'm Wissam.

[Section: The IPO]
Next, the listing.
"""
    found = lint_opening(good)            # founder 2026-11-29: introduced once, right after the hook
    assert [f.rule for f in found] == ["intro-missing", "welcome"] and "section 2" in found[1].detail
    fixed = good.replace("Hi everyone, welcome to AI This Week, I'm Wissam.\n", "").replace(
        "a lawsuit against OpenAI.\n", "a lawsuit against OpenAI.\n[Face]\nHi, I'm Wissam Kishek, and this is AI This Week.\n")
    assert lint_opening(fixed) == []
    assert [f.rule for f in lint_opening("[Section: الافتتاحية]\nخبر. أنا وسام قشق.\n\n[Section: الخبر]\nأهلاً فيكم بأسبوع الذكاء.\n")] == ["welcome"]


def test_the_host_line_goes_right_after_the_hook():
    """Founder 2026-11-29: "introduce me after the hook: Hi I am Wissam, 25 years…"."""
    from pipeline.script_format import ensure_host_intro
    line = "I'm Wissam Kishek. I've spent 25 years in enterprise software."
    s = "[Section: Opening]\nMira has a date.\n\n[Section: Mira]\nThe story.\n\n[Face]\nThanks for watching, take care.\n"
    out = ensure_host_intro(s, line, lang="en")
    assert out == ("[Section: Opening]\nMira has a date.\n\n[Face]\n" + line + "\n\n[Section: Mira]\nThe story.\n\n"
                   "[Face]\nThanks for watching, take care.\n")
    assert ensure_host_intro(out, line, lang="en") == out            # already there: unchanged
    edited = out.replace("enterprise software.", "enterprise software, across Turkey and Africa.")
    assert ensure_host_intro(edited, line, lang="en") == edited      # introduced in other words: never twice
    assert ensure_host_intro("[Section: X]\n[Face]\n", line) == "[Section: X]\n[Face]\n"   # nothing spoken: left alone


def test_a_script_with_only_the_writers_title_cards_still_goes_to_the_director():
    from pipeline.script_format import is_directed, strip_shots
    words = " ".join(["word"] * 300)
    only_titles = f"[Section: One]\n{words}\n[Visual: title شو يعني؟]\n{words}\n[Visual: title رأي وسام]\n{words}\n"
    assert not is_directed(only_titles)
    dense = "[Section: One]\n" + "".join(f"[Visual: stock clip {k}]\n" + "word " * 40 + "\n" for k in range(20))
    assert is_directed(dense)
    mixed = "[Visual: title رأي وسام]\nHi.\n[Visual: stock chips]\nThere.\n[Face]\nEnd.\n"
    kept = strip_shots(mixed, keep_titles=True)
    assert "[Visual: title رأي وسام]" in kept and "stock chips" not in kept and "[Face]" not in kept


def test_a_spoken_number_with_a_teen_is_one_figure():
    """2026-12-06, the Arabic evergreen pilot: «مية وستطعش مليار» was counted as two figures, so the writer kept
    the digits «116». The teens are number words now."""
    from pipeline.script_format import _figures
    assert _figures("تدرّب على مية وستطعش مليار كلمة") == 1
    assert _figures("خمسمية واتناعش ألف توكن") == 1
    assert _figures("مية وستطعش مليار ومية مليون") == 1
    assert _figures("خمسين مليار، وعشرين موظف") == 2


def test_one_inside_a_number_is_part_of_it():
    from pipeline.script_format import _figures
    assert _figures("النسبة أربعة فاصلة واحد بالمية") == 1
    assert _figures("رقم اتنين وأربعين ألف وواحد") == 1
    assert _figures("في فرق واحد عن الموديل") == 0
