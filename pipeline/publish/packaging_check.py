"""The packaging check (founder 2026-12-16): an episode's title and thumbnails against the channel's packaging lessons,
for the Arabic and the English edition. A warning, never a gate: it holds nothing back (the founder decides later
whether a FAIL should block a publish).

CLI (a stable interface: other tools, such as the x10 review, call it):

    python -m pipeline.publish.packaging_check <folder> [<folder> ...] [--json] [--ai] [--look] [--strict] [--post <week>]

    <folder>   a week folder: reviewed/<week> (before a render) or output/<week> (after apply_reviewed). The edition
               comes from the folder name (`-en` = English, else Arabic, pipeline/language.py).
    --json     print a JSON list instead of Markdown: one object per folder, {"folder", "week", "language", "title",
               "thumbnail_text_a", "thumbnail_text_b", "thumbnail_a", "thumbnail_b", "findings": [{"level", "check",
               "message"}], "counts": {"FAIL", "CONSIDER", "PASS"}}. `level` is FAIL, CONSIDER or PASS.
    --ai       also ask the aux model (settings `scripting.aux_model`, through pipeline.budget.anthropic_client) for
               the judgement calls: one story or a list, MSA or colloquial (Arabic), sensitive-event bait. Needs
               ANTHROPIC_API_KEY; without it, or when the call fails, a CONSIDER line says so. Off by default: the
               deterministic checks never need it.
    --look     also show each thumbnail image to the aux model and ask whether its words overlap other words or the
               face, run past the frame, or cannot be read on the picture (founder 2026-12-22: the W50/W51 B
               thumbnails). For hand-made thumbnails, which have no layout record. Needs ANTHROPIC_API_KEY; without
               it a CONSIDER line says so. Off by default.
    --strict   exit 1 when any FAIL is found (default: exit 0 whatever the findings; 2 for a folder that is missing).
    --post W   also post the Markdown report on week W's review issue (scripts/review_issue.py note).

Output (Markdown): per folder a heading, the stored title and thumbnail words, then one line per check:
`- **FAIL** `check`: message`, `- **CONSIDER** ...`, `- **PASS** ...`, then a count line.

Where the packaging lives: the title is `episode_title_<lang>`, the thumbnail words `thumbnail_text_<lang>` (A) and
`thumbnail_text_b_<lang>` (B), from plan.json overlaid by meta.yaml (scripts/apply_reviewed.apply_meta: meta wins).
The images are the founder's pick, reviewed/<week>/thumbnail.jpg|png and thumbnail_b.jpg|png, else the generated
thumbnail.png / thumbnail_b.png in the folder (as youtube_upload.thumbnail_file picks them).

The lessons and their sources: docs/research/2026-12-15-channels-review.md (one story per title; security and money
beat launches), config/monetisation_playbook.md (title length, no conflict imagery or sensitive bait, three title
options), the W50 thumbnails (commits a9526ce3, b16baa14, 51256604: MSA, the question on A, B for Test & Compare,
the story's own picture, 1920x1080), W51 (PR #376: one-story title), YouTube's limits (100-character title, 2 MB
thumbnail; pipeline/publish/description.py, youtube_upload.py), W50/W51 B (2026-12-22: overlapping and cut-off words;
the layout record pipeline/post/thumb_layout.py for generated thumbnails, `--look` for any).
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

FAIL, CONSIDER, PASS = "FAIL", "CONSIDER", "PASS"
TITLE_LIMIT = 100              # YouTube refuses more (description.TITLE_LIMIT)
TITLE_SHOWN = 70               # search and suggestions cut a title about here; the playbook aims at 50 to 60
THUMB_SIZE = (1920, 1080)      # founder 2026-12-13 (W50 thumbnails)
THUMB_MAX_BYTES = 2 * 1024 * 1024   # thumbnails().set refuses more
FLAT_ENTROPY = 5.0             # grey-level entropy of a 160x90 copy: a flat text card ~2.4, a photo behind words 6.4+

NOT_CHECKED = [
    "Whether the picture behind the words is the story's own (not a generic backdrop): the check sees only whether "
    "there is a picture at all.",
    "Conflict imagery in the picture itself: only the words are checked.",
    "The words printed on the thumbnail image: they are not read from the picture (no OCR); the stored "
    "thumbnail_text fields are checked, and a hand-made thumbnail can differ from them.",
    "Overlapping or cut-off words on a hand-made thumbnail: measured only on thumbnails phase post renders "
    "(thumbnail_layout.json); a hand-made one is read only with --look.",
    "MSA against colloquial beyond a word list, and one story against a list beyond the punctuation pattern: "
    "judgement calls, made by the model only with --ai.",
]

_AR_LETTER = re.compile(r"[ء-يٱ-ۓ]")
_LATIN = re.compile(r"[A-Za-z]")
_EASTERN_DIGIT = re.compile(r"[٠-٩۰-۹]")
_TASHKEEL = re.compile(r"[ً-ٰٟـ]")
_QUESTION = re.compile(r"[?؟]")

# Jordanian / other spoken forms that never belong in an MSA title or thumbnail (config/style_guide.md §1 lists the
# show's spoken words; written text is MSA, founder 2026-12-08 and 2026-12-13).
COLLOQUIAL = {
    "شو", "ليش", "هيك", "كتير", "مش", "منيح", "منيحة", "هلا", "هلأ", "هلق", "هسا", "هسه", "بدي", "بدنا", "بدك", "بده",
    "بدها", "بدهم", "اشي", "إشي", "هاد", "هاي", "هدول", "هون", "لسا", "رح", "بنحكي", "بيحكي", "خلينا", "نبلش", "اللي",
    "عشان", "علشان", "زي", "كمان", "بس", "وين", "ايش", "إيش", "شلون", "وايد", "يبي", "ازاي", "إزاي", "دلوقتي", "عايز",
    "تلاتة", "تلات", "حكي", "مين", "ليه", "قديش", "هيدا", "هيدي", "منشان", "بدو",
}
# A spoken form only when it stands alone (with "و" before it, it is ordinary MSA: «ومين» is not a word).
_AR_PREPOSITIONS = {"في", "من", "على", "إلى", "الى", "عن", "مع", "بين", "حول", "ضد", "عبر", "لدى", "منذ", ":", "-"}
# Words that start with و but are not "and ...".
_WAW_WORDS = {"وسام", "وزير", "وزارة", "وزراء", "واتساب", "وكيل", "وكلاء", "وظائف", "وظيفة", "وادي", "وطني", "وطنية",
              "وكالة", "وسائل", "وسيلة", "واقع", "واقعي", "وقت", "وقود", "ولاية", "ولايات", "وحدة", "وثيقة", "وجه",
              "وراء", "وفق", "وفقا", "وضع", "وصول", "ويب", "واحد", "واحدة", "ورقة", "وعود", "وعد"}

LAUNCH_EN = re.compile(r"\b(launch(es|ed|ing)?|unveil(s|ed|ing)?|releas(es|ed|ing)|debut(s|ed)?|introduc(es|ed|ing)|"
                       r"announc(es|ed|ing)|roll(s|ed)? out|ships|shipped|opens|new model)\b", re.I)
LAUNCH_AR = {"تطلق", "يطلق", "أطلقت", "اطلقت", "أطلق", "اطلق", "إطلاق", "اطلاق", "تكشف", "يكشف", "كشفت", "تعلن",
             "يعلن", "أعلنت", "اعلنت", "تطرح", "يطرح", "طرحت", "تدشن", "يدشن", "دشنت"}
SENSITIVE_EN = re.compile(r"\b(wars?|missiles?|bomb(s|ing|ed)?|air ?strikes?|killed|killing|deaths?|dead|massacres?|"
                          r"terror(ism|ist|ists)?|gaza|genocide|invasion|hostages?|assassinat\w*|explosions?)\b", re.I)
SOFT_EN = re.compile(r"\b(?<!cyber)(?<!cyber )(attack(s|ed)?|strikes?|conflict|crisis|shock(ing)?|chaos|panic|"
                     r"collapse[sd]?)\b", re.I)
SENSITIVE_AR = {"حرب", "الحرب", "حروب", "صاروخ", "صواريخ", "قصف", "غارة", "غارات", "قتلى", "قتل", "مقتل", "مجزرة",
                "إرهاب", "ارهاب", "إرهابي", "ارهابي", "غزة", "إبادة", "ابادة", "اجتياح", "رهائن", "اغتيال", "انفجار"}
SOFT_AR = {"هجوم", "هجمات", "صراع", "أزمة", "ازمة", "ضربة", "صدمة", "فوضى", "انهيار"}


@dataclass
class Finding:
    level: str
    check: str
    message: str


@dataclass
class Package:
    folder: str
    week: str
    language: str
    title: str = ""
    thumbnail_text_a: str = ""
    thumbnail_text_b: str = ""
    thumbnail_a: str = ""
    thumbnail_b: str = ""
    title_options: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    def add(self, level: str, check: str, message: str) -> None:
        self.findings.append(Finding(level, check, message))

    def counts(self) -> dict[str, int]:
        return {k: sum(f.level == k for f in self.findings) for k in (FAIL, CONSIDER, PASS)}


# ── Loading ──────────────────────────────────────────────────────────────────
def _language(name: str) -> str:
    from pipeline.language import week_language
    return week_language(name)


def _meta(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    import yaml
    over = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {k: v for k, v in over.items() if isinstance(v, (str, list, int)) and not isinstance(v, bool)}


def packaging_data(folder: Path, root: Path = ROOT) -> dict[str, Any]:
    """plan.json overlaid by the folder's meta.yaml and reviewed/<week>/meta.yaml (meta wins, as apply_meta)."""
    data: dict[str, Any] = {}
    plan = folder / "plan.json"
    if plan.is_file():
        data.update(json.loads(plan.read_text(encoding="utf-8")))
    data.update(_meta(folder / "meta.yaml"))
    reviewed = root / "reviewed" / folder.name
    if reviewed.resolve() != folder.resolve():
        data.update(_meta(reviewed / "meta.yaml"))
    from pipeline.language import source_week
    src = source_week(folder.name)
    if src != folder.name:      # an English week before phase translate: the Arabic week's meta.yaml carries its *_en
        for k, v in _meta(root / "reviewed" / src / "meta.yaml").items():
            if k.endswith("_en"):
                data.setdefault(k, v)
    return data


