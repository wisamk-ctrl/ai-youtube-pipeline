from scripts.youtube_hashtags import week_tags, with_hashtags


def test_the_hashtag_line_is_replaced_and_nothing_else():
    old = "Title line\n\nSources:\n- a\n\nDisclosure.\n\n#AI #Old"
    assert with_hashtags(old, ["#AI", "#Anthropic"]) == "Title line\n\nSources:\n- a\n\nDisclosure.\n\n#AI #Anthropic"


def test_a_description_without_a_hashtag_line_gets_one_at_the_end():
    assert with_hashtags("Body with #inline tag", ["#AI"]) == "Body with #inline tag\n\n#AI"


def test_week_tags_follow_the_limit(tmp_path):
    d = tmp_path / "reviewed" / "w"
    d.mkdir(parents=True)
    (d / "meta.yaml").write_text('hashtags: ["#a", "#b", "#c"]\nhashtag_limit: 2\n', encoding="utf-8")
    assert week_tags("w", tmp_path) == ["#a", "#b"]
