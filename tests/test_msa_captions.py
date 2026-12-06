import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import msa_captions as m  # noqa: E402

SRT = """1
00:00:00,000 --> 00:00:02,000
الإمارات بتدرّب تمانين

2
00:00:02,000 --> 00:00:04,000
ألف موظف. وكمان كلود (Claude)

3
00:00:04,000 --> 00:00:05,000
بيشتغل.
"""
SCRIPT = "[Section: x]\nالإمارات بتدرّب تمانين ألف موظف.\n[Visual: title y]\nوكمان كلود{Claude} بيشتغل.\n"


def test_msa_lines_take_the_time_of_their_colloquial_lines():
    out = m.build(SRT, SCRIPT, ["تدرّب الإمارات ثمانين ألف موظف.", "كما يعمل Claude."])
    cues = m.parse_srt(out)
    assert [c[2] for c in cues] == ["تدرّب الإمارات ثمانين ألف موظف.", "كما يعمل Claude."]
    assert cues[0][0] == 0.0 and 2.3 < cues[0][1] < 3.2 and abs(cues[-1][1] - 5.0) < 0.01


def test_a_line_count_mismatch_stops():
    import pytest
    with pytest.raises(SystemExit):
        m.build(SRT, SCRIPT, ["سطر واحد فقط."])
