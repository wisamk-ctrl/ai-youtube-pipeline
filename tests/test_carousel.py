"""The weekly LinkedIn carousel (founder 2026-12-07)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.publish import carousel  # noqa: E402

SCRIPT = "The UAE is training 80,000 federal employees. The goal: 50 per cent within two years."


class FakeClient:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

        class M:
            def create(inner, **kw):
                self.calls.append(kw)
                text = self.answers.pop(0)

                class B:
                    type = "text"

                b = B()
                b.text = text

                class R:
                    content = [b]
                return R()
        self.messages = M()


def _answer(number):
    return json.dumps({"cover": "UAE bets on agents", "close": "Watch it", "post": "Three stories. Which matters?",
                       "stories": [{"headline": "Agent plan", "number": number, "number_label": "employees",
                                    "what": "Training staff.", "why": "Half of operations.", "gulf": "A pace setter."}]})


def test_a_figure_not_in_the_script_is_sent_back_once(tmp_path):
    (tmp_path / "script.md").write_text(SCRIPT, encoding="utf-8")
    client = FakeClient([_answer("90,000"), _answer("80,000")])
    data = carousel.write(tmp_path, {"scripting": {"model": "m"}}, "en", client)
    assert data["unsupported"] == [] and data["stories"][0]["number"] == "80,000" and len(client.calls) == 2
    assert "90000" in client.calls[1]["messages"][-1]["content"]
    assert json.loads((tmp_path / "carousel.json").read_text(encoding="utf-8"))["lang"] == "en"


def test_arabic_digits_count_as_the_script_figures():
    assert carousel.figures("٨٠٬٠٠٠ موظف") == {"80000"}


def test_the_arabic_carousel_runs_right_to_left_and_the_english_one_does_not():
    data = json.loads(_answer("80,000"))
    ar, en = carousel.render_html(data, "ar", "https://youtu.be/x"), carousel.render_html(data, "en")
    assert 'dir="rtl"' in ar and "أسبوع الذكاء الاصطناعي" in ar and "https://youtu.be/x" in ar
    assert 'dir="ltr"' in en and en.count('class="page') == 3          # cover, one story, close


def test_a_document_post_uploads_waits_and_posts():
    from pipeline.publish.social import LinkedIn
    seen = []

    class R:
        def __init__(self, code=200, body=None, headers=None):
            self.status_code, self._b, self.headers, self.text = code, body or {}, headers or {}, ""

        def json(self):
            return self._b

    class H:
        def get(self, url, **kw):
            seen.append(("get", url))
            return R(body={"sub": "abc"} if "userinfo" in url else {"status": "AVAILABLE"})

        def post(self, url, **kw):
            seen.append(("post", url, kw.get("json")))
            if "initializeUpload" in url:
                return R(body={"value": {"uploadUrl": "https://up", "document": "urn:li:document:D"}})
            return R(201, headers={"x-restli-id": "urn:li:share:1"})

        def put(self, url, **kw):
            seen.append(("put", url))
            return R(201)

    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        res = LinkedIn("t", http=H(), sleep=lambda s: None).post_document(Path(f.name), "text", "Title")
    post = [s for s in seen if s[0] == "post" and s[1].endswith("/rest/posts")][0][2]
    assert post["content"]["media"] == {"title": "Title", "id": "urn:li:document:D"}
    assert res["url"].endswith("urn:li:share:1") and ("put", "https://up") in seen


def test_the_readers_choice_gets_its_own_slide_before_the_close():
    from pipeline.publish import carousel as c
    data = {"cover": "Your data, their cloud, whose rules?", "close": "Full episode on YouTube",
            "question": "Cloud or on-premises: which would your company trust?",
            "stories": [{"headline": "G42 opens a phase", "what": "a", "why": "b", "gulf": "c"}]}
    page = c.render_html(data, "en")
    assert page.count('<section class="page') == 4
    assert page.index("which would your company trust?") < page.index("Full episode on YouTube</h1>")


def test_instagram_carousel_posts_each_slide_then_the_carousel():
    from pipeline.publish.social import Instagram

    class Http:
        def __init__(self):
            self.posts = []

        def post(self, url, data, timeout):
            self.posts.append((url.rsplit("/", 1)[-1], {k: v for k, v in data.items() if k != "access_token"}))
            return R({"id": f"c{len(self.posts)}"})

        def get(self, url, params, timeout):
            return R({"status_code": "FINISHED", "permalink": "https://instagram.com/p/x"})

    class R:
        def __init__(self, body):
            self.body, self.status_code, self.ok = body, 200, True

        def json(self):
            return self.body

    http = Http()
    ig = Instagram("t", http=http, sleep=lambda s: None, uid="17")
    assert ig.post_carousel(["https://x/1.jpg", "https://x/2.jpg"], "caption") == "c4"
    assert [p[1].get("media_type") for p in http.posts] == [None, None, "CAROUSEL", None]
    assert http.posts[2][1]["children"] == "c1,c2" and http.posts[3][1] == {"creation_id": "c3"}


# ── Stand-alone Instagram carousel (founder 2027-01-01) ──────────────────────
GULF = "2027-01-04-carousel-gulf-cloud-en"


def _standalone(monkeypatch, tmp_path, action, week=GULF, comment="c9", hold=""):
    """Runs scripts/carousel.py on a copy of the approved file, with a fake Instagram; returns what was sent."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("carousel_script", ROOT / "scripts" / "carousel.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for d in ("config", "data", f"reviewed/{week}"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    (tmp_path / "config/settings.yaml").write_text("social: {}", encoding="utf-8")
    words = json.loads((ROOT / "reviewed" / week / "carousel.json").read_text(encoding="utf-8")) | {"hold": hold}
    (tmp_path / f"reviewed/{week}/carousel.json").write_text(json.dumps(words), encoding="utf-8")
    sent = []

    class Ig:
        def whoami(self): return "show"
        def permalink(self, mid): return "https://instagram.com/p/x"
        def post_carousel(self, urls, text): sent.append(("post", urls, text)); return "m1"
        def comment(self, mid, text): sent.append(("comment", mid, text)); return comment

    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import preview_media as pm
    monkeypatch.setattr(pm, "release_id", lambda *a: "1")
    monkeypatch.setattr(pm, "_gh", lambda *a, **k: None)
    monkeypatch.setattr(pm, "repo", lambda: "o/r")
    monkeypatch.setattr(pm, "url", lambda n: f"https://x/{n}")
    monkeypatch.setattr(m, "ROOT", tmp_path)
    monkeypatch.setattr(m, "_instagram", lambda cfg: Ig())
    monkeypatch.setattr(m.carousel, "render_pdf", lambda *a, **k: None)
    monkeypatch.setattr(m.carousel, "render_images",
                        lambda data, lang, d, stem, link="": [d / f"{stem}-{i:02d}.jpg" for i in range(1, len(data["slides"]) + 1)])
    monkeypatch.setenv("INSTAGRAM_GRAPH_TOKEN", "t")
    monkeypatch.setattr(sys, "argv", ["carousel.py", action, week, str(tmp_path / "x.pdf")])
    m.main()
    return sent


def test_a_standalone_carousel_posts_its_own_words_once(monkeypatch, tmp_path):
    data = json.loads((ROOT / "reviewed" / GULF / "carousel.json").read_text(encoding="utf-8"))
    sent = _standalone(monkeypatch, tmp_path, "instagram")
    assert [s[0] for s in sent] == ["post", "comment"] and len(sent[0][1]) == 8 and sent[0][1] == sorted(sent[0][1])
    assert sent[0][2] == data["caption"] and sent[1][2] == data["first_comment"]
    assert json.loads((tmp_path / "data/announced.json").read_text())[GULF]["instagram_carousel"] == "https://instagram.com/p/x"
    assert _standalone(monkeypatch, tmp_path, "instagram") == []


def test_a_carousel_on_hold_is_not_posted(monkeypatch, tmp_path):
    import pytest
    with pytest.raises(SystemExit, match="on hold, nothing posted: founder"):
        _standalone(monkeypatch, tmp_path, "instagram", hold="founder")
    assert not (tmp_path / "data/announced.json").exists()
    assert _standalone(monkeypatch, tmp_path, "render", hold="founder") == []


def test_render_never_posts_and_linkedin_is_refused(monkeypatch, tmp_path, capsys):
    import pytest
    assert _standalone(monkeypatch, tmp_path, "render") == []
    assert "@show. Nothing was posted." in capsys.readouterr().out and not (tmp_path / "data/announced.json").exists()
    for action in ("post", "draft"):
        with pytest.raises(SystemExit):
            _standalone(monkeypatch, tmp_path, action)


def test_the_approved_slides_are_all_drawn():
    data = json.loads((ROOT / "reviewed" / GULF / "carousel.json").read_text(encoding="utf-8"))
    page = carousel.render_html(data, "en")
    assert page.count('<section class="page') == 8 and page.count("/ 05</div>") == 5
    assert '<span class="gold">@aithisweekme</span>' in page and "*" not in page.split("<body>")[1]
    assert len(data["caption"]) < 2200 and data["caption"].count("#") == 5
