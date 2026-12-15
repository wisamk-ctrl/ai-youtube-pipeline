"""Wikimedia Commons video as a stock library (founder 2026-12-15): real, freely licensed footage of Gulf places.
Commons is reached from GitHub's runners only; every answer here is a recorded-shape fake."""
import json
from pathlib import Path

import pytest

from pipeline.post import visual_assets as va
from pipeline.post import visuals

ROOT = Path(__file__).resolve().parents[1]


def _page(pageid, title, licence="CC BY-SA 4.0", width=1920, height=1080, duration=24.0, artist="<a>Jane Doe</a>",
          cats="Dubai Marina|Videos of Dubai|CC-BY-SA-4.0|Self-published work", desc="Dubai Marina towers at night",
          mediatype="VIDEO", index=1):
    key = f"{title.removeprefix('File:')}"
    return {"pageid": pageid, "ns": 6, "title": title, "index": index, "videoinfo": [{
        "width": width, "height": height, "duration": duration, "size": 9_000_000, "mime": "video/webm",
        "mediatype": mediatype, "url": f"https://upload.wikimedia.org/wikipedia/commons/a/ab/{key}",
        "descriptionurl": f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}",
        "extmetadata": {"LicenseShortName": {"value": licence}, "Artist": {"value": artist},
                        "Categories": {"value": cats}, "ImageDescription": {"value": desc}},
        "derivatives": [
            {"src": f"https://upload.wikimedia.org/x/{key}.480p.vp9.webm", "type": 'video/webm; codecs="vp9, opus"',
             "transcodekey": "480p.vp9.webm", "width": 854, "height": 480},
            {"src": f"https://upload.wikimedia.org/x/{key}.1080p.vp9.webm", "type": 'video/webm; codecs="vp9, opus"',
             "transcodekey": "1080p.vp9.webm", "width": 1920, "height": 1080},
            {"src": f"https://upload.wikimedia.org/x/{key}.1080p.webm", "type": 'video/webm; codecs="vp8, vorbis"',
             "transcodekey": "1080p.webm", "width": 1920, "height": 1080},
            {"src": f"https://upload.wikimedia.org/x/{key}.720p.mjpeg.mov", "type": "video/quicktime",
             "transcodekey": "720p.mjpeg.mov", "width": 1280, "height": 720},
        ]}]}


class Http:
    def __init__(self, pages, status=200):
        self.pages, self.status, self.asked = pages, status, []

    def get(self, url, timeout=None, headers=None, params=None):
        self.asked.append(dict(params or {}))
        http = self

        class R:
            status_code = http.status
            headers = {}

            def raise_for_status(self):
                if http.status >= 400:
                    raise RuntimeError(f"HTTP {http.status}")

            def json(self):
                return {"query": {"pages": {str(p["pageid"]): p for p in http.pages}}}
        return R()


def test_a_commons_clip_is_normalised_with_its_credit_and_the_best_transcode():
    http = Http([_page(11, "File:Dubai Marina at night.webm")])
    hits = va.commons_video_search("Dubai Marina towers at night", "", http=http)
    assert len(hits) == 1
    v = hits[0]
    assert v["id"] == "commons_11" and v["provider"] == "Wikimedia Commons" and v["license"] == "CC BY-SA 4.0"
    assert v["title"] == "File:Dubai Marina at night.webm" and v["user"]["name"] == "Jane Doe"
    assert v["url"] == "https://commons.wikimedia.org/wiki/File:Dubai_Marina_at_night.webm" and v["duration"] == 24.0
    assert "dubai" in v["tags"].lower() and "cc-by" not in v["tags"].lower()   # licence categories are not tags
    f = va.pick_file(v, 1920)
    assert f["link"].endswith("1080p.vp9.webm") and f["file_type"] == "video/webm"   # VP9 over VP8, never MJPEG
    asked = http.asked[0]
    assert "filetype:video" in asked["gsrsearch"] and asked["gsrnamespace"] == 6 and "derivatives" in asked["viprop"]


