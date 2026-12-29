"""A photo that cannot be shown becomes a card, never an empty backdrop (2026-12-11, the Amodei Short: about 20 s of
plain violet under lines about Dario Amodei, Anthropic, OpenAI and Sam Jacobs, in English and in Arabic)."""
import logging
import shutil
from pathlib import Path

import pytest

from pipeline.post import photos, visual_assets, visual_check as vc, visuals
from pipeline.post.visuals import Shot

EN = ["Dario Amodei | Dario Amodei, CEO of Anthropic", "Anthropic headquarters", "OpenAI headquarters",
      "Sam Jacobs | Sam Jacobs, TIME editor-in-chief"]
AR = ["Dario Amodei | داريو أمودي, الرئيس التنفيذي لأنثروبيك", "Anthropic headquarters", "OpenAI headquarters",
      "Sam Jacobs | سام جيكوبز, رئيس تحرير تايم"]
AR_SCRIPT = """[Section: داريو أمودي يفوز بتكريم تايم]

[Visual: photo Dario Amodei | داريو أمودي, الرئيس التنفيذي لأنثروبيك]
مجلة تايم{TIME} اختارت داريو أمودي{Dario Amodei} من أنثروبيك{Anthropic} شخصية العام 2026.

[Visual: photo Anthropic headquarters]
هو شارك بتأسيس أنثروبيك، الشركة اللي ورا موديلات كلود{Claude} للذكاء الاصطناعي.

[Visual: photo OpenAI headquarters]
وحسب سيرته عند أنثروبيك، كان نائب رئيس الأبحاث بأوبن إيه آي{OpenAI}.

[Visual: title القرار لكم يا شركات الخليج]
طيب، بعد هالخبر، برأيكم الشركات بالخليج رح تثق بشركة ذكاء اصطناعي، هي نفسها بتحذّر من مخاطره؟
"""
NAMES_AR = {"Anthropic": "أنثروبيك", "OpenAI": "أوبن إيه آي", "TIME": "تايم"}


# ── What the card says ───────────────────────────────────────────────────────
def test_a_person_without_a_photo_gets_the_name_and_role_from_the_label():
    assert visual_assets.photo_card_text(EN[0], "en") == ("Dario Amodei, CEO of Anthropic", "name card")
    assert visual_assets.photo_card_text(EN[3], "en") == ("Sam Jacobs, TIME editor-in-chief", "name card")
    assert visual_assets.photo_card_text("Jeff Richards", "en") == ("Jeff Richards", "name card")   # no label: the subject


def test_an_arabic_episode_writes_the_label_in_arabic_with_an_arabic_comma():
    assert visual_assets.photo_card_text(AR[3], "ar") == ("سام جيكوبز، رئيس تحرير تايم", "name card")


def test_an_english_episode_never_shows_an_arabic_label():
    assert visual_assets.photo_card_text(AR[3], "en") == ("Sam Jacobs", "name card")


def test_a_building_without_a_pin_gets_the_company_name_not_the_word_headquarters():
    """Founder 2026-11-28: a card reading "OpenAI headquarters" was a placeholder. The card names the company."""
    assert visual_assets.photo_card_text("OpenAI headquarters", "en") == ("OpenAI", "title card")
    assert visual_assets.photo_card_text("Abu Dhabi National Oil Company head office", "en")[0] == "Abu Dhabi National Oil Company"


def test_an_arabic_episode_names_the_company_as_its_script_spells_it_else_in_latin():
    assert visual_assets.photo_card_text("OpenAI headquarters", "ar", NAMES_AR) == ("أوبن إيه آي", "title card")
    assert visual_assets.photo_card_text("Anthropic headquarters", "ar", NAMES_AR)[0] == "أنثروبيك"
    assert visual_assets.photo_card_text("Nvidia headquarters", "ar", NAMES_AR)[0] == "Nvidia"
    assert visual_assets.photo_card_text("OpenAI headquarters", "en", NAMES_AR)[0] == "OpenAI"


