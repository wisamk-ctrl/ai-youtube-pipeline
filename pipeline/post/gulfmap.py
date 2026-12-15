"""The Gulf map card: `[Visual: gulfmap <title> | <place> | <place> …]` (founder 2026-12-15, "map cards").

An outline of the Arabian Peninsula and the Gulf coast in the theme's colours; each place the line names lights up in
the order it is said, as a dot with a pulse and its label (exactly as written, in the edition's language). A place
written "A → B" also draws a link that draws in from A to B ("Khazna sites in Abu Dhabi, Dubai and Ajman, links to
Saudi and Italy"). A place beyond the map (Italy, the US) is never plotted: it is an arrow at the map's edge, pointing
its way, with its name. A name the gazetteer does not know is listed beside the map (and logged), never a crash.

`[Visual: map …]` stays the charts.yaml relationship map (pipeline/post/charts.py); this card needs no charts.yaml.

The outline is drawn by hand (lon/lat, equirectangular): recognisable at a glance, not a survey. It is the coast only,
with the main borders dashed; the frame zooms to the smallest of three views that holds every place (the UAE, the
Gulf, the whole peninsula), so the seven emirates do not crowd into one corner of the peninsula.
"""
from __future__ import annotations

import html
import logging
import math
import re
import unicodedata
from dataclasses import dataclass, field

from pipeline.post.charts import SAFE_BOTTOM, TITLE_TOP
from pipeline.post.theme import HOUSE, Theme

log = logging.getLogger(__name__)

GULFMAP_MAX = 8
ARABIC = re.compile(r"[؀-ۿ]")
LINK = re.compile(r"\s*(?:→|->|⟶|←|<-)\s*")

# ── Gazetteer: (lon, lat) and every spelling the scripts use, English and Arabic ──────────────────────────────────
# Countries sit at their capital (small states) or near their middle (Saudi Arabia, Oman), where the label reads.
# Religious sites are left out on purpose (founder 2026-12-15).
_PLACES: tuple[tuple[float, float, tuple[str, ...]], ...] = (
    (54.37, 24.45, ("Abu Dhabi", "AbuDhabi", "أبوظبي", "أبو ظبي", "ابوظبي")),
    (55.27, 25.20, ("Dubai", "دبي")),
    (55.40, 25.34, ("Sharjah", "الشارقة")),
    (55.51, 25.41, ("Ajman", "عجمان")),
    (55.55, 25.56, ("Umm Al Quwain", "Umm al-Quwain", "أم القيوين")),
    (55.94, 25.79, ("Ras Al Khaimah", "Ras al-Khaimah", "RAK", "رأس الخيمة")),
    (56.33, 25.12, ("Fujairah", "Al Fujairah", "الفجيرة")),
    (55.76, 24.21, ("Al Ain", "Al-Ain", "العين")),
    (54.20, 24.00, ("UAE", "U.A.E.", "the UAE", "United Arab Emirates", "the United Arab Emirates", "Emirates",
                    "الإمارات", "دولة الإمارات", "الإمارات العربية المتحدة")),
    (46.72, 24.71, ("Riyadh", "الرياض")),
    (39.17, 21.49, ("Jeddah", "Jiddah", "Jedda", "جدة")),
    (50.10, 26.43, ("Dammam", "الدمام")),
    (49.60, 25.40, ("Eastern Province", "the Eastern Province", "المنطقة الشرقية", "الشرقية")),
    (35.20, 28.00, ("NEOM", "Neom", "نيوم")),
    (44.80, 24.20, ("Saudi Arabia", "Saudi", "KSA", "the Kingdom", "Kingdom of Saudi Arabia", "السعودية",
                    "المملكة العربية السعودية", "المملكة")),
    (51.53, 25.29, ("Doha", "الدوحة")),
    (51.20, 25.35, ("Qatar", "قطر")),
    (47.98, 29.37, ("Kuwait City", "مدينة الكويت")),
    (47.60, 29.30, ("Kuwait", "الكويت")),
    (50.58, 26.22, ("Manama", "المنامة")),
    (50.55, 26.05, ("Bahrain", "البحرين")),
    (58.41, 23.59, ("Muscat", "مسقط")),
    (54.09, 17.02, ("Salalah", "صلالة")),
    (56.71, 24.36, ("Sohar", "Suhar", "صحار")),
    (57.70, 19.67, ("Duqm", "Al Duqm", "الدقم")),
    (56.90, 21.30, ("Oman", "Sultanate of Oman", "عمان", "عُمان", "سلطنة عمان")),
    (44.20, 15.35, ("Yemen", "Sanaa", "اليمن", "صنعاء")),
    (35.93, 31.95, ("Jordan", "Amman", "الأردن")),          # not «عمّان»: without its shadda it reads «عمان», Oman
)
# Beyond the map: an arrow at the edge, pointing the way (lon, lat of the place, to find the direction).
_FAR: tuple[tuple[float, float, tuple[str, ...]], ...] = (
    (12.50, 41.90, ("Italy", "Rome", "Milan", "إيطاليا", "ايطاليا", "روما", "ميلانو")),
    (2.35, 48.86, ("France", "Paris", "فرنسا", "باريس")),
    (10.40, 51.20, ("Germany", "Berlin", "Frankfurt", "ألمانيا", "المانيا", "برلين", "فرانكفورت")),
    (-0.13, 51.51, ("UK", "U.K.", "Britain", "the UK", "United Kingdom", "London", "بريطانيا", "المملكة المتحدة", "لندن")),
    (15.00, 50.00, ("Europe", "أوروبا", "اوروبا")),
    (-98.0, 39.0, ("US", "U.S.", "USA", "the US", "United States", "the United States", "America", "Washington",
                   "أمريكا", "امريكا", "أميركا", "الولايات المتحدة", "واشنطن")),
    (104.0, 35.0, ("China", "Beijing", "الصين", "بكين")),
    (121.0, 23.7, ("Taiwan", "تايوان")),
    (78.0, 21.0, ("India", "الهند")),
    (138.0, 36.0, ("Japan", "اليابان")),
    (127.8, 36.5, ("South Korea", "Korea", "كوريا", "كوريا الجنوبية")),
    (103.8, 1.35, ("Singapore", "سنغافورة")),
    (31.24, 30.04, ("Egypt", "Cairo", "مصر", "القاهرة")),
    (69.3, 30.4, ("Pakistan", "باكستان")),
    (35.0, 39.0, ("Turkey", "Türkiye", "تركيا")),
    (44.4, 33.3, ("Iraq", "Baghdad", "العراق", "بغداد")),
    (37.9, 0.0, ("Kenya", "Nairobi", "كينيا")),
    (20.0, 5.0, ("Africa", "أفريقيا", "افريقيا")),
)


