from pipeline.publish import description as d


def test_an_episode_description_block_follows_the_chapters():
    plan = {"cold_open_hook_en": "Hook.", "description_block": "The checklist:\n1. One?\n2. Two?"}
    out = d.build_description(plan, [], {"publish": {}}, lang="en")
    assert "The checklist:\n1. One?\n2. Two?" in out and out.index("Hook.") < out.index("The checklist:")


def test_no_block_no_change():
    assert "checklist" not in d.build_description({"cold_open_hook_en": "Hook."}, [], {"publish": {}}, lang="en")
