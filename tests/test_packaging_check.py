"""The packaging check (pipeline/publish/packaging_check.py): titles and thumbnails against the packaging lessons."""
import json
import random
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from pipeline.publish import packaging_check as pc

ROOT = Path(__file__).resolve().parents[1]


def _week(root: Path, name: str, plan: dict | None = None, meta: dict | None = None) -> Path:
    d = root / "reviewed" / name
    d.mkdir(parents=True)
    if plan is not None:
        (d / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    if meta is not None:
        (d / "meta.yaml").write_text(yaml.safe_dump(meta, allow_unicode=True), encoding="utf-8")
    return d


def _photo(path: Path, size=(1920, 1080), seed=1) -> None:
    """A picture behind words: many tones."""
    Image = pytest.importorskip("PIL.Image")
    rnd = random.Random(seed)
    im = Image.new("RGB", (192, 108))
    im.putdata([tuple(rnd.randrange(256) for _ in range(3)) for _ in range(192 * 108)])
    im.resize(size).save(path, "JPEG", quality=70)


def _card(path: Path, size=(1920, 1080)) -> None:
    """A flat text card: two tones."""
    Image = pytest.importorskip("PIL.Image")
    ImageDraw = pytest.importorskip("PIL.ImageDraw")
    im = Image.new("RGB", size, (240, 236, 250))
    ImageDraw.Draw(im).rectangle((300, 500, 1600, 800), fill=(30, 10, 70))
    im.save(path, "JPEG", quality=90)


def _levels(pkg, check: str) -> set[str]:
    return {f.level for f in pkg.findings if f.check == check}


def _run(root: Path, d: Path):
    return pc.check(pc.load(d, root), root)


def test_list_titles_fail_and_one_story_passes():
    assert pc.list_items("AI in the Middle East: Qatar, Egypt, Türkiye and Beyond", "en")
    assert pc.list_items("NVIDIA Loses Its CEO, Microsoft 365 Goes Dark, Anthropic's IPO Wobbles", "en")
    assert pc.list_items("الذكاء الاصطناعي في مصر وقطر وتركيا وباقي الشرق الأوسط", "ar") == ["مصر", "قطر", "تركيا", "باقي"]
    assert pc.list_items("شرح الذكاء الاصطناعي العربي: Jais وFalcon وALLaM وFanar", "ar")
    assert not pc.list_items("Why Anthropic Is Delaying Its Next AI Model", "en")
    assert not pc.list_items("One Tool, Three Laws", "en")
    assert not pc.list_items("The UAE's Plan to Train 80,000 People for AI Agents", "en")
    # two pairs split by a preposition are not a list of three
    assert not pc.list_items("قوانين الذكاء الاصطناعي وحماية البيانات في الإمارات والسعودية", "ar")
    assert not pc.list_items("600,000 ضد 35,000", "ar")
    assert not pc.list_items("لماذا أجّلت أنثروبيك نموذجها القادم؟", "ar")


def test_colloquial_words_are_caught_and_msa_passes():
    assert pc.colloquial_words("شو يعني هاد إلنا؟") == ["شو", "هاد"]
    assert pc.colloquial_words("ليش أجّلت أنثروبيك نموذجها") == ["ليش"]
    assert not pc.colloquial_words("لماذا أجّلت أنثروبيك نموذجها القادم؟")
    assert not pc.colloquial_words("من يكتب قواعد الذكاء الاصطناعي في منطقتنا؟")


def test_launch_and_sensitive_words():
    assert pc.launch_words("OpenAI Launches GPT-7 in the Gulf", "en") == ["Launches"]
    assert pc.launch_words("أطلقت OpenAI نموذجاً جديداً", "ar")
    assert not pc.launch_words("Why Anthropic Is Delaying Its Next AI Model", "en")
    strong, soft = pc.sensitive_words("AI on the War Front")
    assert strong == ["War"] and not soft
    assert pc.sensitive_words("الذكاء الاصطناعي في الحرب")[0]
    assert not any(pc.sensitive_words("The Cyberattack That Hit DoorDash"))
    assert pc.sensitive_words("The Attack on the Grid")[1] == ["Attack"]


def test_a_clean_arabic_episode_passes_everything(tmp_path):
    d = _week(tmp_path, "2099-W01", plan={"episode_title_ar": "لماذا أجّلت أنثروبيك نموذجها القادم؟",
                                          "thumbnail_text_ar": "من يكتب القواعد؟", "thumbnail_text_b_ar": "غير مؤكد",
                                          "title_options_ar": ["أ", "ب", "ج"]})
    _photo(d / "thumbnail.jpg")
    _photo(d / "thumbnail_b.jpg", seed=2)
    pkg = _run(tmp_path, d)
    assert pkg.language == "ar"
    assert not [f for f in pkg.findings if f.level != pc.PASS], pkg.findings
    for c in ("title_length", "one_story", "launch_angle", "msa_title", "sensitive_title", "question_on_a",
              "arabic_only_thumbnail", "msa_thumbnail", "thumbnail_a_size", "thumbnail_b_size", "thumbnail_a_picture"):
        assert _levels(pkg, c) == {pc.PASS}, c


def test_an_arabic_episode_breaking_the_lessons(tmp_path):
    d = _week(tmp_path, "2099-W02", plan={"episode_title_ar": "شو صار: OpenAI وGoogle وMeta تطلق نماذج",
                                          "thumbnail_text_ar": "AI ٣ نماذج"})
    _photo(d / "thumbnail.jpg", size=(1280, 720))
    pkg = _run(tmp_path, d)
    assert _levels(pkg, "one_story") == {pc.FAIL}
    assert _levels(pkg, "msa_title") == {pc.FAIL}
    assert _levels(pkg, "launch_angle") == {pc.CONSIDER}          # advisory, never a failure
    assert _levels(pkg, "arabic_only_thumbnail") == {pc.FAIL}
    assert _levels(pkg, "western_digits") == {pc.FAIL}
    assert _levels(pkg, "thumbnail_a_size") == {pc.FAIL}
    assert _levels(pkg, "thumbnail_b_image") == {pc.FAIL}
    assert _levels(pkg, "question_on_a") == {pc.CONSIDER}
    assert _levels(pkg, "title_options") == {pc.CONSIDER}


def test_english_edition_meta_wins_over_the_plan_and_limits(tmp_path):
    d = _week(tmp_path, "2099-W03-en", plan={"episode_title_en": "Old", "thumbnail_text_en": "OLD"},
              meta={"episode_title_en": "X" * 101, "thumbnail_text_en": "WAR IS COMING?"})
    _card(d / "thumbnail.jpg")
    pkg = _run(tmp_path, d)
    assert pkg.language == "en" and pkg.title == "X" * 101 and pkg.thumbnail_text_a == "WAR IS COMING?"
    assert _levels(pkg, "title_length") == {pc.FAIL}
    assert _levels(pkg, "sensitive_thumbnail") == {pc.FAIL}
    assert _levels(pkg, "thumbnail_a_picture") == {pc.CONSIDER}     # a flat card: no picture behind the words
    assert _levels(pkg, "thumbnail_a_size") == {pc.PASS}
    assert "msa_title" not in {f.check for f in pkg.findings}       # Arabic-only checks stay off for English


def test_a_long_title_is_a_consider_and_a_question_list_is_a_consider(tmp_path):
    d = _week(tmp_path, "2099-W04-en",
              plan={"episode_title_en": "G42, MGX and MBZUAI Explained: Who Runs AI in the UAE and Why It Matters?",
                    "thumbnail_text_en": "WHO RUNS UAE AI?"})
    pkg = _run(tmp_path, d)
    assert _levels(pkg, "title_length") == {pc.CONSIDER}
    assert _levels(pkg, "one_story") == {pc.CONSIDER}
    assert "G42, MGX, MBZUAI" in next(f.message for f in pkg.findings if f.check == "one_story")


def test_english_week_reads_its_title_from_the_arabic_meta_before_translate(tmp_path):
    _week(tmp_path, "2099-W05", meta={"episode_title_ar": "عنوان", "episode_title_en": "One Story Title",
                                      "thumbnail_text_en": "ON HOLD"})
    d = _week(tmp_path, "2099-W05-en")
    pkg = pc.load(d, tmp_path)
    assert pkg.title == "One Story Title" and pkg.thumbnail_text_a == "ON HOLD"


def test_the_founders_pick_wins_over_the_generated_thumbnail(tmp_path):
    d = _week(tmp_path, "2099-W06", plan={"episode_title_ar": "عنوان"})
    out = tmp_path / "output" / "2099-W06"
    out.mkdir(parents=True)
    _card(out / "thumbnail.png", size=(1280, 720))
    assert pc.thumbnail_path(out, "", tmp_path) == out / "thumbnail.png"
    _photo(d / "thumbnail.jpg")
    assert pc.thumbnail_path(out, "", tmp_path) == d / "thumbnail.jpg"


def test_an_image_over_2_mb_fails(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    d = _week(tmp_path, "2099-W07-en", plan={"episode_title_en": "One Story", "thumbnail_text_en": "WHY?"})
    rnd = random.Random(3)
    im = Image.frombytes("RGB", (1920, 1080), bytes(rnd.getrandbits(8) for _ in range(1920 * 1080 * 3)))
    im.save(d / "thumbnail.png")
    assert (d / "thumbnail.png").stat().st_size > pc.THUMB_MAX_BYTES
    assert _levels(_run(tmp_path, d), "thumbnail_a_bytes") == {pc.FAIL}


class _FakeClient:
    def __init__(self, answer: str):
        self.answer, self.calls = answer, []
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.answer)], usage=None)