def place_key(name: str) -> str:
    """One spelling for comparison: case, Arabic diacritics and letter variants, spaces and hyphens left out."""
    s = unicodedata.normalize("NFKC", name).strip().lower()
    s = re.sub(r"[ً-ْٰـ]", "", s)                 # tashkeel, tatweel: «عُمان» is «عمان»
    s = re.sub("[أإآٱ]", "ا", s).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"[\W_]+", "", s)


GAZETTEER: dict[str, tuple[float, float]] = {place_key(n): (lon, lat) for lon, lat, names in _PLACES for n in names}
FAR: dict[str, tuple[float, float]] = {place_key(n): (lon, lat) for lon, lat, names in _FAR for n in names}


def lookup(name: str) -> tuple[str, float, float] | None:
    """("in", lon, lat) for a place on the map, ("out", lon, lat) for one beyond it, None when unknown."""
    k = place_key(name)
    if k in GAZETTEER:
        return ("in", *GAZETTEER[k])
    if k in FAR:
        return ("out", *FAR[k])
    return None


def parse(payload: str) -> tuple[str, list[str], list[tuple[str, str]]]:
    """`<title> | <place> | <place> …` → (title, places in the order said, links). A place written "A → B" (or a
    chain "A → B → C") names each place once and links them in order. At most GULFMAP_MAX places."""
    parts = [p.strip() for p in payload.split("|")]
    title, places, links = parts[0], [], []
    for part in parts[1:]:
        chain = [x.strip() for x in LINK.split(part) if x.strip()]
        for name in chain:
            if name not in places:
                places.append(name)
        links += [(a, b) for a, b in zip(chain, chain[1:]) if a != b]
    places = places[:GULFMAP_MAX]
    return title, places, [(a, b) for a, b in links if a in places and b in places]


def intro_seconds(places: int) -> float:
    """The build-in: the outline and title, then one place every 0.45 s, then the last link drawing in."""
    return appear(max(1, places) - 1) + 1.3