def test_a_bare_file_with_no_label_names_nobody():
    assert visual_assets.photo_card_text("File:X.jpg", "en") == ("", "")


# ── Wikimedia 429 ────────────────────────────────────────────────────────────
class R:
    def __init__(self, code, headers=None, content=b"img", data=None):
        self.status_code, self.headers, self.content, self._data = code, headers or {}, content, data or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"{self.status_code} Client Error: Too Many Requests")

    def json(self):
        return self._data


class Http:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def get(self, url, **kw):
        self.calls.append((url, kw))
        return self.answers.pop(0)


FOUND = {"file": "https://upload.wikimedia.org/wikipedia/commons/f/fc/Sam.jpg?utm_source=commons.wikimedia.org",
         "title": "File:Sam.jpg"}
THUMB = "https://thumb.wikimedia.org/wikipedia/commons/thumb/f/fc/Sam.jpg/1280px-Sam.jpg"
THUMB_API = {"query": {"pages": {"1": {"title": "File:Sam.jpg", "imageinfo": [{"thumburl": THUMB}]}}}}


def test_the_user_agent_names_the_project_page_and_no_email():
    ua = photos.UA["User-Agent"]
    assert "github.com/wisamk-ctrl/ai-youtube-pipeline" in ua and "@" not in ua and ua.startswith("ai-youtube-pipeline/")


def test_a_short_retry_after_does_not_shorten_our_own_wait(tmp_path, monkeypatch):
    """2026-12-11: Retry-After replaced the 20/60/120 s waits, and four tries were over in about 30 s."""
    waits = []
    monkeypatch.setattr("time.sleep", waits.append)
    monkeypatch.setattr(photos, "commons_search", lambda *a, **k: dict(FOUND))
    http = Http([R(429, {"Retry-After": "1"}), R(429, {"Retry-After": "90"}), R(200)])
    dest, _ = photos.fetch_photo("File:Sam.jpg", tmp_path, http=http)
    assert waits == [20, 90] and dest.read_bytes() == b"img"
    assert all(k["headers"] == photos.UA for _, k in http.calls)


