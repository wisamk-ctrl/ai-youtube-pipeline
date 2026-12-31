"""One or two hashtags in use now on every Short (founder 2026-12-31): publish/trending.py and its place in post_due."""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

from pipeline.publish import social, trending
from pipeline.publish.trending import Tag

CFG = {"publish": {}, "social": {"hashtags_en": ["#UAE", "#SaudiArabia", "#GCC", "#AI"], "hashtags_ar": ["#الذكاء_الاصطناعي", "#تقنية", "#الإمارات"],
       "linkedin_hashtags_en": ["#AI", "#EnterpriseAI", "#GCC"], "per_platform": {"tiktok": {"hashtags_en": ["#AI", "#CyberSecurity", "#UAE"]}},
       "hashtag_limits": {"youtube": 3, "instagram": 5, "tiktok": 5, "facebook": 3, "linkedin": 3}}}


def _entry(tags="#Anthropic #SpaceX #Distillation #UAE #SaudiArabia", lang="en", p="instagram"):
    return {"id": "x#1", "lang": lang, "title": "Anthropic Cuts SpaceX Off Claude", "captions": {p: f"Line one\n\n{tags}"},
            "posts": {p: {"status": "queued"}}}


class Client:
    def __init__(self, *tags):
        self.tags, self.asked, self.safe = list(tags), [], []
        self.messages = self

    def parse(self, **kw):
        self.asked.append(kw)
        if "Search" in kw["output_format"].__name__:
            return SimpleNamespace(parsed_output=SimpleNamespace(words="Anthropic SpaceX"))
        if kw["output_format"].__name__ == "Safe":
            return SimpleNamespace(parsed_output=SimpleNamespace(hashtags=self.safe))
        return SimpleNamespace(parsed_output=SimpleNamespace(hashtags=self.tags))


def _posts(*texts, views=100):
    return [(f"a{i}", views, t) for i, t in enumerate(texts)]


def test_tags_are_counted_by_account_and_spellings_are_one():
    t = trending.tally([("a", 10, "#CyberSecurity #cybersecurity"), ("b", 5, "#Cyber_Security"), ("a", 1, "#Cybersecurity #sbi")])
    assert (t[0].accounts, t[0].views) == (2, 16) and trending.key(t[0].name) == "cybersecurity"
    assert [x.accounts for x in t] == [2, 1]


def test_noise_single_accounts_and_the_other_language_are_left_out():
    src = {"instagram": lambda q, d, l: _posts("#fyp #Grok #عاجل #كلود #Solo", "#fyp #grok #كلود"), "youtube": lambda q, d, l: []}
    o = {**trending.DEFAULTS}
    assert [t.name for t in trending.measure("instagram", "q", "en", o, {}, src)[0]] == ["Grok"]
    assert [t.name for t in trending.measure("instagram", "q", "ar", o, {}, src)[0]] == ["كلود"]


def test_youtube_fills_in_for_a_thin_platform_and_a_failed_read_is_no_error():
    def down(q, d, l):
        raise RuntimeError("no")
    src = {"linkedin": down, "youtube": lambda q, d, l: _posts("#Grok", "#Grok")}
    got, where = trending.measure("linkedin", "q", "en", {**trending.DEFAULTS}, {}, src)
    assert [t.name for t in got] == ["Grok"] and where == "linkedin + youtube"


def test_only_listed_tags_are_ever_added():
    tags = [Tag("Grok", 4, 10), Tag("vodafone", 3, 9)]
    assert trending.fits(_entry(), tags, "m", Client("#Invented", "#grok")) == ["Grok"]