# ── The outline (lon, lat) ─────────────────────────────────────────────────────────────────────────────────────────
# One land polygon: the coast of the seas around Arabia (Red Sea, Gulf of Aden, Arabian Sea, Gulf of Oman, the Gulf),
# closed far outside every view, so whatever is not sea is land. Islands and the Mediterranean are drawn after it.
LAND = (
    # Somalia's coast up to Cape Guardafui, then the Gulf of Aden's south shore west to Djibouti
    (10, -10), (40.0, -5.0), (42.5, -1.0), (45.3, 2.0), (48.5, 5.5), (51.0, 9.5), (51.4, 10.4), (51.27, 11.83),
    (49.5, 11.3), (48.0, 11.2), (46.5, 10.8), (45.0, 10.44), (44.0, 10.45), (43.4, 11.4), (43.15, 11.6),
    # the Red Sea's west shore north to Suez
    (43.1, 12.7), (42.74, 13.0), (41.6, 13.85), (40.8, 14.6), (40.1, 15.0), (39.45, 15.6), (39.2, 16.0), (38.6, 17.5),
    (38.2, 18.1), (37.45, 18.75), (37.22, 19.6), (37.2, 21.0), (36.85, 22.0), (36.1, 22.6), (35.5, 23.3),
    (35.6, 23.93), (35.3, 24.3), (34.9, 25.07), (34.28, 26.1), (33.95, 26.75), (33.82, 27.25), (33.55, 27.6),
    (33.1, 28.35), (32.65, 29.0), (32.4, 29.6), (32.55, 29.95),
    # Sinai's west shore down to Ras Muhammad, up the Gulf of Aqaba, down its east shore
    (32.7, 29.6), (33.2, 28.95), (33.6, 28.4), (33.85, 28.0), (34.25, 27.73), (34.42, 28.1), (34.52, 28.5),
    (34.67, 29.0), (34.9, 29.49), (35.0, 29.53), (34.95, 29.3), (34.85, 29.0), (34.75, 28.5), (34.58, 27.95),
    # Saudi Arabia's Red Sea coast, Yemen to Bab al-Mandab and along the Gulf of Aden
    (35.25, 27.95), (35.7, 27.35), (36.0, 26.9), (36.45, 26.22), (36.8, 25.6), (37.25, 25.05), (37.6, 24.6),
    (38.05, 24.08), (38.5, 23.5), (38.99, 22.8), (39.05, 22.3), (39.15, 21.5), (39.75, 20.8), (40.27, 20.15),
    (40.8, 19.4), (41.5, 18.5), (42.0, 17.7), (42.55, 16.9), (42.75, 16.4), (42.7, 15.6), (42.95, 14.8),
    (43.0, 14.2), (43.25, 13.3), (43.47, 12.65), (44.0, 12.65), (45.0, 12.8), (46.0, 13.3), (47.0, 13.5),
    (48.2, 14.0), (49.12, 14.53), (50.5, 15.0), (51.5, 15.3), (52.17, 15.95), (53.1, 16.65),
    # Oman: Dhofar, the Arabian Sea coast, Ras al Hadd, the Gulf of Oman to Musandam
    (53.6, 16.75), (54.0, 16.95), (54.09, 17.01), (54.7, 16.99), (55.3, 17.45), (56.25, 17.93), (56.6, 18.1),
    (56.95, 18.55), (57.8, 18.97), (57.7, 19.65), (58.3, 20.35), (58.65, 20.6), (59.2, 21.4), (59.5, 22.0),
    (59.8, 22.52), (59.53, 22.57), (59.0, 23.1), (58.6, 23.62), (57.8, 23.8), (57.2, 24.0), (56.75, 24.35),
    (56.47, 24.74), (56.36, 25.05), (56.36, 25.35), (56.27, 25.62), (56.38, 25.85), (56.45, 26.15), (56.4, 26.36),
    (56.25, 26.2), (56.15, 26.05), (56.08, 25.9),
    # the UAE coast from Ras Al Khaimah to the Qatar border
    (55.95, 25.8), (55.8, 25.7), (55.6, 25.58), (55.46, 25.42), (55.38, 25.35), (55.3, 25.28), (55.2, 25.2),
    (55.13, 25.09), (55.02, 25.0), (54.8, 24.85), (54.6, 24.65), (54.4, 24.52), (54.3, 24.35), (54.0, 24.2),
    (53.6, 24.1), (53.2, 24.1), (52.75, 24.15), (52.55, 24.05), (52.2, 23.95), (51.75, 24.05), (51.6, 24.25),
    # Qatar: round the peninsula
    (51.4, 24.6), (51.58, 24.99), (51.6, 25.17), (51.54, 25.3), (51.52, 25.45), (51.5, 25.69), (51.55, 25.9),
    (51.4, 26.1), (51.22, 26.15), (51.05, 26.05), (51.03, 25.98), (50.95, 25.75), (50.82, 25.6), (50.78, 25.42),
    (50.8, 25.2), (50.85, 24.95), (50.8, 24.73),
    # Saudi Arabia's Gulf coast, Kuwait, the Shatt al-Arab
    (50.6, 24.85), (50.45, 25.15), (50.22, 25.65), (50.2, 25.95), (50.21, 26.28), (50.1, 26.45), (50.0, 26.56),
    (50.16, 26.7), (49.85, 26.85), (49.66, 27.02), (49.35, 27.3), (48.98, 27.65), (48.75, 28.0), (48.5, 28.42),
    (48.4, 28.65), (48.27, 28.95), (48.05, 29.2), (47.95, 29.36), (47.7, 29.4), (47.85, 29.55), (48.1, 29.6),
    (48.4, 29.9), (48.6, 30.0),
    # Iran's coast east to the Strait of Hormuz and on to Pakistan and India
    (48.9, 30.0), (49.5, 30.0), (50.1, 30.1), (50.5, 29.6), (50.83, 28.95), (51.15, 28.45), (51.3, 27.95),
    (52.06, 27.83), (52.6, 27.48), (53.3, 27.05), (53.8, 26.75), (54.4, 26.6), (54.88, 26.55), (55.6, 26.85),
    (56.27, 27.18), (56.8, 27.1), (57.05, 26.95), (57.3, 26.3), (57.4, 25.85), (57.77, 25.64), (58.6, 25.55),
    (59.5, 25.4), (60.6, 25.28), (62.3, 25.1), (64.6, 25.2), (67.0, 24.8), (68.5, 23.6), (70.0, 22.5),
    (72.8, 19.0), (73.5, 15.0), (90, 15), (90, 60), (10, 60),
)
ISLANDS = (
    ((50.45, 25.8), (50.62, 25.8), (50.66, 26.0), (50.62, 26.25), (50.5, 26.24), (50.46, 26.0)),     # Bahrain
    ((55.3, 26.5), (55.7, 26.68), (56.2, 26.95), (56.28, 26.86), (55.85, 26.6), (55.4, 26.46)),       # Qeshm
    ((53.3, 12.65), (53.75, 12.72), (54.5, 12.62), (54.2, 12.35), (53.6, 12.33)),                     # Socotra
    ((58.75, 20.15), (58.95, 20.45), (58.9, 20.7), (58.7, 20.4)),                                      # Masirah
)
SEAS = (    # the Mediterranean, seen in the corner of the whole-peninsula view
    ((10, 31), (25, 31.6), (29, 30.9), (32.3, 31.3), (34.2, 31.3), (34.9, 32.4), (35.1, 33.1), (35.5, 33.9),
     (35.9, 35.0), (35.8, 35.8), (36.2, 36.6), (36.0, 36.9), (32, 36.5), (28, 37), (10, 40)),
)
BORDERS = (
    ((34.96, 29.36), (36.07, 29.19), (36.75, 29.87), (37.66, 30.33), (37.98, 30.5), (37.0, 31.5), (39.2, 32.15)),
    ((39.2, 32.15), (40.4, 31.95), (42.08, 31.11), (44.72, 29.2), (46.42, 29.07), (46.57, 29.1), (47.46, 28.99),
     (47.7, 28.53), (48.42, 28.55)),
    ((46.57, 29.1), (47.1, 29.9), (47.7, 30.1), (48.0, 29.98)),
    ((42.8, 16.38), (43.2, 16.67), (43.5, 17.52), (44.06, 17.41), (45.4, 17.33), (46.37, 17.23), (46.75, 17.28),
     (47.0, 16.95), (47.47, 17.12), (48.18, 18.17), (49.12, 18.62), (52.0, 19.0)),
    ((52.0, 19.0), (53.11, 16.65)),
    ((52.0, 19.0), (55.0, 20.0), (55.67, 22.0), (55.21, 22.7)),
    ((51.58, 24.25), (52.58, 22.94), (55.21, 22.7)),
    ((55.21, 22.7), (55.83, 24.01), (55.77, 24.25), (56.0, 24.55), (56.4, 24.93)),
    ((56.08, 25.95), (56.27, 25.63)),
    ((50.81, 24.75), (51.41, 24.61)),
    ((31.0, 22.0), (36.88, 22.0)),
)

