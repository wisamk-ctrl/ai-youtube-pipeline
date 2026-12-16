"""The source map must judge a script against the same source text the writer was given."""

from datetime import datetime, timezone
from types import SimpleNamespace

from pipeline.models import NewsItem
from pipeline.scripting import source_map


class CapturingClient:
    def __init__(self):
        self.content = ""
        self.messages = SimpleNamespace(parse=self._parse)

    def _parse(self, **kw):
        self.content = kw["messages"][0]["content"]
        out = source_map.SourceMap(sentences=[
            source_map.Attribution(n=1, kind="claim", item_ids=["x"], support="direct")])
        return SimpleNamespace(stop_reason="end_turn", parsed_output=out, usage=None)


def test_checker_sees_the_whole_body_the_writer_saw():
    # A long article whose key figure sits near the end, as NVIDIA and AWS blog posts do.
    body = ("Background paragraph. " * 100) + "The bank serves answers at sixty percent of the cost."
    assert len(body) > 2000
    item = NewsItem(source="NVIDIA", source_type="rss", title="Banks adopt open models",
                    summary=body, url="https://example.com/a", published=datetime.now(timezone.utc))
    client = CapturingClient()
    source_map.build("البنك بيشغّل مساعده بستين بالمية من التكلفة.", [item], "m", client)
    assert "sixty percent of the cost" in client.content


class BatchClient:
    """Answers each call for exactly the sentence numbers it was sent."""
    def __init__(self):
        self.calls = 0
        self.messages = SimpleNamespace(parse=self._parse)

    def _parse(self, **kw):
        import re
        self.calls += 1
        body = kw["messages"][0]["content"].split("<script_sentences>")[1]
        nums = [int(m) for m in re.findall(r"^(\d+)\. ", body, re.M)]
        out = source_map.SourceMap(sentences=[
            source_map.Attribution(n=n, kind="transition", item_ids=[], support="none") for n in nums])
        return SimpleNamespace(stop_reason="end_turn", parsed_output=out, usage=None)


def test_a_long_script_is_mapped_in_batches_that_keep_their_numbers():
    script = " ".join(f"Sentence number {i}." for i in range(1, 251))
    client = BatchClient()
    sents, smap = source_map.build(script, [], "m", client, lang="en")
    assert client.calls == 3
    assert [a.n for a in smap.sentences] == list(range(1, len(sents) + 1))
