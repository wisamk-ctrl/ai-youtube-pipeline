"""Facebook sign-in: finding the Page and its token (scripts/connect.py).

2026-12-12: the sign-in worked but `/me/accounts` listed no Page at all, because the Page is held through a
business portfolio. The Page is then asked for by its id, and a failure says what Facebook granted."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import connect  # noqa: E402

PAGE = "1536506582869115"


class R:
    def __init__(self, code, body):
        self.status_code, self._b, self.text, self.ok = code, body, str(body), code < 400

    def json(self):
        return self._b


def getter(listed, by_id=None, perms=()):
    calls = []

    def get(url, params=None, timeout=None):
        calls.append(url)
        if url.endswith("/me/accounts"):
            return R(200, {"data": listed})
        if url.endswith("/me/permissions"):
            return R(200, {"data": [{"permission": p, "status": "granted"} for p in perms]})
        if url.endswith(f"/{PAGE}"):
            return by_id or R(400, {"error": {"message": "Unsupported get request", "code": 100}})
        raise AssertionError(url)
    get.calls = calls
    return get


def test_a_listed_page_is_picked_by_name():
    get = getter([{"id": "9", "name": "K25X", "access_token": "k"}, {"id": PAGE, "name": "AI This Week", "access_token": "p"}])
    assert connect.facebook_page("user", "ai this week", PAGE, get=get)["access_token"] == "p"
    assert not any(u.endswith(f"/{PAGE}") for u in get.calls)


def test_a_page_missing_from_the_list_is_asked_for_by_its_id():
    get = getter([], by_id=R(200, {"id": PAGE, "name": "AI This Week", "access_token": "p"}))
    page = connect.facebook_page("user", "ai this week", PAGE, get=get)
    assert (page["id"], page["access_token"]) == (PAGE, "p")


def test_another_page_alone_in_the_list_is_never_taken_for_ours():
    """One listed Page used to be taken whatever its name: with K25X ticked alone the show would post there."""
    get = getter([{"id": "9", "name": "K25X", "access_token": "k"}],
                 by_id=R(200, {"id": PAGE, "name": "AI This Week", "access_token": "p"}))
    assert connect.facebook_page("user", "ai this week", PAGE, get=get)["id"] == PAGE


def test_no_page_at_all_says_what_facebook_granted(capsys):
    get = getter([], perms=("pages_show_list", "pages_manage_posts"))
    with pytest.raises(SystemExit) as stop:
        connect.facebook_page("user", "ai this week", PAGE, get=get)
    said = str(stop.value)
    assert "Pages listed: none" in said and PAGE in said and "Unsupported get request" in said
    assert "pages_show_list, pages_manage_posts" in said and "user" not in said.replace("Unsupported", "")


def test_a_page_answer_without_a_token_is_not_accepted():
    get = getter([], by_id=R(200, {"id": PAGE, "name": "AI This Week"}), perms=("pages_show_list",))
    with pytest.raises(SystemExit, match="no Page token in the answer"):
        connect.facebook_page("user", "ai this week", PAGE, get=get)


def test_the_page_id_is_read_from_the_settings_file():
    assert connect.setting("facebook_page_id") == PAGE and connect.setting("instagram_user_id") == "17841465579773696"