# The views, smallest first: (lon min, lon max, lat min, lat max). "emirates" spreads the northern emirates (Dubai,
# Sharjah and Ajman are 10 km apart: in the UAE view their dots touched). A view is used when every place on the map sits
# inside it with a margin, so labels have room on all sides.
VIEWS = (
    ("emirates", (54.0, 56.6, 24.0, 26.0)),
    ("uae", (51.6, 57.0, 22.6, 26.6)),
    ("gulf", (43.0, 60.0, 18.0, 31.0)),
    ("arabia", (34.0, 60.0, 12.0, 32.0)),
)
VIEW_MARGIN = 0.06


CROWDED = 0.035       # two dots closer than this share of the frame's height are crowded


def _spacing(points: list[tuple[float, float]], view: tuple[float, float, float, float]) -> float:
    """The closest two places, as a share of the frame's height in this view (the map is 0.55 of it)."""
    x0, x1, y0, y1 = view
    c = math.cos(math.radians((y0 + y1) / 2))
    d = min((math.hypot((a[0] - b[0]) * c, a[1] - b[1]) for i, a in enumerate(points) for b in points[i + 1:]),
            default=math.inf)
    return d * 0.55 / (y1 - y0)


def pick_view(points: list[tuple[float, float]]) -> tuple[str, tuple[float, float, float, float]]:
    """The smallest view that holds every place, except that the northern emirates are shown only when the UAE view
    would crowd their dots: the UAE view, with Qatar and Bahrain beside it, is the one recognised at a glance."""
    fits = []
    for name, (x0, x1, y0, y1) in VIEWS:
        mx, my = (x1 - x0) * VIEW_MARGIN, (y1 - y0) * VIEW_MARGIN
        if all(x0 + mx <= lon <= x1 - mx and y0 + my <= lat <= y1 - my for lon, lat in points):
            fits.append((name, (x0, x1, y0, y1)))
    if not fits:
        return VIEWS[-1]
    if fits[0][0] == "emirates" and len(fits) > 1 and _spacing(points, fits[1][1]) >= CROWDED:
        return fits[1]
    return fits[0]


