"""The channel's first comment on a released episode links the previous episode in the same language, never its own
twin in the other language (W50, 2026-12-13: the Arabic comment linked the English W50; the English one linked the
Arabic GITEX wrap), and the Arabic edition's comment is in Arabic."""
from scripts import release
from pipeline.publish import playlists


class FakeYT:
    def videos(self):
        class V:
            def list(self, **kw):
                class R:
                    def execute(self):
                        return {"items": [{"snippet": {"title": "t", "description": ""}}]}
                return R()
        return V()


QUEUE = [
    {"week": "2026-12-11-gitex-wrap-en", "video_id": "gitex_en", "status": "public", "at": "2026-12-12T13:11:00Z"},
    {"week": "2026-12-11-gitex-wrap", "video_id": "gitex_ar", "status": "public", "at": "2026-12-12T14:11:00Z"},
    {"week": "2026-W50-en", "video_id": "w50_en", "status": "public", "at": "2026-12-13T13:11:00Z"},
    {"week": "2026-W50", "video_id": "w50_ar", "status": "public", "at": "2026-12-13T14:10:00Z"},
]
CFG = {"publish": {"first_comment": {"question": "Q?", "previous": "Missed it?",
                                     "ar": {"question": "سؤال؟", "previous": "فاتتك؟"}}}}


def _posted(monkeypatch, entry):
    sent = {}
    monkeypatch.setattr(playlists, "place", lambda *a, **k: [])
    monkeypatch.setattr(playlists, "post_comment", lambda yt, vid, text: sent.setdefault(vid, text) and "c1")
    release.after_release(dict(entry), QUEUE, yt=FakeYT(), cfg=CFG)
    return sent[entry["video_id"]]


def test_english_comment_links_the_previous_english_episode(monkeypatch):
    text = _posted(monkeypatch, QUEUE[2])
    assert text.startswith("Q?") and text.endswith("https://youtu.be/gitex_en")


def test_arabic_comment_is_arabic_and_links_the_previous_arabic_episode_not_its_english_twin(monkeypatch):
    text = _posted(monkeypatch, QUEUE[3])
    assert text.startswith("سؤال؟") and "فاتتك؟" in text and text.endswith("https://youtu.be/gitex_ar")
