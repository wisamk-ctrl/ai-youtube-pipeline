"""The thumbnail layout check (pipeline/post/thumb_layout.py) and its lines in the packaging check: words overlapping
words or the face, or cut off by the frame (founder 2026-12-22, the W50/W51 B thumbnails)."""
import json
import os
import time
from types import SimpleNamespace

import pytest

from pipeline.post import thumb_layout as tl
from pipeline.publish import packaging_check as pc


def _chromium_ok() -> bool:
    try:
        from pipeline.post import visual_assets
        with visual_assets.Renderer(64, 36):
            return True
    except Exception:
        return False


needs_chromium = pytest.mark.skipif(not _chromium_ok(), reason="needs Chromium")

_FACE = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='10'>"
         "<rect width='10' height='10' fill='%23888'/></svg>")


def _page(body: str) -> str:
    return ("<!doctype html><html><head><meta charset='utf-8'><style>html,body{margin:0;width:1280px;height:720px;"
            "overflow:hidden;font:700 80px sans-serif}div{position:absolute}</style></head><body>" + body + "</body></html>")


def _measure(body: str) -> list[dict]:
    from pipeline.post.visual_assets import Renderer
    with Renderer(1280, 720) as r:
        r.page.set_content(_page(body), wait_until="load")
        return tl.check(r.page)


@needs_chromium
def test_a_clean_layout_has_no_problems():
    got = _measure(f"<div style='left:40px;top:200px;width:300px;height:300px;border-radius:50%;overflow:hidden'>"
                   f"<img src=\"{_FACE}\" style='width:200%'></div>"
                   "<div style='left:420px;top:180px;width:820px'>RISK:<br>UNCERTAIN</div>"
                   "<div style='left:80px;top:470px;background:#fff;padding:4px'>Approve</div>")
    assert got == []        # the plated pill on the face's edge is a sticker, the cut-out's hidden part is not drawn


@needs_chromium
def test_words_cut_by_the_frame_are_found():
    got = _measure("<div style='left:900px;top:200px;white-space:nowrap'>UNCERTAINTY</div>")
    assert [p["kind"] for p in got] == ["clipped"] and got[0]["text"] == "UNCERTAINTY"


@needs_chromium
def test_words_on_words_and_words_on_the_face_are_found():
    got = _measure(f"<div style='left:40px;top:200px;width:300px;height:300px'><img src=\"{_FACE}\" "
                   "style='width:100%;height:100%'></div>"
                   "<div style='left:200px;top:250px'>AI THAT ORDERS</div>"
                   "<div style='left:220px;top:270px;background:#fff'>Approve</div>")
    kinds = {p["kind"] for p in got}
    assert kinds == {"overlap", "over_picture"}
    assert any(p["kind"] == "over_picture" and p["text"] == "AI THAT ORDERS" for p in got)


@needs_chromium
def test_the_generated_thumbnail_is_measured_at_render(tmp_path):
    from pipeline.post import packaging
    cfg = {"language": "en", "post": {"thumbnail": {"face": False}}}
    plan = {"thumbnail_text_en": "SUPERCALIFRAGILISTICEXPIALIDOCIOUS NOW", "thumbnail_text_b_en": "WHY NOW?"}
    packaging.render_thumbnail(tmp_path, cfg, plan)
    data = json.loads((tmp_path / tl.LAYOUT_FILE).read_text(encoding="utf-8"))
    assert [p["kind"] for p in data["thumbnail.png"]] == ["clipped"]
    assert data["thumbnail_b.png"] == []


def test_record_load_and_a_replaced_image(tmp_path):
    img = tmp_path / "thumbnail.png"
    img.write_bytes(b"x")
    assert tl.load(img) is None                                  # never measured: a hand-made thumbnail
    tl.record(tmp_path, "thumbnail.png", [{"kind": "overlap", "text": "A", "other": "B"}])
    assert tl.load(img) == [{"kind": "overlap", "text": "A", "other": "B"}]
    later = time.time() + 30
    os.utime(img, (later, later))                                # replaced after the render: the record is stale
    assert tl.load(img) is None
    assert "overlaps" in tl.describe({"kind": "overlap", "text": "A", "other": "B"})


def _week(tmp_path, name="2099-W20-en"):
    d = tmp_path / "output" / name
    d.mkdir(parents=True)
    (d / "plan.json").write_text(json.dumps({"episode_title_en": "One Story", "thumbnail_text_en": "WHY?"}),
                                 encoding="utf-8")
    Image = pytest.importorskip("PIL.Image")
    Image.new("RGB", (1920, 1080), (40, 20, 90)).save(d / "thumbnail.png")
    return d


def _levels(pkg, check):
    return {f.level for f in pkg.findings if f.check == check}


def test_the_packaging_check_fails_a_recorded_overlap_and_passes_a_clean_record(tmp_path):
    d = _week(tmp_path)
    assert not _levels(pc.check(pc.load(d, tmp_path), tmp_path), "thumbnail_a_layout")   # no record: no line
    tl.record(d, "thumbnail.png", [{"kind": "clipped", "text": "UNCERTAIN"}])
    pkg = pc.check(pc.load(d, tmp_path), tmp_path)
    assert _levels(pkg, "thumbnail_a_layout") == {pc.FAIL}
    assert any("UNCERTAIN" in f.message for f in pkg.findings if f.check == "thumbnail_a_layout")
    tl.record(d, "thumbnail.png", [])
    assert _levels(pc.check(pc.load(d, tmp_path), tmp_path), "thumbnail_a_layout") == {pc.PASS}


class _Fake:
    def __init__(self, answer):
        self.answer, self.calls, self.messages = answer, [], self

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.answer)], usage=None)


def test_the_look_pass_sends_the_image_and_reports(tmp_path):
    d = _week(tmp_path)
    fake = _Fake('{"overlap": {"ok": false, "why": "Approve covers ORDERS"}, "cut_off": {"ok": true, "why": ""}, '
                 '"readable": {"ok": false, "why": "gold line on light streak"}}')
    pkg = pc.run([d], root=tmp_path, client=fake, cfg={"scripting": {"aux_model": "small"}}, look_images=True)[0]
    sent = fake.calls[0]
    assert sent["model"] == "small" and sent["messages"][0]["content"][0]["type"] == "image"
    assert _levels(pkg, "thumbnail_a_look") == {pc.FAIL, pc.CONSIDER}
    ok = _Fake('{"overlap": {"ok": true}, "cut_off": {"ok": true}, "readable": {"ok": true}}')
    pkg = pc.run([d], root=tmp_path, client=ok, cfg={"scripting": {"aux_model": "small"}}, look_images=True)[0]
    assert _levels(pkg, "thumbnail_a_look") == {pc.PASS}


def test_the_look_pass_is_optional(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    d = _week(tmp_path)
    assert not _levels(pc.run([d], root=tmp_path)[0], "thumbnail_look")          # off by default
    assert _levels(pc.run([d], root=tmp_path, look_images=True)[0], "thumbnail_look") == {pc.CONSIDER}
    broken = pc.run([d], root=tmp_path, client=_Fake("no json"), cfg={"scripting": {"model": "m"}}, look_images=True)[0]
    assert _levels(broken, "thumbnail_a_look") == {pc.CONSIDER}