@pytest.mark.parametrize("change", [
    {"licence": "CC BY-NC-SA 4.0"},                 # not reusable
    {"licence": "Fair use"},
    {"width": 854, "height": 480},                  # too small
    {"width": 1080, "height": 1920},                # portrait
    {"duration": 2.0},                              # too short to hold a shot
    {"mediatype": "AUDIO"},
])
def test_a_clip_we_may_not_or_cannot_use_is_dropped(change):
    http = Http([_page(12, "File:Dubai Marina at night.webm", **change)])
    assert va.commons_video_search("Dubai Marina towers at night", "", http=http) == []


def test_the_place_asked_for_must_be_named_by_the_file():
    """Commons' full-text search also finds files that only mention a place deep in a long description."""
    other = _page(13, "File:Kuwait Towers at sunset.webm", cats="Kuwait Towers|Videos of Kuwait",
                  desc="Kuwait Towers, on the way back from a trip to Dubai")
    assert va.commons_video_search("Dubai skyline towers", "", http=Http([other])) == []
    dubai = _page(14, "File:Dubai skyline towers.webm", cats="Skylines of Dubai")
    assert [h["id"] for h in va.commons_video_search("Dubai skyline towers", "", http=Http([dubai]))] == ["commons_14"]


def test_a_busy_or_unreachable_commons_gives_no_hits_and_never_an_error(monkeypatch):
    import time
    monkeypatch.setattr(time, "sleep", lambda s: None)
    assert va.commons_video_search("Dubai skyline", "", http=Http([], status=429)) == []

    class Down:
        def get(self, *a, **k):
            raise TimeoutError("read timed out")
    assert va.commons_video_search("Dubai skyline", "", http=Down()) == []


def test_commons_needs_no_key_but_joins_only_a_keyed_library_and_pixabay_stays_first(monkeypatch):
    monkeypatch.setitem(va.PROVIDERS, "pixabay", ("PIXABAY_API_KEY", lambda q, k: [{"id": "pixabay_1"}]))
    monkeypatch.setitem(va.PROVIDERS, "commons", (None, lambda q, k: [{"id": "commons_7"}]))
    for k in ("PIXABAY_API_KEY", "PEXELS_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    cfg = {"visuals": {"stock": {"providers": ["pixabay", "pexels", "commons"]}}}
    assert va.stock_search(cfg) is None            # no stock key: the render behaves as before (house shot, or the Mac's recorded answers)
    monkeypatch.setenv("PIXABAY_API_KEY", "a")
    name, search = va.stock_search(cfg)
    assert name == "pixabay+commons" and [h["id"] for h in search("x")] == ["pixabay_1", "commons_7"]
    import yaml
    order = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))["visuals"]["stock"]["providers"]
    assert order[0] == "pixabay" and order.index("commons") > order.index("pixabay")


def test_a_relevant_pixabay_clip_still_comes_before_a_commons_clip():
    hits = [{"id": "commons_1", "tags": "Dubai Marina towers night skyline Dubai"},
            {"id": "pixabay_2", "tags": "dubai, towers"}]
    assert [v["id"] for v in va._ranked("Dubai Marina towers", set(), lambda q: hits, 5)] == ["pixabay_2", "commons_1"]


def test_each_clip_is_credited_by_its_own_library():
    assert va.clip_provider({"id": "commons_7", "provider": "Wikimedia Commons"}, "pixabay+commons") == "Wikimedia Commons"
    assert va.clip_provider({"id": "pixabay_1"}, "pixabay+commons") == "pixabay"
    assert va.clip_provider({"id": "pixabay_1"}, "Pixabay") == "Pixabay"