def on_map(lon: float, lat: float) -> bool:
    x0, x1, y0, y1 = VIEWS[-1][1]
    return x0 <= lon <= x1 and y0 <= lat <= y1


# ── Layout ─────────────────────────────────────────────────────────────────────────────────────────────────────────
Rect = tuple[float, float, float, float]          # x0, y0, x1, y1


def _overlap(a: Rect, b: Rect, pad: float = 0.0) -> bool:
    return a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad


def text_width(text: str, size: float) -> float:
    """A generous estimate of a bold label's width (the layout keeps labels apart with it; the browser may draw
    narrower, never wider)."""
    w = 0.0
    for ch in text:
        if ch.isspace():
            w += 0.3
        elif ARABIC.match(ch):
            w += 0.58
        elif ch.isupper() or ch.isdigit():
            w += 0.72
        else:
            w += 0.6
    return w * size


@dataclass
class Place:
    name: str
    kind: str                       # in | out | unknown
    order: int                      # when it lights up (0, 1, 2 …)
    x: float = 0.0                  # the dot (in) or the arrow tip (out)
    y: float = 0.0
    label: Rect | None = None
    leader: bool = False            # the label sits away from its dot, joined by a thin line
    tail: tuple[float, float] = (0.0, 0.0)      # an arrow's inner end (out)


@dataclass
class Layout:
    w: int
    h: int
    rtl: bool
    view: str
    box: Rect                       # the map's frame: every place inside it
    scale: tuple[float, float, float, float]    # lon0, lat1, px per degree of lon, px per degree of lat
    title: Rect
    font: float
    places: list[Place] = field(default_factory=list)
    links: list[tuple[int, int]] = field(default_factory=list)

    @property
    def safe(self) -> Rect:
        """Where labels may go: below the title line, above the caption band, inside the side margins."""
        return (self.w * 0.04, self.h * 0.21, self.w * 0.96, self.h * (SAFE_BOTTOM - 0.01))

    def xy(self, lon: float, lat: float) -> tuple[float, float]:
        lon0, lat1, kx, ky = self.scale
        return self.box[0] + (lon - lon0) * kx, self.box[1] + (lat1 - lat) * ky


def layout(title: str, places: list[str], links: list[tuple[str, str]], w: int, h: int) -> Layout:
    rtl = bool(ARABIC.search(title + " ".join(places)))
    found = {p: lookup(p) for p in places}
    for p, f in found.items():
        if f is None:
            log.warning("Gulf map: «%s» is not in the gazetteer; listed beside the map", p)
    inside = [(f[1], f[2]) for f in found.values() if f and f[0] == "in"]
    view, (x0, x1, y0, y1) = pick_view(inside)
    # The frame: 0.55 of the height, as wide as the projection asks (cos of the middle latitude), centred.
    ky = h * 0.55 / (y1 - y0)
    kx = ky * math.cos(math.radians((y0 + y1) / 2))
    bw, bh = (x1 - x0) * kx, (y1 - y0) * ky
    top = h * 0.245
    left = (w - bw) / 2
    box = (left, top, left + bw, top + bh)
    font = h * 0.036
    tsize = h * 0.062
    tw = min(w * 0.6, text_width(title, tsize))
    tx = w * 0.94 - tw if rtl else w * 0.06
    trect = (tx, h * TITLE_TOP, tx + tw, h * TITLE_TOP + tsize * 1.2)
    lay = Layout(w, h, rtl, view, box, (x0, y1, kx, ky), trect, font)
    obstacles: list[Rect] = [trect]
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    side_y = max(h * 0.30, trect[3] + h * 0.06)
    for k, name in enumerate(places):
        f = found[name]
        p = Place(name, "unknown" if f is None else f[0], k)
        if f and f[0] == "in":
            p.x, p.y = lay.xy(f[1], f[2])
        elif f and f[0] == "out":
            # the way to it from the middle of the map, to the edge of the frame
            dx = (f[1] - (x0 + x1) / 2) * math.cos(math.radians((y0 + y1) / 2))
            dy = -(f[2] - (y0 + y1) / 2)
            n = math.hypot(dx, dy) or 1.0
            ux, uy = dx / n, dy / n
            # at the edge of the picture's safe area (the frame's own edge falls in the middle of the drawn land)
            ex0, ey0, ex1, ey1 = w * 0.09, h * 0.28, w * 0.91, h * 0.75
            hx = ((ex1 - cx) if ux > 0 else (cx - ex0)) / abs(ux) if ux else math.inf
            hy = ((ey1 - cy) if uy > 0 else (cy - ey0)) / abs(uy) if uy else math.inf
            t = min(hx, hy)
            p.x, p.y = cx + ux * t, cy + uy * t
            arrow = font * 1.6
            p.tail = (p.x - ux * arrow, p.y - uy * arrow)
        lay.places.append(p)
    dot = font * 0.45
    obstacles += [(p.x - dot, p.y - dot, p.x + dot, p.y + dot) for p in lay.places if p.kind != "unknown"]
    # names the map does not know: a column on the start side, under the title
    for p in lay.places:
        if p.kind != "unknown":
            continue
        lw, lh = text_width(p.name, font) + font * 1.6, font * 1.5
        x = w * 0.94 - lw if rtl else w * 0.06
        p.label = (x, side_y, x + lw, side_y + lh)
        p.x, p.y = (p.label[2] - font * 0.6, side_y + lh / 2) if rtl else (p.label[0] + font * 0.6, side_y + lh / 2)
        side_y += lh + font * 0.5
        obstacles.append(p.label)
    # labels go outwards from the middle of the places, so a row of places along a coast fans out to both sides
    pts = [p for p in lay.places if p.kind == "in"]
    mid = sum(p.x for p in pts) / len(pts) if pts else w / 2
    for p in lay.places:
        if p.kind == "unknown":
            continue
        side = 1 if p.x > mid + w * 0.02 else -1 if p.x < mid - w * 0.02 else (-1 if (p.order % 2 == 0) == rtl else 1)
        p.label, p.leader = _place_label(lay, p, obstacles, side)
        obstacles.append(p.label)
    index = {p.name: k for k, p in enumerate(lay.places)}
    lay.links = [(index[a], index[b]) for a, b in links
                 if lay.places[index[a]].kind != "unknown" and lay.places[index[b]].kind != "unknown"]
    return lay


