"""Where a release goes, said truthfully (2026-11-23): the `publish` reply named only LinkedIn and Facebook, a
platform with no secrets was skipped with an info-level log line, WhatsApp alerts were silently off, and the
messages named every configured platform whether it was connected or not. One function reads the settings and
which secrets are present; every message is built from it."""
import logging
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from pipeline.publish import release_status as rs
from pipeline.publish import social

ROOT = Path(__file__).resolve().parent.parent
CFG = {"publish": {"privacy": "private"},
       "social": {"platforms": ["youtube", "instagram", "facebook", "tiktok", "linkedin"], "tiktok_mode": "inbox",
                  "follow": {"Instagram": "https://www.instagram.com/ig", "TikTok": "https://www.tiktok.com/@tt"}}}
TODAY = {"GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN", "LINKEDIN_TOKEN", "TIKTOK_CLIENT_KEY",
         "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN", "COMPOSIO_API_KEY"}          # the repo's secrets on 2026-11-23
today = lambda name: name in TODAY
nothing = lambda name: False
everything = lambda name: True


def test_status_follows_the_secrets_that_are_present():
    assert rs.shorts(CFG, today) == {"youtube": "auto", "instagram": "relay", "facebook": "relay", "tiktok": "drafts",
                                     "linkedin": "auto"}
    assert rs.episode(CFG, today) == {"youtube": "auto", "linkedin": "auto", "facebook": "link", "instagram": "none",
                                      "tiktok": "none"}
    assert set(rs.shorts(CFG, nothing).values()) == {"off"}
    assert rs.episode(CFG, everything)["facebook"] == "auto" and rs.shorts(CFG, everything)["instagram"] == "auto"
    direct = {"social": {**CFG["social"], "tiktok_mode": "direct"}}
    assert rs.shorts(direct, today)["tiktok"] == "auto"


def test_posters_and_the_status_read_one_table_of_secrets():
    assert social.NEEDS is rs.NEEDS and set(rs.NEEDS) == set(social.PLATFORMS)


def test_publish_reply_names_every_platform_and_what_is_off():
    msg = rs.publish_reply(CFG, "2026-W48-en", today)
    assert "`2026-W48-en`" in msg and "private" in msg and "unlisted" not in msg
    for needle in ("LinkedIn", "Facebook", "link post", "Instagram", "TikTok", "drafts", "WhatsApp status",
                   "by hand", "alerts to your phone are off"):
        assert needle in msg, needle
    assert "alerts to your phone are off" not in rs.publish_reply(CFG, "2026-W48-en", everything)
    # Founder 2026-11-23: the weekly episode's own Shorts stay off; only breaking Shorts are posted.
    assert "Breaking Shorts" in msg and "weekly episode's own Shorts are not posted" in msg and "plan and approve" not in msg
    off = rs.publish_reply(CFG, "2026-W48-en", nothing)
    assert "not connected" in off and "LinkedIn" in off


def test_the_reply_script_runs_with_flags_instead_of_secret_values():
    env = {"PATH": "/usr/bin:/bin", **{k: "1" for k in TODAY}}
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "release_plan.py"), "2026-W48-en"], env=env,
                         capture_output=True, text=True, check=True).stdout
    assert "Publishing `2026-W48-en`" in out and "link post" in out


def test_approve_workflow_builds_its_reply_from_the_code_and_passes_no_secret_value():
    text = (ROOT / ".github" / "workflows" / "approve.yml").read_text(encoding="utf-8")
    job = yaml.safe_load(text)["jobs"]["act"]
    assert "scripts/release_plan.py" in text and "LinkedIn and Facebook follow" not in text
    for name in sorted({k for need in rs.NEEDS.values() for k in need} | set(rs.RELAY) | set(rs.ALERTS)):
        assert job["env"][name] == "${{ secrets.%s != '' && '1' || '' }}" % name, name
    assert text.rindex("gh workflow run weekly.yml") < text.index("python3 scripts/release_plan.py")   # publishing never waits on the message


def test_channels_line_names_only_what_is_connected():
    assert social.channels_line(CFG, today) == "YouTube, Instagram, Facebook and LinkedIn, and to your TikTok drafts"
    only = lambda name: name in rs.NEEDS["youtube"]
    assert social.channels_line(CFG, only) == "YouTube (not connected, so skipped: Instagram, Facebook, TikTok and LinkedIn)"
    assert social.channels_line(CFG, nothing).startswith("nowhere yet")


