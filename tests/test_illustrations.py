"""Recraft illustrations (founder 2026-12-18): brand colours, no text or real people, bought once and cached."""
import pytest

from pipeline.post import illustrations as ill
from pipeline.post.theme import load_theme
from pipeline.script_format import parse_shot
from pipeline.spend import NoSpend

SVG = '<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" width="1820" height="1024" viewBox="0 0 1820 1024"><rect/></svg>'


class Resp:
    def __init__(self, data=None, text="", ok=True, status=200):
        self._data, self.text, self.ok, self.status_code = data, text, ok, status

    def json(self):
        return self._data

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(self.status_code)


class Http:
    def __init__(self):
        self.posts, self.gets = [], []

    def post(self, url, headers=None, json=None, timeout=None):
        self.posts.append((url, headers, json))
        return Resp({"data": [{"url": "https://img.recraft.ai/x.svg"}], "credits": 80})

    def get(self, url, timeout=None):
        self.gets.append(url)
        return Resp(text=SVG)


def test_the_marker_is_a_shot_kind():
    assert parse_shot("Visual: illustration a model inside a glass box, an inspector outside") == (
        "visual", "illustration", "a model inside a glass box, an inspector outside")


def test_the_default_request_is_the_miniature_model_in_stone_and_brass():
    body = ill.request_body("a row of small server cabinets where one stands open", load_theme())
    assert body["model"] == "recraftv4_1_pro_raster" and body["size"] == "16:9" and body["image_format"] == "png"
    assert "controls" not in body                         # the look is in the recipe, not the violet theme colours
    for words in ("miniature physical model", "limestone", "brass", "walnut", "never a real landmark",
                  "without any text, letters, logos, flags or people", "one stands open"):
        assert words in body["prompt"]


def test_the_flat_recipe_still_asks_for_a_vector_in_the_theme_colours():
    theme = load_theme()
    body = ill.request_body("data kept inside a border", theme, recipe_name="flat")
    assert body["model"] == "recraftv4_1_vector" and "image_format" not in body
    assert body["controls"]["background_color"] == {"rgb": ill._rgb(theme.ground)}
    for rule in ("No text", "no logos", "no real people", "no faces"):
        assert rule in body["prompt"]
    assert ill.API.endswith("/images/generations/vector") and ill.RASTER_API.endswith("/images/generations/raster")


def test_a_drawing_is_bought_once_then_served_from_the_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("RECRAFT_API_TOKEN", "t0k")
    monkeypatch.delenv("NO_SPEND", raising=False)
    http, theme = Http(), load_theme()
    path, bought = ill.fetch("agents passing work along a chain", theme, tmp_path, http=http, recipe_name="flat")
    assert bought and path.suffix == ".svg" and path.read_text().startswith("<?xml")
    assert http.posts[0][0] == ill.API and http.posts[0][1] == {"Authorization": "Bearer t0k"}
    again, bought2 = ill.fetch("agents passing work along a chain", theme, tmp_path, http=http, recipe_name="flat")
    assert again == path and not bought2 and len(http.posts) == 1      # the re-render paid nothing


def test_a_miniature_drawing_is_a_png_from_the_raster_endpoint(tmp_path, monkeypatch):
    monkeypatch.setenv("RECRAFT_API_TOKEN", "t0k")
    monkeypatch.delenv("NO_SPEND", raising=False)
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 64

    class PngHttp(Http):
        def get(self, url, timeout=None):
            r = Resp(text="")
            r.content = png
            return r

    http = PngHttp()
    path, bought = ill.fetch("a chip on a pedestal", load_theme(), tmp_path, http=http)
    assert bought and path.suffix == ".png" and path.read_bytes() == png and http.posts[0][0] == ill.RASTER_API
    page = ill.frame_html(path, 1920, 1080, load_theme())
    assert "data:image/png;base64," in page and "object-fit:cover" in page   # cropped to 16:9, never stretched


def test_no_token_and_test_runs_buy_nothing(tmp_path, monkeypatch):
    http, theme = Http(), load_theme()
    monkeypatch.delenv("RECRAFT_API_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="RECRAFT_API_TOKEN"):
        ill.fetch("a capability ceiling", theme, tmp_path, http=http, recipe_name="flat")
    monkeypatch.setenv("RECRAFT_API_TOKEN", "t0k")
    monkeypatch.setenv("NO_SPEND", "1")
    with pytest.raises(NoSpend):
        ill.fetch("a capability ceiling", theme, tmp_path, http=http)            # the default recipe too
    assert http.posts == []


def test_the_drawing_fills_the_frame_on_the_theme_ground():
    theme = load_theme()
    page = ill.page_html(SVG, 1920, 1080, theme)
    assert 'width="1820"' not in page and 'viewBox="0 0 1820 1024"' in page and theme.ground in page
    assert 'preserveAspectRatio="xMidYMid slice"' in page
    stretched = SVG.replace("<svg ", '<svg preserveAspectRatio="none" ')
    assert 'preserveAspectRatio="none"' not in ill.page_html(stretched, 1920, 1080, theme)   # Recraft's own setting


def test_the_director_and_the_standard_know_the_shot():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    assert "[Visual: illustration" in (root / "pipeline/scripting/director.py").read_text(encoding="utf-8")
    assert "[Visual: illustration" in (root / "config/visual_standard.md").read_text(encoding="utf-8")


def test_the_director_is_offered_illustrations_only_when_they_can_be_made(monkeypatch):
    from pipeline.scripting.director import system_prompt
    monkeypatch.delenv("RECRAFT_API_TOKEN", raising=False)
    off = system_prompt({}, "STD", "Arabic")
    assert "- Illustrations:" not in off and "an illustration of the idea" not in off
    assert "Do not use [Visual: illustration" in off and "- Lists:" in off and "- Our own clips" in off
    monkeypatch.setenv("RECRAFT_API_TOKEN", "t0k")
    on = system_prompt({}, "STD", "Arabic")
    assert "- Illustrations:" in on and "an illustration of the idea" in on
    assert "- Illustrations:" not in system_prompt({"visuals": {"illustrations": {"enabled": False}}}, "STD", "Arabic")