def test_a_file_still_refused_is_asked_for_as_a_standard_thumbnail(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr("time.sleep", lambda s: None)
    monkeypatch.setattr(photos, "commons_search", lambda *a, **k: dict(FOUND))
    http = Http([R(429), R(429), R(429), R(200, data=THUMB_API), R(200, content=b"thumb")])
    with caplog.at_level(logging.WARNING, logger="pipeline.post.photos"):
        dest, _ = photos.fetch_photo("Sam Jacobs", tmp_path, http=http)
    assert dest.read_bytes() == b"thumb" and http.calls[-1][0] == THUMB
    assert http.calls[3][1]["params"]["iiurlwidth"] == photos.THUMB_WIDTH
    assert "429" in caplog.text and "thumbnail" in caplog.text


def test_a_photo_refused_to_the_end_raises_and_leaves_no_file(tmp_path, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    monkeypatch.setattr(photos, "commons_search", lambda *a, **k: dict(FOUND))
    http = Http([R(429), R(429), R(429), R(200, data=THUMB_API), R(429), R(429)])
    with pytest.raises(RuntimeError, match="429"):
        photos.fetch_photo("Sam Jacobs", tmp_path, http=http)
    assert not list(tmp_path.iterdir())


def test_a_photo_already_in_the_cache_is_not_downloaded_again(tmp_path, monkeypatch):
    """The Arabic twin renders after the English Short's photo is in the shared cache: no second request."""
    monkeypatch.setattr(photos, "commons_search", lambda *a, **k: dict(FOUND))
    first = Http([R(200)])
    photos.fetch_photo("Sam Jacobs", tmp_path, http=first)
    again = Http([])
    dest, _ = photos.fetch_photo("Sam Jacobs", tmp_path, http=again)
    assert dest.exists() and again.calls == []


# ── The Arabic twin's opening photo ──────────────────────────────────────────
def test_latin_glosses_in_arabic_captions_are_not_counted_as_spoken_words():
    segs = [(0.0, 2.35, "مجلة تايم (TIME) اختارت داريو أمودي (Dario Amodei)"), (2.4, 5.67, "من أنثروبيك (Anthropic) شخصية العام 2026")]
    assert len(visuals.word_clock(segs)) == 10                      # the ten words that are said
    assert len(visuals.word_clock([(0.0, 3.0, "Anthropic (the Claude maker) began trading")])) == 6   # English: as before


def test_the_arabic_twin_keeps_its_opening_photo(tmp_path):
    """2026-12-11: the glosses ran the word clock fast, «photo Dario Amodei» ended at 2.4 s, under the 3 s minimum,
    and was merged away: the Arabic Short opened on nine seconds of "Anthropic headquarters" backdrop."""
    srt = tmp_path / "s.srt"
    caps = [(0.0, 2.35, "مجلة تايم (TIME) اختارت داريو أمودي (Dario Amodei)"), (2.4, 5.67, "من أنثروبيك (Anthropic) شخصية العام 2026"),
            (5.72, 9.13, "هو شارك بتأسيس أنثروبيك، الشركة اللي ورا موديلات"), (9.18, 11.07, "كلود (Claude) للذكاء الاصطناعي"),
            (11.12, 14.45, "وحسب سيرته عند أنثروبيك، كان نائب رئيس الأبحاث"), (14.5, 15.95, "بأوبن إيه آي (OpenAI)"),
            (16.0, 20.0, "طيب، بعد هالخبر، برأيكم الشركات بالخليج رح تثق"), (20.05, 24.0, "بشركة ذكاء اصطناعي، هي نفسها بتحذّر من مخاطره؟")]

    def ts(x):
        return f"00:00:{int(x):02d},{round((x % 1) * 1000):03d}"
    srt.write_text("\n\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}" for i, (a, b, t) in enumerate(caps, 1)), encoding="utf-8")
    shots = visuals.plan(AR_SCRIPT, 24.0, srt, 130, min_shot=3.0, max_visual=9.0, corner=False, face_mode="minimal", face_only=[])
    assert [(s.payload.split(" |")[0], s.start) for s in shots[:3]] == [
        ("Dario Amodei", 0.0), ("Anthropic headquarters", 5.72), ("OpenAI headquarters", 11.12)]


# ── The visual check ─────────────────────────────────────────────────────────
class NoDoubts:
    """A finder that sees nothing wrong, whatever it is shown (the Arabic twin's check on 2026-12-11)."""
    def __init__(self):
        self.calls = []
        self.messages = type("M", (), {"parse": self.parse})()

    def parse(self, **kw):
        self.calls.append(kw)
        ns = [int(c["text"].split("Shot ")[1].split()[0]) for c in kw["messages"][0]["content"]
              if c.get("type") == "text" and c["text"].startswith("Shot ")]
        out = vc.Findings(shots=[vc.Finding(shot=n, seen="x", problem="none", confidence=0.1, severity="minor", why="") for n in ns])
        return type("Resp", (), {"stop_reason": "end_turn", "parsed_output": out, "usage": None})()


@pytest.mark.parametrize("lang,payloads", [("en", EN), ("ar", AR)])
def test_an_empty_placeholder_under_a_photo_cue_is_flagged_in_any_language(tmp_path, monkeypatch, lang, payloads):
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(vc, "grab", lambda video, t, dest, width=960: dest.write_bytes(b"\xff\xd8x") or True)
    monkeypatch.setattr(vc, "sheet", lambda frames, dest, cols=6: None)
    monkeypatch.setattr(vc, "fingerprint", lambda path: "0x0")
    shots = [Shot("visual", "photo", payloads[0], 0.0, 5.0, ["photo: File:Dario Amodei at TechCrunch Disrupt 2023 05.jpg (CC BY 2.0)"]),
             Shot("visual", "photo", payloads[1], 5.0, 9.4, ["no checked photo; house network animation", "reused from the last render"]),
             Shot("visual", "photo", payloads[2], 9.4, 13.7, ["no checked photo; house backdrop"]),
             Shot("visual", "photo", payloads[3], 13.7, 18.3, ["asset failed: 429 Client Error", "asset failed; house backdrop"]),
             Shot("visual", "photo", "Jensen Huang | Jensen Huang, Nvidia CEO", 18.3, 23.0,
                  ["photo not fetched: 429 Client Error; name card instead"])]
    client = NoDoubts()
    cfg = {"scripting": {"model": "opus", "aux_model": "sonnet"}, "visuals": {"min_shot_seconds": 3.0}}
    res = vc.check(tmp_path, tmp_path / "final.mp4", shots, {}, [], cfg, client, lang, sting=None)
    assert [(f["n"], f["problem"], f["severity"]) for f in res["flags"]] == [(2, "blank", "major"), (3, "blank", "major"), (4, "blank", "major")]
    assert "OpenAI headquarters" in res["flags"][1]["why"] and "house backdrop" in res["flags"][1]["why"]
    assert not vc.one_line(res).startswith("✅")
    assert vc.gate(tmp_path, tmp_path, mode="block")[0] is False
    shown = [c["text"] for k in client.calls for c in k["messages"][0]["content"] if c.get("type") == "text"]
    assert any(t.startswith("Shot 1 ") for t in shown)                       # the real photo is still looked at
    assert not any(t.startswith(("Shot 2 ", "Shot 3 ", "Shot 4 ", "Shot 5 ")) for t in shown)   # code knows; no call spent


def test_a_name_card_in_place_of_a_photo_is_one_of_our_cards_not_a_fault():
    r = {"n": 1, "mode": "visual", "kind": "photo", "payload": "Sam Jacobs | Sam Jacobs, TIME editor-in-chief",
         "notes": ["photo not fetched: 429; name card instead"]}
    assert vc.photo_fallback(r) == "card" and not vc.looked_at(r) and vc.missing_photos([r]) == []
    r2 = dict(r, notes=["no hand-checked photo of this building in config/photo_pins.yaml; title card instead",
                        "asset failed: boom", "asset failed; house backdrop"])
    assert vc.photo_fallback(r2) == "empty"                                  # the card failed too: flagged
    assert vc.photo_fallback(dict(r, notes=["photo: File:X.jpg (CC BY 2.0)"])) == ""
    assert vc.photo_fallback(dict(r, kind="stock", notes=["no stock result; house backdrop"])) == ""


def test_the_brief_calls_a_photo_shot_with_only_our_background_blank():
    assert "photo that was asked for is missing" in vc.BRIEF


# ── The four Amodei shots, drawn ─────────────────────────────────────────────
def _chromium_ok() -> bool:
    try:
        with visual_assets.Renderer(64, 36):
            return True
    except Exception:
        return False


needs_tools = pytest.mark.skipif(not shutil.which("ffmpeg") or not _chromium_ok(), reason="needs ffmpeg and Chromium")


@needs_tools
@pytest.mark.parametrize("lang,payloads", [("en", EN), ("ar", AR)])
def test_the_four_amodei_shots_never_fall_to_an_empty_backdrop(tmp_path, monkeypatch, caplog, lang, payloads):
    """No photo for any of them (Wikimedia refuses the people, the buildings have no pin): four cards, four
    warnings that say why, and no house shot."""
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    pages = []
    real = visual_assets.title_html
    monkeypatch.setattr(visual_assets, "title_html", lambda text, *a, **k: (pages.append(text), real(text, *a, **k))[1])

    def refused(subject, cache, http=None, avoid=None):
        if photos.is_place(subject):
            return None
        raise RuntimeError("429 Client Error: Too Many Requests for url: https://upload.wikimedia.org/x.jpg")
    monkeypatch.setattr(photos, "fetch_photo", refused)
    monkeypatch.setattr(photos, "pinned", lambda who, path=None: None if photos.is_place(who) else "File:X.jpg")
    out = tmp_path / f"2026-12-11-brk-amodei-time-person-year-{lang}"
    out.mkdir()
    if lang == "ar":
        (out / "script.md").write_text(AR_SCRIPT, encoding="utf-8")
    shots = [Shot("visual", "photo", p, 4.0 * k, 4.0 * k + 4.0) for k, p in enumerate(payloads)]
    cfg = {"language": lang, "visuals": {"width": 320, "height": 180, "fps": 25}}
    with caplog.at_level(logging.WARNING, logger="pipeline.post.visual_assets"):
        clips, credits = visual_assets.build(shots, [], cfg, out)
    assert set(clips) == {0, 1, 2, 3} and all(Path(p).exists() and Path(p).stat().st_size for p in clips.values())
    assert credits == []
    want = {"en": ["Dario Amodei, CEO of Anthropic", "Anthropic", "OpenAI", "Sam Jacobs, TIME editor-in-chief"],
            "ar": ["داريو أمودي، الرئيس التنفيذي لأنثروبيك", "أنثروبيك", "أوبن إيه آي", "سام جيكوبز، رئيس تحرير تايم"]}[lang]
    assert pages == want
    for s in shots:
        assert not any("house" in n for n in s.notes), s.notes
        assert any(n.endswith(("name card instead", "title card instead")) for n in s.notes)
    recs = vc.records(shots, clips, [])
    assert [vc.photo_fallback(r) for r in recs] == ["card"] * 4 and vc.missing_photos(recs) == []
    warned = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warned) == 4 and all(f"Shot {k} " in warned[k] for k in range(4))
    assert "429" in warned[0] and "photo_pins.yaml" in warned[1] and "429" in warned[3]


