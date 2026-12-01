from pipeline.post import photos


class R:
    def __init__(self, code):
        self.status_code, self.headers, self.content = code, {}, b"img"

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def test_a_rate_limited_photo_is_fetched_again(tmp_path, monkeypatch):
    answers = [R(429), R(200)]
    http = type("H", (), {"get": staticmethod(lambda *a, **k: answers.pop(0))})
    monkeypatch.setattr(photos, "commons_search", lambda *a, **k: {"file": "https://x/y.jpg", "title": "File:Y.jpg"})
    monkeypatch.setattr("time.sleep", lambda s: None)
    dest, found = photos.fetch_photo("File:Y.jpg", tmp_path, http=http)
    assert dest.read_bytes() == b"img" and not answers