class NoBrowser:
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_a_used_commons_clip_reaches_the_credits_and_the_stock_record(tmp_path, monkeypatch):
    hit = va.commons_video_search("Dubai Marina towers at night", "",
                                  http=Http([_page(21, "File:Dubai Marina at night.webm")]))[0]
    monkeypatch.setenv("PIXABAY_API_KEY", "x")
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(va, "Renderer", NoBrowser)
    monkeypatch.setattr(va, "library_clips", lambda path=None: [])
    monkeypatch.setattr(va, "stock_search", lambda cfg: ("pixabay+commons", lambda q: [dict(hit)]))
    monkeypatch.setattr(va, "prefetch_stock", lambda *a, **k: 0)
    monkeypatch.setattr(va, "keyed", lambda clip: False)
    from pipeline.video import common
    got = []
    monkeypatch.setattr(common, "download", lambda url, dest, tries=4: (got.append(url), dest.write_bytes(b"v"))[1])
    monkeypatch.setattr(va, "stock_clip", lambda src, secs, dest, w, h, fps, offset=0.0: (dest.write_bytes(b"c"), dest)[1])
    out = tmp_path / "2026-W99"
    out.mkdir()
    shots = [visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "stock", "Dubai Marina towers at night", 2, 6)]
    clips, credits = va.build(shots, [], {"visuals": {"width": 320, "height": 180, "fps": 25}}, out)
    assert 1 in clips and got and got[0].endswith(".webm")
    c = credits[0]
    assert (c["provider"], c["author"], c["license"], c["title"]) == (
        "Wikimedia Commons", "Jane Doe", "CC BY-SA 4.0", "File:Dubai Marina at night.webm")
    assert json.loads((out / "credits.json").read_text(encoding="utf-8"))[0]["provider"] == "Wikimedia Commons"
    assert [r["id"] for r in json.loads((out / "stock_used.json").read_text(encoding="utf-8"))] == ["commons_21"]
    assert json.loads((out / "photos_used.json").read_text(encoding="utf-8")) == []   # a clip is not a photo
    from pipeline.publish.description import credits_line
    assert "Wikimedia Commons (Jane Doe, CC BY-SA 4.0)" in credits_line(credits, "en")


def test_a_commons_clip_another_episode_showed_waits_out_the_reuse_window(tmp_path):
    from pipeline.post.photos import record_used, used_elsewhere
    f = tmp_path / "stock_used.json"
    record_used(f, "2026-W40", ["commons_21", "pixabay_5"], on="2026-10-04")
    record_used(f, "2026-W50", ["commons_33"], on="2026-12-13")
    from datetime import date
    recent = used_elsewhere(f, "2026-W51", 28, today=date(2026, 12, 15))
    assert "commons_33" in recent and "commons_21" not in recent
    hits = [{"id": "commons_33", "tags": "dubai marina towers"}, {"id": "commons_21", "tags": "dubai marina towers"}]
    assert [v["id"] for v in va._ranked("Dubai Marina towers", recent, lambda q: hits, 5)] == ["commons_21"]


def test_a_kept_commons_clip_is_fetched_again_by_its_id(tmp_path, monkeypatch):
    from pipeline.video import common
    monkeypatch.setattr(common, "download", lambda url, dest, tries=4: dest.write_bytes(b"v"))
    page = _page(31, "File:Abu Dhabi corniche.webm", cats="Abu Dhabi")
    found = va.commons_video_by_id("commons_31", http=Http([page]))
    assert found and found[0]["id"] == "commons_31"
    got = va.fetch_pinned("commons_31", "Abu Dhabi corniche", tmp_path, set(), lambda pid: found, 1920)
    assert got and got[1]["provider"] == "Wikimedia Commons" and got[1]["license"] == "CC BY-SA 4.0"


def test_wikimedia_downloads_carry_the_descriptive_user_agent(tmp_path, monkeypatch):
    from pipeline.post.photos import UA
    from pipeline.video import common
    seen = {}

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size):
            yield b"x"

    def get(url, stream=False, timeout=None, **kw):
        seen[url] = kw.get("headers")
        return R()
    monkeypatch.setattr(common.requests, "get", get)
    common.download("https://upload.wikimedia.org/x/a.webm", tmp_path / "a.mp4")
    common.download("https://cdn.pixabay.com/a.mp4", tmp_path / "b.mp4")
    assert seen["https://upload.wikimedia.org/x/a.webm"] == UA and seen["https://cdn.pixabay.com/a.mp4"] is None
