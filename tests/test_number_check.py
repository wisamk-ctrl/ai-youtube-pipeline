from scripts import number_check as nc

SCRIPT = """[Visual: number 75% | Koç's stake in Güntner]
Koç Group is buying 75% of Güntner.
[On-Screen Text: Claude Opus 5.5 · Fable 5.2]
Anthropic covers its newest models.
"""


def test_a_figure_the_founder_checked_in_sources_ok_is_not_flagged_again(tmp_path):
    # W50-en, 2026-12-12: 75% was checked in sources_ok.txt (96) but the ingested articles never carried it,
    # so every render warned about it.
    week = tmp_path / "reviewed" / "2026-W50-en"
    week.mkdir(parents=True)
    (week / "sources_ok.txt").write_text("(96) Koç is buying 75% of Güntner, checked: https://example.com\n",
                                         encoding="utf-8")
    before = nc.check(SCRIPT, "Koç buys Güntner")
    assert any("75 is not in the text" in b for b in before)
    after = nc.check(SCRIPT, "Koç buys Güntner\n" + nc.approved_text(week))
    assert not any("75" in b for b in after)
    assert any("5.2 is on screen but never spoken" in b for b in after)   # a source approval does not cover this


def test_no_sources_ok_file_adds_nothing(tmp_path):
    assert nc.approved_text(tmp_path / "missing") == ""
