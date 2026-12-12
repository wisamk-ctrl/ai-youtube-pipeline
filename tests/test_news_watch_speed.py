"""news_watch.clusters made fast (2026-12-11) must group exactly as before: the reference below is the rule as it
stood, copied unchanged, and every check compares the two group for group, item for item."""
import json
import math
import os
import random
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher

import pytest

from pipeline.ingestion import news_watch
from pipeline.ingestion.news_watch import _Head, _lcs, _norm, _words
from pipeline.models import NewsItem


def _clusters_reference(items, similarity=0.6, word_score=2.3):
    out = []
    norm = {i.id: _norm(i.title) for i in items}
    words = {i.id: _words(i.title) for i in items}
    n = len(items)
    df = {}
    for ws in words.values():
        for w in ws:
            df[w] = df.get(w, 0) + 1
    weight = {w: math.log(n / c) / math.log(n) for w, c in df.items()} if n > 1 else {}
    heads = {}
    seen = {}
    for i in items:
        home = None
        toks = set(norm[i.id].split())
        share = {}
        for t in toks:
            for k in heads.get(t, ()):
                share[k] = share.get(k, 0) + 1
        need = 1 if len(toks) <= 3 else 2
        for k in sorted(k for k, c in share.items() if c >= need) if similarity > 0.5 else range(len(out)):
            m = SequenceMatcher(None, norm[i.id], norm[out[k][0].id])
            if m.real_quick_ratio() >= similarity and m.quick_ratio() >= similarity and m.ratio() >= similarity:
                home = k
                break
        if home is None and word_score and weight and len(words[i.id]) >= 3:
            near = {}
            for w in words[i.id]:
                if weight[w] >= 0.35:
                    for j, k in seen.get(w, ()):
                        near[j.id] = (j, k)
            hits = {}
            for j, k in near.values():
                shared = words[i.id] & words[j.id]
                if (len(shared) >= 3 and abs((i.published - j.published).total_seconds()) < 48 * 3600
                        and sum(weight[w] for w in shared) >= word_score):
                    hits[k] = hits.get(k, 0) + 1
            home = next((k for k in sorted(hits) if hits[k] * 2 >= len(out[k])), None)
        if home is None:
            home = len(out)
            out.append([])
            for t in toks:
                heads.setdefault(t, []).append(home)
        out[home].append(i)
        for w in words[i.id]:
            seen.setdefault(w, []).append((i, home))
    return out


def _same(a, b):
    assert [[id(x) for x in g] for g in a] == [[id(x) for x in g] for g in b]


def _stored(limit=None):
    path = news_watch.STATE
    if not path.exists():
        pytest.skip("no stored news watch")
    known = json.loads(path.read_text(encoding="utf-8")).get("items", {})
    rows = list(known.values())[:limit]
    return [NewsItem.from_dict({k: v for k, v in d.items() if k not in ("first_seen", "flagged")}) for d in rows]


def _lcs_table(a, b):
    row = [0] * (len(b) + 1)
    for ca in a:
        prev = 0
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], prev + 1 if ca == cb else max(row[j], row[j - 1])
    return row[-1]


def test_the_bit_parallel_lcs_matches_the_table_and_bounds_difflib():
    rnd = random.Random(7)
    for _ in range(3000):
        a = "".join(rnd.choice("ab cdeف") for _ in range(rnd.randint(0, 40)))
        b = "".join(rnd.choice("ab cdeف") for _ in range(rnd.randint(0, 40)))
        h = _Head(b)
        lcs = _lcs(a, h.masks, h.full)
        assert lcs == _lcs_table(a, b)
        m = SequenceMatcher(None, a, b)
        assert sum(x.size for x in m.get_matching_blocks()) <= lcs     # why the bound may rule a pair out
        for s in (0.0, 0.3, 0.5, 0.6, 0.75, 1.0):
            assert h.alike(a, s) == (m.real_quick_ratio() >= s and m.quick_ratio() >= s and m.ratio() >= s)


def test_a_long_headline_with_difflibs_popular_characters_rule_is_judged_the_same():
    """From 200 characters difflib ignores very common ones in the second string; still a common subsequence."""
    rnd = random.Random(3)
    for _ in range(200):
        b = "".join(rnd.choice("aaaab c") for _ in range(rnd.randint(195, 260)))
        a = "".join(rnd.choice("aaab cd") for _ in range(rnd.randint(150, 260)))
        m = SequenceMatcher(None, a, b)
        want = m.real_quick_ratio() >= 0.6 and m.quick_ratio() >= 0.6 and m.ratio() >= 0.6
        assert _Head(b).alike(a, 0.6) == want


VOCAB = ("openai anthropic aws claude gemini nvidia chips data centers factories outage microsoft teams outlook "
         "launches model agents wallet ipo deal billion dubai abu dhabi saudi riyadh g42 falcon arabic speech "
         "الذكاء الاصطناعي نموذج جديد شركة the and for with new a of in").split()


def _fixture(rnd, n):
    base = datetime(2026, 12, 1, tzinfo=timezone.utc)
    stories = [[rnd.choice(VOCAB) for _ in range(rnd.randint(2, 11))] for _ in range(max(1, n // 4))]
    out = []
    for k in range(n):
        words = list(rnd.choice(stories))
        for _ in range(rnd.randint(0, 3)):                   # reword a little: swap, drop or add a word
            op = rnd.random()
            if op < 0.33 and words:
                words[rnd.randrange(len(words))] = rnd.choice(VOCAB)
            elif op < 0.66 and len(words) > 1:
                words.pop(rnd.randrange(len(words)))
            else:
                words.insert(rnd.randint(0, len(words)), rnd.choice(VOCAB))
        title = " ".join(words) + rnd.choice(["", "!", " — Reuters", "'s", " 2026"])
        url = f"https://f.example/{rnd.randint(0, n * 2)}"    # repeated urls: items that share an id
        out.append(NewsItem(source=f"S{rnd.randint(0, 9)}", source_type="rss", title=title, summary="",
                            url=url, published=base + timedelta(hours=rnd.uniform(0, 120))))
    return out


@pytest.mark.parametrize("seed", range(40))
def test_random_headlines_group_exactly_as_before(seed):
    rnd = random.Random(seed)
    items = _fixture(rnd, rnd.randint(0, 160))
    for similarity, word_score in ((0.6, 2.3), (rnd.uniform(0.3, 0.95), rnd.uniform(0, 3)), (0.5, 0), (0.4, 1.0)):
        _same(news_watch.clusters(items, similarity, word_score), _clusters_reference(items, similarity, word_score))


def test_the_stored_headlines_group_exactly_as_before():
    """The first 900 of the real store (all 7,400 run in a few minutes under the old rule: NEWS_WATCH_FULL=1)."""
    items = _stored(None if os.environ.get("NEWS_WATCH_FULL") else 900)
    _same(news_watch.clusters(items), _clusters_reference(items))
