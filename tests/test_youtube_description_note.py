import json

import pytest

from scripts import youtube_description_note as dn

EN, AR = "Update, 22 December: new rules.\n\nLink", "تحديث، 22 كانون الأول: لوائح جديدة."
WEEK = "2026-s2e06-ai-rules-in-the-gulf"


def _item(description="Hook.\n\n0:00 Start\n\n#AI", **loc):
    return {"id": "v", "snippet": {"title": "T", "tags": ["a"], "categoryId": "28", "description": description},
            **({"localizations": loc} if loc else {})}


def test_the_note_goes_on_top_and_the_rest_stays():
    assert dn.with_note("Hook.\n\n0:00 Start\n\n#AI", EN) == EN + "\n\nHook.\n\n0:00 Start\n\n#AI"


def test_running_it_twice_changes_nothing():
    once = dn.with_note("Hook.", EN)
    assert dn.with_note(once, EN) == once
    body, parts, _ = dn.plan(_item(once), {"en": EN, "ar": AR}, "en")
    assert body == {} and parts == ""


def test_a_second_version_of_a_note_and_a_long_description_are_refused():
    with pytest.raises(ValueError, match="another version"):
        dn.with_note("Update, 22 December: older words.\n\nHook.", EN)
    with pytest.raises(ValueError, match="over the limit"):
        dn.with_note("x" * dn.LIMIT, EN)


def test_a_translation_gets_the_note_in_its_own_language_and_a_third_language_is_left():
    fr = {"title": "F", "description": "Bonjour"}
    body, parts, skipped = dn.plan(_item(**{"en-GB": {"title": "E", "description": "Hi"}, "fr": fr}), {"en": EN, "ar": AR}, "ar")
    assert body["snippet"]["description"].startswith(AR) and body["snippet"]["tags"] == ["a"]
    assert body["localizations"]["en-GB"] == {"title": "E", "description": EN + "\n\nHi"}
    assert body["localizations"]["fr"] == fr and skipped == ["fr"]
    assert parts == "snippet,localizations"


def _root(tmp_path, notes=("-en", "")):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "releases.json").write_text(json.dumps([
        {"week": "w-en", "video_id": "E", "status": "public"},
        {"week": "w", "video_id": "OLD", "status": "replaced"}, {"week": "w", "video_id": "A", "status": "public"}]))
    for s in notes:
        (tmp_path / "reviewed" / f"w{s}").mkdir(parents=True)
        (tmp_path / "reviewed" / f"w{s}" / dn.NOTE_FILE).write_text(EN if s else AR, encoding="utf-8")
    return tmp_path


def test_both_editions_are_found_from_either_folder_and_never_the_replaced_upload(tmp_path):
    root = _root(tmp_path)
    assert dn.editions("w", root) == dn.editions("w-en", root) == [("en", "E", EN), ("ar", "A", AR)]


def test_a_missing_note_stops_before_anything(tmp_path):
    with pytest.raises(ValueError, match="no note"):
        dn.editions("w", _root(tmp_path, notes=("-en",)))


class _YT:
    def __init__(self, items):
        self.items, self.sent = items, []

    def videos(self):
        return self

    def list(self, part, id):
        self._out = {"items": [{**self.items[id], "id": id}] if id in self.items else []}
        return self

    def update(self, part, body):
        self.sent.append((part, body["id"]))
        return self

    def execute(self):
        return self._out


@pytest.mark.parametrize("arabic, apply, sent", [
    ("Hook.", False, []), ("Hook.", True, [("snippet", "E"), ("snippet", "A")]), ("x" * 4900, True, None)])
def test_preview_writes_nothing_and_one_bad_video_stops_both(tmp_path, monkeypatch, arabic, apply, sent):
    import pipeline.google_auth as ga
    yt = _YT({"E": _item(), "A": _item(arabic)})
    monkeypatch.setattr(ga, "client", lambda *_: yt)
    rows = dn.editions("w", _root(tmp_path))
    monkeypatch.setattr(dn, "editions", lambda week: rows)
    if sent is None:
        with pytest.raises(SystemExit):
            dn.main("w", apply)
    else:
        assert dn.main("w", apply) == 0
    assert yt.sent == (sent or [])


def test_the_gulf_rules_notes_are_ready_and_point_at_the_public_videos():
    (en, en_id, en_note), (ar, ar_id, ar_note) = dn.editions(WEEK)
    assert (en_id, ar_id) == ("YrxHfTzGRRI", "JSLGn5Ls1qA")
    assert "1 January 2028" in en_note and "1 كانون الثاني 2028" in ar_note