def test_a_platform_with_no_secrets_is_reported_not_passed_over(caplog):
    e = {"id": "2026-W48-en#1", "week": "2026-W48-en", "file": "s.mp4", "approved": True, "due": "2026-11-20T00:00:00Z",
         "captions": {}, "posts": {"youtube": {"status": "queued"}, "instagram": {"status": "queued"}}}
    lines = social.post_due([e], CFG, lambda _e: Path("s.mp4"), {"youtube": lambda _e, _p: {"url": "u"}},
                            now=datetime(2026, 11, 23, tzinfo=timezone.utc))
    assert any(x.startswith("⏭️") and "instagram" in x and "not connected" in x for x in lines)
    assert e["posts"]["instagram"]["status"] == "queued" and "not connected" in e["posts"]["instagram"]["note"]
    assert not any(x.startswith(("❌", "⚠️")) for x in lines)                 # reported, and the run still passes
    with caplog.at_level(logging.WARNING):
        for k in rs.NEEDS["linkedin"] + rs.RELAY:
            import os
            os.environ.pop(k, None)
        social.posters({"social": {"platforms": ["linkedin"]}})
    assert "linkedin not connected" in caplog.text


def test_alerts_that_are_off_say_so_once(monkeypatch, caplog):
    from scripts import health, notify
    monkeypatch.delenv("WHATSAPP_PHONE", raising=False)
    monkeypatch.delenv("CALLMEBOT_APIKEY", raising=False)
    monkeypatch.setattr(notify, "_warned", False)
    with caplog.at_level(logging.WARNING):
        assert notify.whatsapp("one") is False and notify.whatsapp("two") is False
    assert caplog.text.count("WhatsApp alerts are off") == 1
    assert "WhatsApp alerts are off" in health.alert_note(nothing) and health.alert_note(everything) == ""


def test_breaking_short_on_linkedin_points_to_instagram_and_tiktok(tmp_path):
    import json
    from scripts import breaking_post
    week = "2026-11-23-brk-test-en"
    (tmp_path / "reviewed" / week).mkdir(parents=True)
    (tmp_path / "reviewed" / week / "breaking.yaml").write_text("linkedin: Six outages in six days.\n", encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "settings.yaml").write_text(yaml.safe_dump({"social": CFG["social"]}), encoding="utf-8")
    q = tmp_path / "q.json"
    q.write_text(json.dumps([{"week": week, "captions": {"linkedin": "old", "tiktok": ""}}]), encoding="utf-8")
    assert breaking_post.approve(week, queue=q, root=tmp_path) == 1
    cap = json.loads(q.read_text(encoding="utf-8"))[0]["captions"]["linkedin"]
    assert cap.startswith("Six outages") and "Instagram: https://www.instagram.com/ig" in cap and "whatsapp" not in cap.lower()


def test_settings_promote_instagram_and_tiktok_not_the_whatsapp_channel():
    s = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))["social"]
    assert "whatsapp_channel_url" not in s                       # founder 2026-11-28
    assert s["follow"] == {"Instagram": "https://www.instagram.com/aithisweekme", "TikTok": "https://www.tiktok.com/@aithisweek"}


def test_no_weekly_short_is_left_waiting_in_the_queue():
    """Founder 2026-11-23: weekly Shorts stay off, so an unapproved weekly entry must not sit there as 'waiting'."""
    import json
    import re
    q = json.loads((ROOT / "data" / "social_queue.json").read_text(encoding="utf-8"))
    waiting = [e["id"] for e in q if re.match(r"\d{4}-W\d{2}", e["week"]) and not e.get("approved")
               and any(r.get("status") == "queued" for r in e["posts"].values())]
    assert waiting == []


def test_the_job_that_writes_the_ready_message_knows_which_platforms_are_connected():
    """2026-11-24: the "Ready to check" message said "To publish to nowhere yet (no platform is connected...)" on
    every breaking Short, because the step that writes it had none of the platform secrets, so the status read
    all five as off. It gets the same flags as approve.yml: whether each secret is set, never its value."""
    weekly = yaml.safe_load((ROOT / ".github" / "workflows" / "weekly.yml").read_text(encoding="utf-8"))
    steps = [s for job in weekly["jobs"].values() for s in job.get("steps", [])
             if "breaking_issue.py ready" in s.get("run", "")]
    assert steps
    for step in steps:
        for name in sorted({k for need in rs.NEEDS.values() for k in need} | set(rs.RELAY)):
            assert step["env"][name] == "${{ secrets.%s != '' && '1' || '' }}" % name, name
        assert step["env"]["WHATSAPP_PHONE"] == "${{ secrets.WHATSAPP_PHONE }}"       # the alert still needs the value