def test_the_judgement_pass_uses_the_aux_model_and_reports(tmp_path):
    d = _week(tmp_path, "2099-W08", plan={"episode_title_ar": "عنوان واحد", "thumbnail_text_ar": "سؤال؟"})
    fake = _FakeClient('{"one_story": {"ok": true, "why": "one"}, "msa": {"ok": false, "why": "spoken"}, '
                       '"sensitive": {"ok": true, "why": "none"}}')
    cfg = {"scripting": {"model": "big", "aux_model": "small"}}
    pkg = pc.run([d], ai=True, root=tmp_path, client=fake, cfg=cfg)[0]
    assert fake.calls[0]["model"] == "small"
    assert _levels(pkg, "msa_judgement") == {pc.FAIL} and _levels(pkg, "one_story_judgement") == {pc.PASS}


def test_the_judgement_pass_is_optional(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    d = _week(tmp_path, "2099-W09", plan={"episode_title_ar": "عنوان"})
    pkg = pc.run([d], ai=True, root=tmp_path)[0]
    assert _levels(pkg, "judgement") == {pc.CONSIDER}
    broken = pc.run([d], ai=True, root=tmp_path, client=_FakeClient("not json"), cfg={"scripting": {"model": "m"}})[0]
    assert pc.CONSIDER in _levels(broken, "judgement")


def test_cli_markdown_json_and_exit_codes(tmp_path, capsys):
    d = _week(tmp_path, "2099-W10-en", plan={"episode_title_en": "Qatar, Egypt and Türkiye", "thumbnail_text_en": "WHY?"})
    assert pc.main([str(d)]) == 0                         # a warning: never fails a run by default
    md = capsys.readouterr().out
    assert "## 2099-W10-en (English)" in md and "- **FAIL** `one_story`" in md and "Not checked automatically" in md
    assert pc.main([str(d), "--strict"]) == 1
    capsys.readouterr()
    assert pc.main([str(d), "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert rows[0]["language"] == "en" and rows[0]["counts"]["FAIL"] >= 1
    assert {"level", "check", "message"} == set(rows[0]["findings"][0])
    assert pc.main([str(tmp_path / "nope")]) == 2


def test_runs_on_the_real_unreleased_explainers_without_network():
    folders = sorted(p for p in (ROOT / "reviewed").glob("2026-s2e0[1-7]*") if p.is_dir())
    if not folders:
        pytest.skip("no explainer folders")
    pkgs = pc.run(folders)
    assert all(p.title for p in pkgs)
    assert {p.language for p in pkgs} == {"ar", "en"}
