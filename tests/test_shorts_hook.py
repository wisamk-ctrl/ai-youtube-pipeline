from pipeline.post import shorts


def test_a_hook_delays_the_story_and_the_end_card():
    g = shorts.filter_graph(40.0, 656, None, "Inter", 30, shorts.HOOK_SECONDS)
    assert "start_duration=2.5" in g and "adelay=2500" in g
    assert "enable='gte(t,42.500)'" in g and "enable='lt(t,2.5)'" in g


def test_an_overlay_hook_starts_the_voice_at_once():
    g = shorts.filter_graph(30.0, 656, None, "Inter", 30, 0.0, overlay=2.0)
    assert "start_duration" not in g and "adelay" not in g and "[4:a]" not in g
    assert "[3:v]overlay=0:0:shortest=1:enable='lt(t,2.0)'" in g and "enable='gte(t,30.000)'" in g
    page = shorts.hook_overlay_html("OpenAI just changed the rules", 656)
    assert "background:transparent" in page and "OpenAI just changed the rules" in page


def test_without_a_hook_the_short_is_unchanged():
    g = shorts.filter_graph(40.0, 656, None, "Inter", 30)
    assert "start_duration" not in g and "adelay" not in g and "enable='gte(t,40.000)'" in g


def test_music_carries_the_pauses_and_the_voice_is_levelled_alone():
    g = shorts.filter_graph(40.0, 656, None, "Inter", 30, shorts.HOOK_SECONDS, (5, -12.0))
    assert "[5:a]atrim" in g and "amix=inputs=3" in g
    assert g.index("loudnorm") < g.index("amix")
    fixed = shorts.filter_graph(40.0, 656, None, "Inter", 30, 0.0, (3, -12.0), 3.5)
    assert "volume=3.50dB" in fixed and "loudnorm" not in fixed


def test_hooks_come_from_the_plan_and_the_reviewed_file_wins(tmp_path, monkeypatch):
    out = tmp_path / "output" / "2026-W99-en"
    out.mkdir(parents=True)
    (out / "plan.json").write_text('{"short_hooks": [{"section": "A Story", "hook": "From the plan"}]}', encoding="utf-8")
    assert shorts.hooks_for(out) == {"a story": "From the plan"}


# ── the presenter on the closing card (founder 2026-11-30) ──────────────────────────────────────────────
def test_the_presenter_is_laid_under_the_closing_card_from_the_storys_end():
    g = shorts.filter_graph(30.0, 656, None, "Inter", 30, outro=(4, 0.0), face=5)
    assert "[5:v]fps=30,crop=ih:ih:(iw-ih)/2:0,scale=1080:1080" in g
    assert "start_duration=0.3,setpts=PTS+30.000/TB[fc]" in g          # his first frame waits for the outro
    assert "[m4][fc]overlay=0:0:eof_action=repeat:enable='gte(t,30.000)'[m4f]" in g
    assert "[m4f][2:v]overlay=0:0:shortest=1:enable='gte(t,30.000)'" in g
    assert "adelay=30300" in g                                          # the outro's sound, as before
    assert "[fc]" not in shorts.filter_graph(30.0, 656, None, "Inter", 30, outro=(4, 0.0))


def test_the_closing_card_with_the_presenter_names_him_and_leaves_his_square_clear():
    page = shorts.end_face_html("AI This Week", "Wissam Kishek", ask="Would you talk to an agent?")
    assert "background:transparent" in page and "Wissam Kishek" in page and "AI This Week" in page
    assert "Would you talk to an agent?" in page and shorts.ui("answer_below") in page
    plain = shorts.end_face_html("AI This Week", "Wissam Kishek", text="More on this in the Sunday episode")
    assert "More on this in the Sunday episode" in plain and shorts.ui("answer_below") not in plain


def test_only_outro_recordings_without_a_clip_are_made(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("outro_faces", "scripts/outro_faces.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for n in ("shorts_outro_en.wav", "shorts_outro_breaking_en.wav", "shorts_outro_breaking_en.mp4", "other.wav"):
        (tmp_path / n).write_bytes(b"x")
    assert [p.name for p in mod.todo(tmp_path)] == ["shorts_outro_en.wav"]



def test_a_short_speaks_its_own_closing_line_in_any_language():
    """Founder 2026-12-11: the Arabic twin named its recording, but the language test blocked it, so no Arabic
    Short ever spoke its closing line."""
    ar = {"outro": "assets/brand/shorts_outro_breaking_ar.wav"}
    assert shorts.outro_for(ar, {"language": "ar"}).name == "shorts_outro_breaking_ar.wav"
    assert shorts.outro_for({"outro": "assets/brand/shorts_outro_breaking_en.wav"}, {"language": "en"}).name == "shorts_outro_breaking_en.wav"
    assert shorts.outro_for(None, {"language": "en"}) == shorts.OUTRO        # the default line is English
    assert shorts.outro_for(None, {"language": "ar"}) is None                # ...so an Arabic week without its own stays silent
    assert shorts.outro_for({"outro": "assets/brand/missing.wav"}, {"language": "ar"}) is None


# ── a closing question on an episode Short (playbook §Shorts, GITEX wrap 2026-12-12) ───────────────────
def test_episode_shorts_take_their_closing_questions_from_the_reviewed_file(tmp_path, monkeypatch):
    out = tmp_path / "output" / "2026-12-11-gitex-wrap-en"
    out.mkdir(parents=True)
    own = tmp_path / "reviewed" / out.name
    own.mkdir(parents=True)
    (own / "shorts.yaml").write_text("hooks:\n  A Story: Opening line\nquestions:\n  A Story: Would you try it?\n",
                                     encoding="utf-8")
    monkeypatch.setattr(shorts, "REVIEWED", tmp_path / "reviewed")
    assert shorts.hooks_for(out) == {"a story": "Opening line"}
    assert shorts.questions_for(out) == {"a story": "Would you try it?"}
    assert shorts.questions_for(tmp_path / "output" / "no-such-week") == {}
