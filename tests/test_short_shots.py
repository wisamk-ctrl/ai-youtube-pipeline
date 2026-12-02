"""No shot under the minimum (founder 2026-11-29): slivers after a face clip and cards squeezed between cards."""
from pipeline.post import visuals as v
from pipeline.post.visuals import Shot


def lens(shots):
    return [(s.mode, s.kind, round(s.start, 2), round(s.end, 2)) for s in shots]


def test_a_sliver_after_a_face_clip_goes_to_the_shot_that_follows():
    """W48-en: the face clip ended 0.44 s before the line did, and 0.44 s of stock flashed before the title card."""
    plan = [Shot("face", "", "", 0.0, 9.14), Shot("visual", "title", "Mira", 9.14, 12.13),
            Shot("visual", "stock", "racks", 12.13, 20.0)]
    out = v._only_faces(plan, [(0.0, 8.7)], min_shot=3.0)
    assert lens(out) == [("face", "", 0.0, 8.7), ("visual", "title", 8.7, 12.13), ("visual", "stock", 12.13, 20.0)]


def test_a_sliver_before_a_face_clip_stays_with_the_shot_before_it():
    plan = [Shot("visual", "stock", "racks", 0.0, 6.0), Shot("face", "", "", 6.0, 12.0), Shot("visual", "stock", "chips", 12.0, 20.0)]
    out = v._only_faces(plan, [(6.6, 12.0)], min_shot=3.0)
    assert lens(out) == [("visual", "stock", 0.0, 6.6), ("face", "", 6.6, 12.0), ("visual", "stock", 12.0, 20.0)]


def test_a_sliver_between_two_face_clips_is_kept_rather_than_lost():
    plan = [Shot("face", "", "", 0.0, 20.0)]
    out = v._only_faces(plan, [(0.0, 9.0), (9.5, 20.0)], min_shot=3.0)
    assert [s.mode for s in out] == ["face", "visual", "face"]          # nowhere to give it: it is not dropped


def test_a_short_card_between_cards_borrows_from_the_longer_card():
    """W48-en: "The week in three points" was up for 1.9 s between two title cards of 6.5 s and 7.4 s, and
    "5 gigawatts" for 2.2 s between a 3.0 s clip and a 4.0 s number card."""
    shots = [Shot("visual", "title", "A", 0.0, 6.48), Shot("visual", "title", "Three points", 6.48, 8.42),
             Shot("visual", "title", "1. Data", 8.42, 15.78)]
    out = v._hold_cards(shots, 3.0, 3.0)
    assert round(out[1].seconds, 2) == 3.0 and round(out[2].seconds, 2) == 6.3 and out[1].end == out[2].start
    shots = [Shot("visual", "stock", "skyline", 0.0, 3.0), Shot("visual", "number", "5 GW", 3.0, 5.22),
             Shot("visual", "number", "$30bn", 5.22, 9.2)]
    out = v._hold_cards(shots, 3.0, 3.0)
    assert round(out[1].seconds, 2) == 3.0 and round(out[2].seconds, 2) == 3.2 and round(out[0].seconds, 2) == 3.0
    tight = [Shot("visual", "title", "A", 0.0, 3.2), Shot("visual", "title", "B", 3.2, 5.0), Shot("visual", "title", "C", 5.0, 8.1)]
    out = v._hold_cards(tight, 3.0, 3.0)                              # 0.3 s to spare in all: it takes that, no more
    assert round(out[0].seconds, 2) == 3.0 and round(out[2].seconds, 2) == 3.0 and round(out[1].seconds, 2) == 2.1


def test_the_whole_plan_has_no_short_shot_after_a_face_clip():
    script = ("[Face]\nMira is a new agent for the UAE government and it will renew your ID your residency and your work permit.\n\n"
              "[Visual: stock smartphone app id card]\nIts first services start in March next year and the question is whether you would talk "
              "to an agent instead of filling in a form for every single thing you need.\n\n"
              "[Visual: stock data center server racks blue light]\nComing up after that the data center tax and a chief executive who got his "
              "job back after only a few days away from the company he founded.\n")
    shots = v.plan(script, 30.0, None, 150, min_shot=3.0, face_mode="minimal", face_only=[(0.0, 6.4)])
    assert shots[0].mode == "face" and all(s.seconds >= 3.0 - 1e-6 for s in shots), lens(shots)


def test_the_source_label_sits_clear_of_the_captions():
    """W48-en 11:16: "SOURCE: ASHARQ AL-AWSAT ENGLISH" ran along the bottom at caption height, and the caption box
    covered its start. The label now sits under the logo, top right."""
    import re
    from datetime import datetime, timezone

    from pipeline.models import NewsItem
    from pipeline.post import visual_assets
    item = NewsItem(source="Asharq Al-Awsat English", source_type="rss", title="US Blacklists Megaspeed", summary="x",
                    url="https://english.aawsat.com/x", published=datetime(2026, 11, 24, tzinfo=timezone.utc))
    css = re.search(r"\.credit\{([^}]*)\}", visual_assets.source_html(item, 1920, 1080)).group(1)
    assert "top:" in css and "bottom:" not in css
    assert int(re.search(r"top:(\d+)px", css).group(1)) < 1080 * 0.2


def test_a_frame_long_leftover_after_the_last_face_clip_is_not_a_shot():
    """W48-en: the sign-off face clip ended 0.01 s before the audio, and a one-frame stock shot closed the episode."""
    out = v._only_faces([Shot("visual", "stock", "racks", 0.0, 10.0), Shot("face", "", "", 10.0, 18.0)], [(10.0, 17.99)], min_shot=3.0)
    assert lens(out) == [("visual", "stock", 0.0, 10.0), ("face", "", 10.0, 18.0)]


def test_a_face_line_without_a_face_clip_gets_the_house_animation():
    # s3e03 draft 2026-12-02: a stock search put a fiery sunset over the presenter's sign-off
    out = v._only_faces([Shot("visual", "stock", "racks", 0.0, 10.0), Shot("face", "", "", 10.0, 18.0)], [], min_shot=3.0)
    assert (out[-1].kind, out[-1].payload) == ("motion", "house animation")