def thumbnail_path(folder: Path, side: str = "", root: Path = ROOT) -> Path | None:
    """The image the upload would send for side A (side="") or the B image (side="_b"): the founder's pick in
    reviewed/<week>/ first, then the generated one in the folder."""
    reviewed = root / "reviewed" / folder.name
    for p in (reviewed / f"thumbnail{side}.jpg", reviewed / f"thumbnail{side}.png",
              folder / f"thumbnail{side}.png", folder / f"thumbnail{side}.jpg"):
        if p.is_file():
            return p
    return None


def load(folder: Path, root: Path = ROOT) -> Package:
    lang = _language(folder.name)
    data = packaging_data(folder, root)
    a, b = thumbnail_path(folder, "", root), thumbnail_path(folder, "_b", root)
    opts = data.get(f"title_options_{lang}") or []
    return Package(folder=str(folder), week=folder.name, language=lang,
                   title=str(data.get(f"episode_title_{lang}") or "").strip(),
                   thumbnail_text_a=str(data.get(f"thumbnail_text_{lang}") or "").strip(),
                   thumbnail_text_b=str(data.get(f"thumbnail_text_b_{lang}") or data.get("thumbnail_text_b") or "").strip(),
                   thumbnail_a=_rel(a, root), thumbnail_b=_rel(b, root),
                   title_options=[str(t) for t in opts] if isinstance(opts, list) else [])