def _place_label(lay: Layout, p: Place, obstacles: list[Rect], side: int = 1) -> tuple[Rect, bool]:
    """The first spot, nearest first, where the label fits the safe area and covers no other label, dot or title.
    Nothing free (never seen in practice): the spot that overlaps least."""
    f = lay.font
    lw, lh = text_width(p.name, f) + f * 0.9, f * 1.5
    safe = lay.safe
    r = f * 0.45
    if p.kind == "out":       # beside the arrow, on its outer side
        ox, oy = p.x - p.tail[0], p.y - p.tail[1]
        dirs = [("E" if ox >= 0 else "W"), ("S" if oy >= 0 else "N"), ("N" if oy >= 0 else "S"),
                ("W" if ox >= 0 else "E")]
    else:
        out, back = ("E", "W") if side > 0 else ("W", "E")
        dirs = [out, "N" + out, "S" + out, back, "N" + back, "S" + back, "N", "S"]
    best, best_score = None, math.inf
    for level in range(6):
        d = f * 0.35 + level * f * 1.1
        for dname in dirs:
            ex, ey = (1 if "E" in dname else -1 if "W" in dname else 0), (1 if "S" in dname else -1 if "N" in dname else 0)
            k = 0.75 if ex and ey else 1.0
            if ex > 0:
                x0 = p.x + r + d * k
            elif ex < 0:
                x0 = p.x - r - d * k - lw
            else:
                x0 = p.x - lw / 2
            if ey > 0:
                y0 = p.y + r + d * k
            elif ey < 0:
                y0 = p.y - r - d * k - lh
            else:
                y0 = p.y - lh / 2
            rect = (x0, y0, x0 + lw, y0 + lh)
            inside = rect[0] >= safe[0] and rect[1] >= safe[1] and rect[2] <= safe[2] and rect[3] <= safe[3]
            hits = sum(1 for o in obstacles if _overlap(rect, o, f * 0.15))
            if inside and not hits:
                return rect, level > 0 or (ex != 0 and ey != 0)   # a diagonal label gets a short tick
            score = hits * 10 + (0 if inside else 100) + level
            if score < best_score:
                best, best_score = rect, score
    log.warning("Gulf map: no free spot for the label «%s»; placed where it overlaps least", p.name)
    return best, True


def _path(points, lay: Layout) -> str:
    return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in (lay.xy(lon, lat) for lon, lat in points)) + "Z"


def _line(points, lay: Layout) -> str:
    return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in (lay.xy(lon, lat) for lon, lat in points))


def _head(x: float, y: float, ux: float, uy: float, f: float, colour: str) -> str:
    """An arrowhead at (x, y) pointing along (ux, uy)."""
    n = math.hypot(ux, uy) or 1.0
    ux, uy = ux / n, uy / n
    hw = f * 0.38
    tip = (x + ux * hw * 0.9, y + uy * hw * 0.9)
    back = (x - ux * hw * 0.5, y - uy * hw * 0.5)
    left = (back[0] - uy * hw, back[1] + ux * hw)
    right = (back[0] + uy * hw, back[1] - ux * hw)
    return (f'<path d="M{tip[0]:.1f},{tip[1]:.1f}L{left[0]:.1f},{left[1]:.1f}L{right[0]:.1f},{right[1]:.1f}Z" '
            f'fill="{colour}"/>')