def test_without_a_checker_nothing_is_added(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert trending.fits(_entry(), [Tag("Grok", 4, 10)], "m") == []


def test_the_weakest_go_and_the_subject_a_place_and_the_cap_stay():
    used = [Tag("SpaceX", 9, 9), Tag("Grok", 8, 9), Tag("ElonMusk", 5, 9), Tag("xAI", 4, 9)]
    tags, added, dropped = trending.swap(["#Anthropic", "#SpaceX", "#Distillation", "#UAE", "#SaudiArabia"],
                                         ["Grok", "ElonMusk", "xAI"], used, 5, 2, {"uae", "saudiarabia"})
    assert added == ["#Grok", "#ElonMusk"] and dropped == ["#SaudiArabia", "#Distillation"]
    assert tags == ["#Anthropic", "#SpaceX", "#Grok", "#ElonMusk", "#UAE"]


def test_an_unrelated_standing_tag_goes_before_the_shorts_own():
    tags, added, _ = trending.swap(["#Anthropic", "#SpaceX", "#AI", "#CyberSecurity"], ["Grok"], [Tag("Grok", 3, 1), Tag("AI", 3, 1)], 4, 2,
                                   {"ai", "cybersecurity"})
    assert "#CyberSecurity" not in tags and added == ["#Grok"]


def test_a_tag_as_widely_used_is_not_thrown_out_and_shorts_stays():
    used = [Tag("Llama", 25, 1), Tag("Meta", 9, 1), Tag("MetaAI", 3, 1)]    # the Short's own tag in use: kept, however big the new one
    tags, added, _ = trending.swap(["#Shorts", "#Meta", "#MetaAI"], ["Llama"], used, 2, 2)
    assert tags == ["#Shorts", "#Meta", "#MetaAI"] and added == []


def test_twins_in_spelling_become_one():
    assert trending.swap(["#EdTech", "#Cybersecurity", "#AI", "#CyberSecurity"], [], [], 5, 2)[0] == ["#EdTech", "#Cybersecurity", "#AI"]


def test_refresh_changes_only_the_hashtag_line():
    src = {"instagram": lambda q, d, l: _posts(*["#Grok #SpaceX"] * 5), "youtube": lambda q, d, l: []}
    e = _entry()
    r = trending.refresh(e, "instagram", CFG, {}, Client("Grok"), src)
    head, tags = trending.split(e["captions"]["instagram"])
    assert head == "Line one" and "#Grok" in tags and len(tags) == 5 and r["use"] == {"#Grok": [5, 500]}


def test_switched_off_or_nothing_found_leaves_the_caption():
    e, src = _entry(), {"instagram": lambda q, d, l: [], "youtube": lambda q, d, l: []}
    was = e["captions"]["instagram"]
    assert trending.refresh(e, "instagram", CFG, {}, Client(), src)["added"] == [] and e["captions"]["instagram"] == was
    assert trending.refresh(e, "instagram", {**CFG, "social": {**CFG["social"], "trending_tags": {"enabled": False}}}, {}, Client(), src) is None


def test_post_due_asks_once_before_sending_and_a_retry_keeps_the_text():
    e = {**_entry(), "approved": True, "due": "2026-12-01T00:00:00Z"}
    asked, sent = [], []

    def tags(x, p):
        asked.append((p, x["posts"][p].get("status")))
        x["captions"][p] = "new text"
        return {"tags": ["#Grok"], "added": ["#Grok"], "dropped": []}

    def poster(x, _):
        sent.append(x["captions"]["instagram"])
        raise RuntimeError("refused")
    now = datetime(2026, 12, 2, tzinfo=timezone.utc)
    for _ in range(2):
        social.post_due([e], {"social": {}}, lambda x: None, {"instagram": poster}, now, tags=tags)
    assert asked == [("instagram", "queued")] and sent == ["new text", "new text"]


def test_a_failing_look_never_holds_the_post():
    e = {**_entry(), "approved": True, "due": "2026-12-01T00:00:00Z"}

    def tags(x, p):
        raise RuntimeError("down")
    social.post_due([e], {"social": {}}, lambda x: None, {"instagram": lambda x, _: {"url": "u"}},
                    datetime(2026, 12, 2, tzinfo=timezone.utc), tags=tags)
    assert e["posts"]["instagram"]["status"] == "posted"


def test_a_merge_keeps_the_text_that_went_out():
    ours, theirs = _entry(), _entry()
    ours["captions"]["instagram"], ours["posts"]["instagram"] = "sent", {"status": "posted", "attempts": 1, "hashtags": {"added": []}}
    assert social.merge_posts([theirs], [ours])[0]["captions"]["instagram"] == "sent"


def test_a_second_arabic_spelling_is_never_added_and_gives_way_first():
    used = [Tag("ذكاء_اصطناعي", 9, 9), Tag("كوديكس", 2, 9)]
    tags, added, dropped = trending.swap(["#الذكاء_الاصطناعي", "#ذكاء_اصطناعي", "#الإمارات"], ["كوديكس"], used, 3, 2,
                                         {"الذكاءالاصطناعي", "ذكاءاصطناعي", "الإمارات"})
    assert added == ["#كوديكس"] and dropped == ["#ذكاء_اصطناعي"]
    assert trending.swap(["#الذكاء_الاصطناعي", "#الخليج"], ["ذكاء_اصطناعي"], used, 3, 2)[1] == []


def test_the_search_words_come_from_the_model_or_the_headline():
    assert trending.search_words(_entry(), "m", Client()) == "Anthropic SpaceX"

    class Down:
        messages = SimpleNamespace(parse=lambda **k: (_ for _ in ()).throw(RuntimeError("x")))
    assert trending.search_words(_entry(), "m", Down()) == "Anthropic Cuts SpaceX Off Claude"


def _gulf(q, d, l):
    return _posts("#NewYear2027 #Riyadh fireworks", "#NewYear2027 #Riyadh #Travel", "#Travel #Small", views=90000) if "Dubai" in q else _posts(*["#Grok #SpaceX"] * 5)


def test_one_off_topic_tag_beside_one_on_topic():
    c, e = Client("Grok"), _entry()
    c.safe = ["#NewYear2027", "#Riyadh", "#Invented"]
    r = trending.refresh(e, "instagram", CFG, {}, c, {"instagram": _gulf, "youtube": lambda q, d, l: []})
    tags = trending.split(e["captions"]["instagram"])[1]
    assert r["added"] == ["#Grok", "#NewYear2027"] and r["off_topic"] == ["#NewYear2027"]
    assert len(tags) == 5 and tags[0] == "#Anthropic" and "#UAE" in tags and "#Riyadh" not in tags


def test_the_model_reads_what_the_posts_say_and_the_date():
    c = Client()
    trending.reach("instagram", _entry(), {**trending.DEFAULTS}, {}, c,
                   {"instagram": _gulf, "youtube": lambda q, d, l: []}, today="Thursday 31 December 2026")
    said = c.asked[-1]["messages"][0]["content"]
    assert "31 December 2026" in said and "fireworks" in said and "Riyadh  |" not in said


def test_never_off_topic_on_youtube_or_linkedin():
    c = Client("Grok")
    c.safe = ["#NewYear2027"]
    src = {p: _gulf for p in ("youtube", "linkedin")}
    for p in src:
        assert "off_topic" not in trending.refresh(_entry(p=p), p, CFG, {}, c, src)


def test_the_off_topic_tag_never_takes_the_subject_or_a_place():
    assert trending.widen(["#Meta", "#UAE"], ["Food"], 2, []) == (["#Meta", "#UAE"], [], [])
    assert trending.widen(["#Meta", "#MetaAI", "#Llama"], ["Food"], 3, []) == (["#Meta", "#MetaAI", "#Food"], ["#Food"], ["#Llama"])


def test_a_main_subject_is_not_pushed_out_for_room():
    assert trending.widen(["#Anthropic", "#SpaceX", "#Claude"], ["Weekend"], 3, ["#Claude"])[0] == ["#Anthropic", "#SpaceX", "#Weekend"]
    assert trending.widen(["#Anthropic", "#AI", "#Claude"], ["Weekend"], 3, ["#Claude"], {"ai"})[0] == ["#Anthropic", "#Claude", "#Weekend"]


def test_a_tag_is_written_as_the_headline_writes_it():
    assert trending.fits(_entry(), [Tag("claude", 4, 1)], "m", Client("#claude")) == ["Claude"]


def test_two_off_topic_tags_the_most_viewed_first_and_none_with_few_views():
    def gulf(q, d, l):
        if q not in trending.GULF["en"]:
            return _posts(*["#Grok #SpaceX #Anthropic"] * 5)
        return [("a", 40000, "#Travel"), ("b", 40000, "#Travel"), ("a", 90000, "#Food"), ("b", 90000, "#Food"), ("c", 9, "#Tiny"), ("d", 9, "#Tiny")]
    c = Client("Grok")
    c.safe = ["#Tiny", "#Travel", "#Food"]
    e = _entry()
    r = trending.refresh(e, "instagram", CFG, {}, c, {"instagram": gulf, "youtube": lambda q, d, l: []})
    assert r["off_topic"] == ["#Food", "#Travel"]
    assert trending.split(e["captions"]["instagram"])[1] == ["#Anthropic", "#SpaceX", "#UAE", "#Food", "#Travel"]


def test_a_second_off_topic_tag_never_leaves_one_subject_alone():
    assert trending.widen(["#Meta", "#Llama", "#UAE"], ["A1", "B1"], 3, [], None, None, 2)[0] == ["#Meta", "#UAE", "#A1"]


def test_instagram_also_draws_on_tiktoks_gulf_trends():
    none = lambda q, d, l: []          # noqa: E731
    c = Client()
    c.safe = ["#DubaiNYE"]
    src = {"instagram": none, "youtube": none, "tiktok": lambda q, d, l: _posts("#DubaiNYE", "#DubaiNYE", views=200000)}
    assert trending.reach("instagram", _entry(), {**trending.DEFAULTS}, {}, c, src) == ["DubaiNYE"]


def test_a_tag_of_digits_alone_is_never_collected():
    """#2027 took an off-topic place on TikTok and was not even a link (2026-12-31)."""
    got = trending.TAG.findall("#2027 #٢٠٢٧ #2027_01 #GPT5 #5G #2027goals #أوراكل #عام_2027")
    assert got == ["GPT5", "5G", "2027goals", "أوراكل", "عام_2027"]
    assert [t.name for t in trending.tally([("a", 90000, "#2027 #NewYearsEve"), ("b", 90000, "#2027 #NewYearsEve")])] == ["NewYearsEve"]