@needs_tools
@pytest.mark.parametrize("lang,payload,card", [
    ("en", "Melvin Johnson | Melvin Johnson, Gemini post-training lead", "Melvin Johnson, Gemini post-training lead"),
    ("ar", "Melvin Johnson | ملفن جونسون, قائد التدريب اللاحق لجيميناي", "ملفن جونسون، قائد التدريب اللاحق لجيميناي")])
def test_a_person_without_an_approved_photo_is_a_name_card_and_nothing_is_searched(tmp_path, monkeypatch, lang, payload, card):
    """2026-12-23: the search found a photo of two strangers for this name."""
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    pages, asked = [], []
    real = visual_assets.title_html
    monkeypatch.setattr(visual_assets, "title_html", lambda text, *a, **k: (pages.append(text), real(text, *a, **k))[1])
    monkeypatch.setattr(photos, "fetch_photo", lambda *a, **k: asked.append(a))
    out = tmp_path / f"2026-12-23-brk-x-{lang}"
    out.mkdir()
    shots = [Shot("visual", "photo", payload, 0.0, 4.0)]
    clips, credits = visual_assets.build(shots, [], {"language": lang, "visuals": {"width": 320, "height": 180, "fps": 25}}, out)
    assert pages == [card] and asked == [] and credits == []
    assert vc.photo_fallback(vc.records(shots, clips, [])[0]) == "card"


def test_a_company_with_a_small_word_in_its_name_keeps_the_whole_name():
    """Founder 2026-12-29: the Indian banks Short showed «State Bank» and «Bank» for State Bank of India and Bank of
    Maharashtra, because the name was cut at "of"."""
    card = lambda subject: visual_assets.photo_card_text(subject, "en")[0]
    assert card("State Bank of India headquarters") == "State Bank of India"
    assert card("Bank of Maharashtra headquarters") == "Bank of Maharashtra"
    assert card("The Economist offices") == "The Economist"
    assert card("Procter and Gamble head office") == "Procter and Gamble"
    assert card("OpenAI office in London") == "OpenAI" and card("the headquarters of OpenAI") == ""
    # an Arabic episode's label is what the card says
    assert visual_assets.photo_card_text("Bank of Maharashtra headquarters | بنك ماهاراشترا", "ar")[0] == "بنك ماهاراشترا"