def appear(k: int) -> float:
    """When the k-th place lights up (seconds)."""
    return 0.7 + 0.45 * k


def gulfmap_html(payload: str, w: int, h: int, theme: Theme | None = None) -> str:
    """The card's page: the outline, then each place in order (dot, pulse, label), links drawing in, the title on top."""
    from pipeline.post.visual_assets import _page
    t = theme or HOUSE
    title, places, links = parse(payload)
    lay = layout(title, places, links, w, h)
    f = lay.font
    land = f"color-mix(in srgb,{t.text} {8 if t.light else 11}%,{t.ground})"
    coast = f"color-mix(in srgb,{t.quiet} {55 if t.light else 70}%,transparent)"
    bx0, by0, bx1, by1 = lay.box
    # the outline fades out softly well beyond the frame, so no hard edge of the drawing ever shows
    fx, fy = (bx1 - bx0) * 0.5, (by1 - by0) * 0.45
    feather = h * 0.06
    svg = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           f'<defs><filter id="gm-soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="{feather:.0f}"/>'
           f'</filter><mask id="gm-mask" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}">'
           f'<rect x="{bx0 - fx:.0f}" y="{by0 - fy:.0f}" width="{bx1 - bx0 + 2 * fx:.0f}" height="{by1 - by0 + 2 * fy:.0f}" '
           f'rx="{feather * 2:.0f}" fill="#fff" filter="url(#gm-soft)"/></mask></defs>',
           '<g class="gm-land" mask="url(#gm-mask)">',
           f'<path d="{_path(LAND, lay)}" fill="{land}" stroke="{coast}" stroke-width="{h * 0.0022:.2f}" stroke-linejoin="round"/>']
    svg += [f'<path d="{_path(s, lay)}" fill="{t.ground}" stroke="{coast}" stroke-width="{h * 0.0022:.2f}"/>' for s in SEAS]
    svg += [f'<path d="{_path(i, lay)}" fill="{land}" stroke="{coast}" stroke-width="{h * 0.0018:.2f}"/>' for i in ISLANDS]
    svg += [f'<path d="{_line(b, lay)}" fill="none" stroke="{coast}" stroke-width="{h * 0.0016:.2f}" '
            f'stroke-dasharray="{h * 0.006:.1f} {h * 0.006:.1f}" opacity=".7"/>' for b in BORDERS]
    svg.append("</g>")
    dot = f * 0.32
    # links: a gentle arc from one place to the next, drawn in once both are lit
    linked_out = {b for _, b in lay.links if lay.places[b].kind == "out"}
    for a, b in lay.links:
        pa, pb = lay.places[a], lay.places[b]
        mx, my = (pa.x + pb.x) / 2, (pa.y + pb.y) / 2
        dx, dy = pb.x - pa.x, pb.y - pa.y
        bend = 0.22
        cx, cy = mx + dy * bend, my - dx * bend
        if cy > my:                      # always bow upwards, like a flight path
            cx, cy = mx - dy * bend, my + dx * bend
        delay = appear(max(pa.order, pb.order)) + 0.25
        svg.append(f'<path class="gm-arc" pathLength="1" d="M{pa.x:.1f},{pa.y:.1f}Q{cx:.1f},{cy:.1f} {pb.x:.1f},{pb.y:.1f}" '
                   f'fill="none" stroke="{t.accent}" stroke-width="{h * 0.0042:.2f}" stroke-linecap="round" '
                   f'style="animation-delay:{delay:.2f}s"/>')
        if b in linked_out:      # a link to a place beyond the map ends in an arrowhead along the arc
            svg.append(f'<g class="gm-out" style="animation-delay:{delay + 0.6:.2f}s">'
                       f'{_head(pb.x, pb.y, pb.x - cx, pb.y - cy, f, t.accent)}</g>')
    for p in lay.places:
        delay = appear(p.order)
        if p.kind == "in":
            svg.append(f'<circle class="gm-halo" cx="{p.x:.1f}" cy="{p.y:.1f}" r="{dot * 1.9:.1f}" fill="{t.accent}" '
                       f'style="animation-delay:{delay:.2f}s"/>')
            svg.append(f'<circle class="gm-ring" cx="{p.x:.1f}" cy="{p.y:.1f}" r="{dot * 1.2:.1f}" fill="none" '
                       f'stroke="{t.accent}" stroke-width="{h * 0.003:.2f}" style="animation-delay:{delay:.2f}s"/>')
            svg.append(f'<circle class="gm-dot" cx="{p.x:.1f}" cy="{p.y:.1f}" r="{dot:.1f}" fill="{t.accent}" '
                       f'stroke="{t.ground}" stroke-width="{h * 0.0025:.2f}" style="animation-delay:{delay:.2f}s"/>')
        elif p.kind == "out" and lay.places.index(p) not in linked_out:
            svg.append(f'<g class="gm-out" style="animation-delay:{delay:.2f}s">'
                       f'<line x1="{p.tail[0]:.1f}" y1="{p.tail[1]:.1f}" x2="{p.x:.1f}" y2="{p.y:.1f}" stroke="{t.accent}" '
                       f'stroke-width="{h * 0.004:.2f}" stroke-linecap="round"/>'
                       f'{_head(p.x, p.y, p.x - p.tail[0], p.y - p.tail[1], f, t.accent)}</g>')
        if p.leader and p.label and p.kind == "in":
            lx = min(max(p.x, p.label[0]), p.label[2])
            ly = min(max(p.y, p.label[1]), p.label[3])
            svg.append(f'<g class="gm-lead" style="animation-delay:{delay + 0.1:.2f}s"><line x1="{p.x:.1f}" y1="{p.y:.1f}" '
                       f'x2="{lx:.1f}" y2="{ly:.1f}" stroke="{t.text}" stroke-opacity=".6" stroke-width="{h * 0.0022:.2f}"/>'
                       f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="{h * 0.0035:.1f}" fill="{t.text}" fill-opacity=".6"/></g>')
    svg.append("</svg>")
    labels = []
    for p in lay.places:
        if not p.label:
            continue
        x0, y0, x1, y1 = p.label
        cls = "gm-lab gm-unk" if p.kind == "unknown" else "gm-lab"
        labels.append(f'<div class="{cls}" dir="auto" style="left:{x0:.1f}px;top:{y0:.1f}px;width:{x1 - x0:.1f}px;'
                      f'height:{y1 - y0:.1f}px;animation-delay:{appear(p.order) + 0.12:.2f}s">{html.escape(p.name)}</div>')
    tsize = h * 0.062
    side = "right" if lay.rtl else "left"
    css = f"""@keyframes gm-fade{{from{{opacity:0}}}}
@keyframes gm-pop{{from{{opacity:0;scale:.1}}}}
@keyframes gm-ring{{0%{{opacity:.95;scale:1}}100%{{opacity:0;scale:3.4}}}}
@keyframes gm-halo{{from{{opacity:0;scale:.2}}}}
@keyframes gm-draw{{from{{stroke-dashoffset:1}}}}
@keyframes gm-rise{{from{{opacity:0;translate:0 .4em}}}}
svg{{position:absolute;inset:0}} .tag{{z-index:3}} .gm-t{{z-index:3}}
.gm-land{{animation:gm-fade .6s ease-out .1s both}}
.gm-dot,.gm-ring,.gm-halo{{transform-box:fill-box;transform-origin:center}}
.gm-dot{{animation:gm-pop .32s cubic-bezier(.2,.9,.3,1.3) both}}
.gm-halo{{opacity:.22;animation:gm-halo .5s ease-out both}}
.gm-ring{{opacity:0;animation:gm-ring .6s ease-out 2 both}}
.gm-out{{animation:gm-fade .35s ease-out both}}
.gm-lead{{animation:gm-fade .3s ease-out both}}
.gm-arc{{stroke-dasharray:1 1;animation:gm-draw .7s ease-in-out both}}
.gm-lab{{position:absolute;box-sizing:border-box;display:flex;align-items:center;justify-content:center;white-space:nowrap;
font:700 {f:.0f}px/1 {t.display if lay.rtl else t.body};color:{t.text};background:{t.plate};border-radius:{f * 0.3:.0f}px;
box-shadow:0 0 0 {h * 0.0012:.1f}px color-mix(in srgb,{t.quiet} 45%,transparent);animation:gm-rise .35s ease-out both}}
.gm-unk{{justify-content:flex-start;padding-inline-start:{f * 0.5:.0f}px;font-weight:600;color:{t.soft}}}
.gm-unk::before{{content:"";width:{f * 0.32:.0f}px;height:{f * 0.32:.0f}px;border-radius:50%;margin-inline-end:{f * 0.35:.0f}px;
border:{h * 0.0025:.1f}px solid {t.quiet};flex:none}}
.gm-t{{position:absolute;top:{h * TITLE_TOP:.0f}px;{side}:{w * 0.06:.0f}px;max-width:{w * 0.6:.0f}px}}
.p{{font:800 {tsize:.0f}px/1.15 {t.display};letter-spacing:-.02em;color:{t.text};text-align:start}}"""
    d = "rtl" if lay.rtl else "ltr"
    body = "".join(svg) + "".join(labels) + f'<div class="gm-t" dir="{d}"><div class="p">{html.escape(title)}</div></div>'
    return _page(body, w, h, css, theme=t)