def test_breaking_short_on_linkedin_links_the_episode_and_the_channel(tmp_path, monkeypatch):
    """Founder 2026-11-28: the Air Force post's only link was WhatsApp. LinkedIn shows links: give YouTube first."""
    import json
    from pipeline.publish import playlists
    from scripts import breaking_post
    monkeypatch.setattr(playlists, "latest_episode_url", lambda *a, **k: "https://youtu.be/EP1")
    week = "2026-11-28-brk-test-en"
    (tmp_path / "reviewed" / week).mkdir(parents=True)
    (tmp_path / "reviewed" / week / "breaking.yaml").write_text("linkedin: Hackers breached Cloud One.\n", encoding="utf-8")
    (tmp_path / "config").mkdir()
    social = {**CFG["social"], "channel_url": "https://www.youtube.com/@show"}
    (tmp_path / "config" / "settings.yaml").write_text(yaml.safe_dump({"social": social}), encoding="utf-8")
    q = tmp_path / "q.json"
    q.write_text(json.dumps([{"week": week, "captions": {"linkedin": "old", "tiktok": ""}}]), encoding="utf-8")
    breaking_post.approve(week, queue=q, root=tmp_path)
    cap = json.loads(q.read_text(encoding="utf-8"))[0]["captions"]["linkedin"]
    assert "Latest full episode: https://youtu.be/EP1" in cap and "Channel: https://www.youtube.com/@show" in cap
    assert cap.index("youtu.be/EP1") < cap.index("Instagram:") and "whatsapp" not in cap.lower()


@pytest.mark.parametrize("week, video", [("2026-12-28-brk-test-en", "EN1"), ("2026-12-28-brk-test-ar", "AR1")])
def test_breaking_short_on_linkedin_links_the_episode_in_its_own_language(tmp_path, monkeypatch, week, video):
    """2026-12-28: twelve English breaking posts on LinkedIn had linked the Arabic episode, the newer of the two."""
    import json
    from pipeline.publish import playlists
    from scripts import breaking_post
    newest = {"en": "https://youtu.be/EN1", "ar": "https://youtu.be/AR1", None: "https://youtu.be/ANY"}
    monkeypatch.setattr(playlists, "latest_episode_url", lambda root=None, lang=None: newest[lang])
    (tmp_path / "reviewed" / week).mkdir(parents=True)
    (tmp_path / "reviewed" / week / "breaking.yaml").write_text("linkedin: Hackers breached Cloud One.\n", encoding="utf-8")
    q = tmp_path / "q.json"
    q.write_text(json.dumps([{"week": week, "captions": {"linkedin": "old", "tiktok": ""}}]), encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "settings.yaml").write_text(yaml.safe_dump({"social": CFG["social"]}), encoding="utf-8")
    breaking_post.approve(week, queue=q, root=tmp_path)
    cap = json.loads(q.read_text(encoding="utf-8"))[0]["captions"]["linkedin"]
    assert f"https://youtu.be/{video}" in cap and cap.count("youtu.be/") == 1


def test_a_sample_made_for_a_company_is_never_approved_for_posting(tmp_path):
    """2026-12-03: client samples render like a Short but must not go out on our accounts."""
    import json
    from scripts import breaking_post
    week = "2026-12-03-brk-sample-x-en"
    (tmp_path / "reviewed" / week).mkdir(parents=True)
    (tmp_path / "reviewed" / week / "breaking.yaml").write_text("sample: true\nlinkedin: x\n", encoding="utf-8")
    q = tmp_path / "q.json"
    q.write_text(json.dumps([{"week": week, "captions": {"linkedin": "old", "tiktok": ""}}]), encoding="utf-8")
    assert breaking_post.approve(week, queue=q, root=tmp_path) == 0
    assert "approved" not in json.loads(q.read_text(encoding="utf-8"))[0]