def _rel(p: Path | None, root: Path) -> str:
    if p is None:
        return ""
    try:
        return str(p.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(p)


# ── Text helpers ─────────────────────────────────────────────────────────────
def _norm_ar(word: str) -> str:
    w = _TASHKEEL.sub("", word)
    w = re.sub(r"[«»\"'.,،؛:!?؟()\[\]]", "", w)
    return w.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")


def _ar_tokens(text: str) -> list[str]:
    return [t for t in (_TASHKEEL.sub("", x) for x in re.split(r"\s+", text)) if t]


def colloquial_words(text: str) -> list[str]:
    """Spoken (non-MSA) words in an Arabic text, from the COLLOQUIAL list."""
    norm = {_norm_ar(w) for w in COLLOQUIAL}
    out = []
    for tok in _ar_tokens(text):
        bare = re.sub(r"[«»\"'.,،؛:!?؟()\[\]]", "", tok)
        if _norm_ar(bare) in norm:
            out.append(bare)
    return out


def _segments(title: str) -> list[str]:
    return [s.strip() for s in re.split(r"[:|?؟]| - | – | — ", title) if s.strip()]


def list_items(title: str, lang: str) -> list[str]:
    """The longest list of 3+ items in the title ("X, Y and Z", «X وY وZ»), else []."""
    best: list[str] = []
    for seg in _segments(title):
        if lang == "ar" or _AR_LETTER.search(seg):
            items = _ar_list(seg)
        else:
            items = _en_list(seg)
        if len(items) > len(best):
            best = items
    return best if len(best) >= 3 else []


_LIST_COMMA = re.compile(r",(?!\d)|(?<!\d),|،")


def _en_list(seg: str) -> list[str]:
    parts = [p.strip() for p in _LIST_COMMA.split(seg)]
    if len(parts) < 2:
        return []
    m = re.match(r"(.+?)\s+(?:and|&)\s+(.+)", parts[-1])
    if m:
        parts = parts[:-1] + [m.group(1), m.group(2)]
    parts = [re.sub(r"\s+(Explained|Explainer)$", "", p, flags=re.I) for p in parts if p]
    # a list names things: short items (a clause after a comma is not a list)
    return parts if len(parts) >= 3 and all(len(p.split()) <= 4 for p in parts[1:]) else []


def _ar_list(seg: str) -> list[str]:
    """«X وY وZ» (or «X، Y وZ»): and-words close together with no preposition between them."""
    toks = _ar_tokens(_LIST_COMMA.sub(" و", seg))
    merged: list[str] = []
    i = 0
    while i < len(toks):                       # a detached «و» joins the word after it
        if toks[i] == "و" and i + 1 < len(toks):
            merged.append("و" + toks[i + 1])
            i += 2
        else:
            merged.append(toks[i])
            i += 1
    waw_words = {_norm_ar(w) for w in _WAW_WORDS}
    best: list[str] = []
    run: list[str] = []
    last = -1
    for i, t in enumerate(merged):
        bare = re.sub(r"[«»\"'.!?؟()]", "", t)
        if not (bare.startswith("و") and len(bare) > 2 and _norm_ar(bare) not in waw_words):
            continue
        if run and i - last <= 3 and not any(x in _AR_PREPOSITIONS for x in merged[last + 1:i]):
            run.append(bare[1:])
        else:
            if len(run) > len(best):
                best = run
            prev = merged[i - 1] if i else ""
            run = [prev, bare[1:]] if prev and prev not in _AR_PREPOSITIONS else [bare[1:]]
        last = i
    if len(run) > len(best):
        best = run
    return best if len(best) >= 3 else []


def launch_words(text: str, lang: str) -> list[str]:
    if lang == "en" or not _AR_LETTER.search(text):
        return [m.group(0) for m in LAUNCH_EN.finditer(text)]
    launch = {_norm_ar(w) for w in LAUNCH_AR}
    out = []
    for t in _ar_tokens(text):
        n = _norm_ar(t)
        if n in launch or (n[:1] in "وف" and n[1:] in launch):
            out.append(t)
    return out + [m.group(0) for m in LAUNCH_EN.finditer(text)]


def sensitive_words(text: str) -> tuple[list[str], list[str]]:
    """(strong, soft) sensitive-event words in a title or thumbnail text, in either language."""
    strong = [m.group(0) for m in SENSITIVE_EN.finditer(text)]
    soft = [m.group(0) for m in SOFT_EN.finditer(text)]
    s_ar, f_ar = {_norm_ar(w) for w in SENSITIVE_AR}, {_norm_ar(w) for w in SOFT_AR}
    for t in _ar_tokens(text):
        n = _norm_ar(t)
        n2 = n[1:] if n[:1] in "وفب" else n
        n3 = n2[2:] if n2.startswith("ال") else n2
        if n in s_ar or n2 in s_ar or n3 in s_ar:
            strong.append(t)
        elif n in f_ar or n2 in f_ar or n3 in f_ar:
            soft.append(t)
    return strong, soft


# ── Image helpers ────────────────────────────────────────────────────────────
def image_facts(path: Path) -> dict[str, Any]:
    """Size, format, bytes and grey-level entropy (a flat card is low, a photo behind words is high)."""
    from PIL import Image
    with Image.open(path) as im:
        w, h = im.size
        fmt = im.format or ""
        g = im.convert("L").resize((160, 90))
        hist = g.histogram()
    n = sum(hist) or 1
    ent = -sum(c / n * math.log2(c / n) for c in hist if c)
    return {"width": w, "height": h, "format": fmt, "bytes": path.stat().st_size, "entropy": round(ent, 2)}


# ── Checks ───────────────────────────────────────────────────────────────────
def check(pkg: Package, root: Path = ROOT) -> Package:
    """Every deterministic check on one edition; appends to pkg.findings and returns pkg."""
    _check_title(pkg)
    _check_words(pkg)
    _check_image(pkg, "A", pkg.thumbnail_a, root)
    _check_image(pkg, "B", pkg.thumbnail_b, root)
    return pkg


def _check_title(pkg: Package) -> None:
    t, lang = pkg.title, pkg.language
    if not t:
        pkg.add(FAIL, "title", f"no episode_title_{lang} in plan.json or meta.yaml")
        return
    n = len(t)
    if n > TITLE_LIMIT:
        pkg.add(FAIL, "title_length", f"{n} characters: YouTube refuses titles over {TITLE_LIMIT} (the upload cuts it)")
    elif n > TITLE_SHOWN:
        pkg.add(CONSIDER, "title_length", f"{n} characters: search and suggestions cut a title near {TITLE_SHOWN}; "
                                          "the playbook aims at 50 to 60")
    else:
        pkg.add(PASS, "title_length", f"{n} characters (limit {TITLE_LIMIT}, shown in full up to about {TITLE_SHOWN})")
    if re.search(r"[<>]", t):
        pkg.add(CONSIDER, "title_characters", "'<' or '>' in the title: YouTube refuses them, the upload strips them")
    if lang == "ar" and not _AR_LETTER.search(t):
        pkg.add(FAIL, "title_language", "the Arabic edition's title has no Arabic words")
    if lang == "en" and _AR_LETTER.search(t):
        pkg.add(FAIL, "title_language", "the English edition's title has Arabic letters")
    if _EASTERN_DIGIT.search(t):
        pkg.add(FAIL, "western_digits", "the title uses Eastern Arabic digits; the channel writes Western digits (0-9)")
    items = list_items(t, lang)
    if items and _QUESTION.search(t):
        pkg.add(CONSIDER, "one_story", f"lists {len(items)} items ({', '.join(items)}) before its question: the question "
                                       "is the one reason to click; consider leading with it alone")
    elif items:
        pkg.add(FAIL, "one_story", f"lists {len(items)} items ({', '.join(items)}): one story or one question per title "
                                   "(channels review 2026-12-15: \"X, Y and Z\" names no single reason to click)")
    else:
        pkg.add(PASS, "one_story", "no list of three or more stories or names")
    launch = launch_words(t, lang)
    if launch:
        pkg.add(CONSIDER, "launch_angle", f"built on a launch verb ({', '.join(launch)}): security and money angles drew "
                                          "2-10x the views of launches (channels review 2026-12-15); advisory only")
    else:
        pkg.add(PASS, "launch_angle", "not built on a product-launch verb")
    if lang == "ar":
        spoken = colloquial_words(t)
        if spoken:
            pkg.add(FAIL, "msa_title", f"spoken (non-MSA) words in the title: {', '.join(spoken)}; written text is MSA")
        else:
            pkg.add(PASS, "msa_title", "no spoken (colloquial) words from the list")
    strong, soft = sensitive_words(t)
    if strong:
        pkg.add(FAIL, "sensitive_title", f"conflict or sensitive-event words: {', '.join(strong)} (playbook: no baiting "
                                         "with sensitive events)")
    elif soft:
        pkg.add(CONSIDER, "sensitive_title", f"words that can read as bait: {', '.join(soft)}; fine for a security "
                                             "story told plainly")
    else:
        pkg.add(PASS, "sensitive_title", "no conflict or sensitive-event words")
    opts = [o for o in pkg.title_options if str(o).strip()]
    if len(opts) < 3:
        pkg.add(CONSIDER, "title_options", f"{len(opts)} title option(s) stored (title_options_{lang}); the playbook "
                                           "asks for three for Test & Compare")


def _check_words(pkg: Package) -> None:
    lang = pkg.language
    a, b = pkg.thumbnail_text_a, pkg.thumbnail_text_b
    if not a and pkg.thumbnail_a.startswith("reviewed/"):
        pkg.add(CONSIDER, "thumbnail_words", f"no thumbnail_text_{lang} stored; the words on the hand-made "
                                             f"{pkg.thumbnail_a} are not read, so they are not checked")
    elif not a:
        pkg.add(FAIL, "thumbnail_words", f"no thumbnail_text_{lang} (thumbnail A's words)")
    else:
        if _QUESTION.search(a):
            pkg.add(PASS, "question_on_a", "thumbnail A's words ask the episode's question")
        else:
            pkg.add(CONSIDER, "question_on_a", f"thumbnail A's words «{a}» are not a question: the W50 lesson puts the "
                                               "episode's question on A (W51's «غير مؤكد» / ON HOLD is the founder's "
                                               "approved exception)")
    for side, text in (("A", a), ("B", b)):
        if not text:
            continue
        if _EASTERN_DIGIT.search(text):
            pkg.add(FAIL, "western_digits", f"thumbnail {side}'s words use Eastern Arabic digits; write 0-9")
        strong, soft = sensitive_words(text)
        if strong:
            pkg.add(FAIL, "sensitive_thumbnail", f"thumbnail {side}'s words carry conflict or sensitive-event words: "
                                                 f"{', '.join(strong)}")
        elif soft:
            pkg.add(CONSIDER, "sensitive_thumbnail", f"thumbnail {side}'s words can read as bait: {', '.join(soft)}")
        if lang == "ar":
            if _LATIN.search(text):
                pkg.add(FAIL, "arabic_only_thumbnail", f"thumbnail {side}'s words «{text}» carry Latin letters: Arabic "
                                                       "words only on the Arabic thumbnail")
            else:
                pkg.add(PASS, "arabic_only_thumbnail", f"thumbnail {side}'s words are Arabic only")
            spoken = colloquial_words(text)
            if spoken:
                pkg.add(FAIL, "msa_thumbnail", f"spoken (non-MSA) words on thumbnail {side}: {', '.join(spoken)}")
            else:
                pkg.add(PASS, "msa_thumbnail", f"no spoken (colloquial) words from the list on thumbnail {side}")
        elif _AR_LETTER.search(text):
            pkg.add(FAIL, "english_only_thumbnail", f"thumbnail {side}'s words have Arabic letters in the English edition")
    if a and b and a == b:
        pkg.add(CONSIDER, "thumbnail_b_words", "thumbnail B's words repeat A's: Test & Compare learns more from a "
                                               "different angle")


def _check_image(pkg: Package, side: str, rel: str, root: Path) -> None:
    name = "thumbnail" + ("" if side == "A" else "_b")
    if not rel:
        why = ("the upload sends it" if side == "A" else "YouTube's Test & Compare needs a second picture")
        pkg.add(FAIL, f"thumbnail_{side.lower()}_image",
                f"no {name}.jpg/png in reviewed/{pkg.week}/ or the folder ({why}; phase post makes only a text card "
                "without a picture behind the words)")
        return
    path = Path(rel) if Path(rel).is_absolute() else root / rel
    try:
        f = image_facts(path)
    except ImportError:  # the light test environment has no Pillow; the render image has it
        pkg.add(CONSIDER, f"thumbnail_{side.lower()}_image", f"{rel} not measured: Pillow is not installed here")
        return
    except Exception as exc:  # noqa: BLE001 — a broken image is a finding, not a crash
        pkg.add(FAIL, f"thumbnail_{side.lower()}_image", f"{rel} cannot be read as an image ({exc})")
        return
    key = f"thumbnail_{side.lower()}"
    if (f["width"], f["height"]) == THUMB_SIZE:
        pkg.add(PASS, f"{key}_size", f"{rel}: {f['width']}x{f['height']}")
    else:
        pkg.add(FAIL, f"{key}_size", f"{rel}: {f['width']}x{f['height']}, the channel's thumbnails are "
                                     f"{THUMB_SIZE[0]}x{THUMB_SIZE[1]} (founder 2026-12-13)")
    if f["bytes"] > THUMB_MAX_BYTES:
        pkg.add(FAIL, f"{key}_bytes", f"{rel}: {f['bytes'] / 1048576:.1f} MB, YouTube refuses thumbnails over 2 MB")
    if f["format"] not in ("JPEG", "PNG"):
        pkg.add(FAIL, f"{key}_format", f"{rel}: {f['format'] or 'unknown'} format; YouTube takes JPG or PNG")
    if f["entropy"] < FLAT_ENTROPY:
        pkg.add(CONSIDER, f"{key}_picture", f"{rel} looks like a flat card (tone spread {f['entropy']} < {FLAT_ENTROPY}): "
                                            "the lesson is the story's own picture behind the words (W51's plain card "
                                            "is the founder's approved exception)")
    else:
        pkg.add(PASS, f"{key}_picture", f"{rel} has a picture behind the words (tone spread {f['entropy']}); whether it "
                                        "is the story's own is for a person to judge")
    from pipeline.post import thumb_layout
    problems = thumb_layout.load(path)
    if problems:
        for p in problems:
            pkg.add(FAIL, f"{key}_layout", f"{rel}: {thumb_layout.describe(p)}")
    elif problems is not None:
        pkg.add(PASS, f"{key}_layout", f"{rel}: no words overlap, sit on the face or run past the frame (measured "
                                       "at render)")


# ── The judgement pass (optional) ────────────────────────────────────────────
AI_SYSTEM = """You check a YouTube episode's packaging against a channel's rules. Answer with JSON only:
{"one_story": {"ok": true|false, "why": "..."}, "msa": {"ok": true|false|null, "why": "..."},
 "sensitive": {"ok": true|false, "why": "..."}}
Rules:
- one_story: the title gives one story or one question as the reason to click. A title that lists several stories,
  places or companies ("X, Y and Z") is not ok.
- msa: Arabic edition only (null for English). The title and thumbnail words are Modern Standard Arabic, not a spoken
  dialect (Jordanian, Gulf, Egyptian...). Brand names in Latin letters in the title are fine.
- sensitive: no conflict imagery words, no baiting with wars, attacks, deaths or other sensitive events.
Keep each "why" under 25 words."""


def judge(pkg: Package, cfg: dict[str, Any] | None = None, client=None) -> Package:
    """One small call on the aux model for the judgement calls; never raises except for a billing stop."""
    from pipeline import budget
    if client is None and not os.environ.get("ANTHROPIC_API_KEY"):
        pkg.add(CONSIDER, "judgement", "the judgement pass did not run (no ANTHROPIC_API_KEY)")
        return pkg
    try:
        if cfg is None:
            from pipeline.config import load_settings
            cfg = load_settings()
        s = cfg.get("scripting", {})
        model = s.get("aux_model") or s.get("model")
        client = client or budget.anthropic_client(max_retries=2)
        user = (f"Edition: {'Arabic' if pkg.language == 'ar' else 'English'}\nTitle: {pkg.title}\n"
                f"Thumbnail A words: {pkg.thumbnail_text_a}\nThumbnail B words: {pkg.thumbnail_text_b}")
        resp = client.messages.create(model=model, max_tokens=8000, system=AI_SYSTEM,
                                      messages=[{"role": "user", "content": user}])
        from pipeline import usage
        usage.record("packaging_check", model, getattr(resp, "usage", None))
        text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")
        m = re.search(r"\{.*\}", text, re.S)
        data = json.loads(m.group(0) if m else text)
    except Exception as exc:  # noqa: BLE001 — the judgement is optional; only a billing stop goes up
        budget.reraise_billing(exc)
        pkg.add(CONSIDER, "judgement", f"the judgement pass did not run ({str(exc)[:120]})")
        return pkg
    for key, label in (("one_story", "one_story_judgement"), ("msa", "msa_judgement"),
                       ("sensitive", "sensitive_judgement")):
        v = data.get(key) or {}
        ok = v.get("ok")
        if ok is None:
            continue
        pkg.add(PASS if ok else FAIL, label, f"(model judgement) {str(v.get('why', '')).strip()}")
    return pkg


# ── The look pass (optional): the images themselves ─────────────────────────
LOOK_SYSTEM = """You check one YouTube thumbnail image for layout faults. Answer with JSON only:
{"overlap": {"ok": true|false, "why": "..."}, "cut_off": {"ok": true|false, "why": "..."},
 "readable": {"ok": true|false, "why": "..."}}
- overlap: no words sit on top of other words, and no words cover the presenter's face, a badge, a button or a logo.
- cut_off: no word or letter is cut by the frame edge or by a box; no headline line wraps in the middle of a word.
- readable: every word is easy to read at phone size against what is behind it (contrast, size).
Name the words concerned in each "why", under 25 words."""


def _image_block(path: Path) -> dict[str, Any]:
    """The image as it is: thumbnails are under 2 MB, so nothing is resized and no image library is needed
    (2026-12-23: the first version needed Pillow, which the workflows do not have, so no image was ever opened)."""
    import base64
    raw = path.read_bytes()
    kind = "image/png" if raw.startswith(b"\x89PNG") else "image/jpeg" if raw.startswith(b"\xff\xd8") else ""
    if not kind:
        raise ValueError("not a JPG or PNG")
    return {"type": "image", "source": {"type": "base64", "media_type": kind, "data": base64.b64encode(raw).decode()}}


def look(pkg: Package, root: Path = ROOT, cfg: dict[str, Any] | None = None, client=None) -> Package:
    """One aux-model call per thumbnail image: overlapping, cut-off or unreadable words. Never raises except for a
    billing stop."""
    from pipeline import budget
    sides = [(s, r) for s, r in (("A", pkg.thumbnail_a), ("B", pkg.thumbnail_b)) if r]
    if not sides:
        return pkg
    if client is None and not os.environ.get("ANTHROPIC_API_KEY"):
        pkg.add(CONSIDER, "thumbnail_look", "the thumbnail look pass did not run (no ANTHROPIC_API_KEY)")
        return pkg
    try:
        if cfg is None:
            from pipeline.config import load_settings
            cfg = load_settings()
        s = cfg.get("scripting", {})
        model = s.get("aux_model") or s.get("model")
        client = client or budget.anthropic_client(max_retries=2)
    except Exception as exc:  # noqa: BLE001
        budget.reraise_billing(exc)
        pkg.add(CONSIDER, "thumbnail_look", f"the thumbnail look pass did not run ({str(exc)[:120]})")
        return pkg
    for side, rel in sides:
        key = f"thumbnail_{side.lower()}_look"
        try:
            path = Path(rel) if Path(rel).is_absolute() else root / rel
            resp = client.messages.create(model=model, max_tokens=8000, system=LOOK_SYSTEM, messages=[{
                "role": "user", "content": [_image_block(path), {"type": "text", "text": f"Thumbnail {side}."}]}])
            from pipeline import usage
            usage.record("packaging_check", model, getattr(resp, "usage", None))
            text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")
            m = re.search(r"\{.*\}", text, re.S)
            data = json.loads(m.group(0) if m else text)
        except Exception as exc:  # noqa: BLE001 — optional; only a billing stop goes up
            budget.reraise_billing(exc)
            pkg.add(CONSIDER, key, f"{rel} not looked at ({str(exc)[:120]})")
            continue
        bad = False
        for part, level in (("overlap", FAIL), ("cut_off", FAIL), ("readable", CONSIDER)):
            v = data.get(part) or {}
            if v.get("ok") is False:
                bad = True
                pkg.add(level, key, f"{rel} (model look, {part.replace('_', ' ')}): {str(v.get('why', '')).strip()}")
        if not bad:
            pkg.add(PASS, key, f"{rel} (model look): no overlapping, cut-off or hard-to-read words")
    return pkg


# ── Report ───────────────────────────────────────────────────────────────────
_ORDER = {FAIL: 0, CONSIDER: 1, PASS: 2}


def markdown(pkgs: list[Package], with_notes: bool = True) -> str:
    out = ["# Packaging check", "",
           "Titles and thumbnails against the channel's packaging lessons. A warning only: nothing is held back."]
    for p in pkgs:
        c = p.counts()
        out += ["", f"## {p.week} ({'English' if p.language == 'en' else 'Arabic'})", "",
                f"- Title: {p.title or '(none)'}",
                f"- Thumbnail A words: {p.thumbnail_text_a or '(none)'} · image: {p.thumbnail_a or '(none)'}",
                f"- Thumbnail B words: {p.thumbnail_text_b or '(none)'} · image: {p.thumbnail_b or '(none)'}", ""]
        out += [f"- **{f.level}** `{f.check}`: {f.message}" for f in sorted(p.findings, key=lambda f: _ORDER[f.level])]
        out += ["", f"{c[FAIL]} FAIL, {c[CONSIDER]} CONSIDER, {c[PASS]} PASS"]
    if with_notes:
        out += ["", "Not checked automatically:"] + [f"- {n}" for n in NOT_CHECKED]
    return "\n".join(out) + "\n"


def as_json(pkgs: list[Package]) -> str:
    rows = []
    for p in pkgs:
        d = asdict(p)
        d.pop("title_options", None)
        d["counts"] = p.counts()
        rows.append(d)
    return json.dumps(rows, ensure_ascii=False, indent=1)


def run(folders: list[Path], ai: bool = False, root: Path = ROOT, client=None,
        cfg: dict[str, Any] | None = None, look_images: bool = False) -> list[Package]:
    pkgs = []
    for f in folders:
        p = check(load(f, root), root)
        if ai:
            judge(p, cfg, client)
        if look_images:
            look(p, root, cfg, client)
        pkgs.append(p)
    return pkgs


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m pipeline.publish.packaging_check",
                                 description="Titles and thumbnails against the packaging lessons (warning only).")
    ap.add_argument("folders", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--ai", action="store_true")
    ap.add_argument("--look", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--post", default="")
    a = ap.parse_args(argv)
    missing = [str(f) for f in a.folders if not f.is_dir()]
    if missing:
        print(f"packaging check: no such folder: {', '.join(missing)}", file=sys.stderr)
        return 2
    if a.ai or a.look:
        from pipeline import budget
        budget.set_job("packaging-check")
    pkgs = run(a.folders, ai=a.ai, look_images=a.look)
    text = markdown(pkgs)
    print(as_json(pkgs) if a.json else text)
    if a.post:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "review_issue.py"), "note", a.post, text], check=False)
    return 1 if a.strict and any(p.counts()[FAIL] for p in pkgs) else 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    raise SystemExit(main())
