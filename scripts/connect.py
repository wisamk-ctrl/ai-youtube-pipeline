"""One-click account connection for the publishing pipeline (no OAuth Playground, no local script).

    python scripts/connect.py links                 → the sign-in link for every platform whose app is set up
    python scripts/connect.py exchange <platform> <code or the whole address the sign-in ended on>

`exchange` turns the one-time code into the long-lived token and stores it as a repository secret
(needs SECRETS_PAT), then reads the account back so you can see it is the right one.
Platforms: youtube, instagram, facebook, tiktok, linkedin. The code is single-use and expires within minutes, so it is
harmless once exchanged even though a workflow input shows it.
"""

import os
import sys
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.publish.social import store_secret  # noqa: E402

GOOGLE_SCOPES = ("https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl "
                 "https://www.googleapis.com/auth/yt-analytics.readonly")   # analytics: watch time in the weekly report
GOOGLE_REDIRECT = "http://localhost"   # the browser shows "can't connect"; the code is in its address bar
IG_SCOPES = "instagram_business_basic,instagram_business_content_publish,instagram_business_manage_comments,instagram_business_manage_insights"
TT_SCOPES = "user.info.basic,video.publish,video.upload"
LI_SCOPES = "openid profile w_member_social"
FB_SCOPES = "pages_show_list,pages_manage_posts,pages_read_engagement,read_insights"   # publish_video: "Invalid Scopes" for our app (2026-12-12), and Reels and Page videos do not need it. read_insights (2026-12-22): reel views were refused without it
FB = "https://graph.facebook.com/v23.0"


def redirect() -> str:
    return os.environ.get("SOCIAL_REDIRECT_URI") or f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}"


def links() -> str:
    out = ["## Connect the show's accounts", "",
           "Click a link, sign in as the show's account, allow. Your browser then lands on a page "
           "(for YouTube a \"can't connect\" page, that is expected). **Copy the whole address from the address bar**, "
           "then run the `connect` workflow with that platform and paste the address as `code`.", ""]
    e = os.environ
    if e.get("GOOGLE_CLIENT_ID"):
        out.append("- **YouTube** (pick the AI This Week channel): https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
            "client_id": e["GOOGLE_CLIENT_ID"], "redirect_uri": GOOGLE_REDIRECT, "response_type": "code",
            "scope": GOOGLE_SCOPES, "access_type": "offline", "prompt": "consent select_account"}, quote_via=quote))
    if e.get("INSTAGRAM_APP_ID"):
        out.append("- **Instagram**: https://www.instagram.com/oauth/authorize?" + urlencode({
            "client_id": e["INSTAGRAM_APP_ID"], "redirect_uri": redirect(), "response_type": "code",
            "scope": IG_SCOPES, "force_reauth": "true"}, quote_via=quote))
    if e.get("META_APP_ID"):
        out.append("- **Facebook Page** (tick the AI This Week Page when asked): https://www.facebook.com/v23.0/dialog/oauth?" + urlencode({
            "client_id": e["META_APP_ID"], "redirect_uri": redirect(), "response_type": "code",
            "scope": FB_SCOPES, "state": "connect"}, quote_via=quote))
    if e.get("TIKTOK_CLIENT_KEY"):
        out.append("- **TikTok**: https://www.tiktok.com/v2/auth/authorize/?" + urlencode({
            "client_key": e["TIKTOK_CLIENT_KEY"], "redirect_uri": redirect(), "response_type": "code",
            "scope": TT_SCOPES, "state": "connect"}, quote_via=quote))
    if e.get("LINKEDIN_CLIENT_ID"):
        out.append("- **LinkedIn** (your profile; the token lasts 60 days, the Saturday check reminds you): "
                   "https://www.linkedin.com/oauth/v2/authorization?" + urlencode({
            "response_type": "code", "client_id": e["LINKEDIN_CLIENT_ID"], "redirect_uri": redirect(),
            "scope": LI_SCOPES, "state": "connect"}, quote_via=quote))
    missing = [p for p, k in (("YouTube", "GOOGLE_CLIENT_ID"), ("Instagram", "INSTAGRAM_APP_ID"), ("Facebook", "META_APP_ID"),
                              ("TikTok", "TIKTOK_CLIENT_KEY"), ("LinkedIn", "LINKEDIN_CLIENT_ID")) if not e.get(k)]
    if missing:
        out += ["", f"Not set up yet (app keys missing): {', '.join(missing)}."]
    return "\n".join(out) + "\n"


def expected_channel() -> str:
    """The show's channel handle from settings (social.channel_url), lower case, without the @."""
    try:
        import yaml
        url = (yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "settings.yaml").read_text(encoding="utf-8"))
               .get("social", {}).get("channel_url", ""))
    except Exception:  # noqa: BLE001
        return ""
    return url.rstrip("/").rsplit("/", 1)[-1].lstrip("@").lower() if "@" in url else ""


def code_of(text: str) -> str:
    text = text.strip()
    if "code=" in text:
        text = parse_qs(urlparse(text).query).get("code", [text.split("code=", 1)[1].split("&")[0]])[0]
    return text.split("#")[0].strip()


def setting(name: str) -> str:
    """One id from config/settings.yaml, read as text: the connect workflow installs only `requests`, not PyYAML."""
    import re
    text = (Path(__file__).resolve().parents[1] / "config" / "settings.yaml").read_text(encoding="utf-8")
    m = re.search(rf'^\s*{re.escape(name)}:\s*"?(\d+)"?', text, re.M)
    return m.group(1) if m else ""


def facebook_page(token: str, want: str, page_id: str = "", get=None) -> dict:
    """The Page to post to, with its token. `/me/accounts` lists nothing for a Page held through a business
    portfolio (2026-12-12: the sign-in was accepted and the list came back empty), so the Page is then asked for
    by its id. Another Page is never taken in its place; a failure says what Facebook granted, never a token."""
    get = get or requests.get
    pages = _json(get(f"{FB}/me/accounts", timeout=60, params={
        "fields": "id,name,access_token", "access_token": token}), "Facebook pages").get("data", [])
    page = next((pg for pg in pages if want in pg.get("name", "").lower() or (page_id and pg.get("id") == page_id)), None)
    why = ""
    if not page and page_id:
        r = get(f"{FB}/{page_id}", timeout=60, params={"fields": "id,name,access_token", "access_token": token})
        try:
            d = r.json()
        except ValueError:
            d = {}
        if r.status_code < 400 and d.get("access_token"):
            page = d
        else:
            why = (d.get("error") or {}).get("message") or ("no Page token in the answer" if r.status_code < 400
                                                               else f"HTTP {r.status_code}")
    elif not page and len(pages) == 1:   # no id to go by: the only Page ticked
        page = pages[0]
    if page:
        return page
    try:
        granted = [x.get("permission", "") for x in get(f"{FB}/me/permissions", timeout=60, params={
            "access_token": token}).json().get("data", []) if x.get("status") == "granted"]
    except Exception:  # noqa: BLE001
        granted = []
    sys.exit(f"No Page named like '{want}'. Pages listed: {', '.join(pg.get('name', '') for pg in pages) or 'none'}."
             + (f" Asked for Page {page_id} by id: {why}." if page_id else "")
             + f" Permissions granted: {', '.join(granted) or 'unknown'}."
             " Sign in again and tick the AI This Week Page.")


def _json(r, who):
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code >= 400 or "error" in data and not data.get("access_token"):
        sys.exit(f"{who}: HTTP {r.status_code}: {data or r.text[:300]}")
    return data


def check() -> str:
    """Which accounts the stored sign-ins reach, by asking each platform who we are. No secret is printed."""
    e, out = os.environ, ["**Connected accounts**", ""]
    relayed = bool(e.get("COMPOSIO_API_KEY") or e.get("BUFFER_API_KEY"))
    if e.get("LINKEDIN_TOKEN"):
        r = requests.get("https://api.linkedin.com/v2/userinfo", timeout=60, headers={"Authorization": f"Bearer {e['LINKEDIN_TOKEN']}"})
        out.append(f"- LinkedIn: connected as **{r.json().get('name')}**" if r.status_code == 200 else
                   f"- LinkedIn: the saved token was refused (HTTP {r.status_code}). Make a new one.")
    else:
        out.append("- LinkedIn: not connected (no `LINKEDIN_TOKEN` secret)")
    if e.get("INSTAGRAM_TOKEN"):
        r = requests.get("https://graph.instagram.com/v23.0/me", timeout=60,
                         params={"fields": "username,account_type", "access_token": e["INSTAGRAM_TOKEN"]})
        d = r.json() if r.status_code == 200 else {}
        out.append(f"- Instagram: connected as **@{d.get('username')}** ({d.get('account_type')})" if d else
                   f"- Instagram: the saved token was refused (HTTP {r.status_code}). Make a new one.")
    elif e.get("INSTAGRAM_GRAPH_TOKEN"):   # our own Meta app's Facebook-login token (social.instagram_own_app_poster)
        from pipeline.publish import social
        uid = e.get("INSTAGRAM_USER_ID", "")
        uid = uid or setting("instagram_user_id")
        try:
            name = social.Instagram(e["INSTAGRAM_GRAPH_TOKEN"], base=social.FB_GRAPH, uid=uid).whoami()
            out.append(f"- Instagram (own app): connected as **@{name}**")
        except Exception as exc:  # noqa: BLE001
            out.append(f"- Instagram (own app): the saved token was refused ({str(exc)[:160]}). Reels go through the relay.")
    elif not relayed:   # carried by Composio or Buffer: their lines below say who it reaches
        out.append("- Instagram: not connected (no `INSTAGRAM_TOKEN` secret)")
    if e.get("FACEBOOK_PAGE_TOKEN") and e.get("FACEBOOK_PAGE_ID"):
        r = requests.get(f"{FB}/{e['FACEBOOK_PAGE_ID']}", timeout=60,
                         params={"fields": "name", "access_token": e["FACEBOOK_PAGE_TOKEN"]})
        out.append(f"- Facebook: connected to the Page **{r.json().get('name')}**" if r.status_code == 200 else
                   f"- Facebook: the saved Page token was refused (HTTP {r.status_code}). Connect again.")
    elif not relayed:
        out.append("- Facebook: not connected (no `FACEBOOK_PAGE_TOKEN` secret)")
    if e.get("COMPOSIO_API_KEY"):   # Instagram and the Facebook Page through Composio (no Meta developer account)
        from pipeline.publish.social import Composio
        cp = Composio(e["COMPOSIO_API_KEY"], e.get("COMPOSIO_USER_ID", ""))
        try:
            pages = cp.pages()
            out.append("- Composio, Facebook: " + (", ".join(f"Page **{x['name']}**" for x in pages) or "no Page connected"))
        except Exception as exc:  # noqa: BLE001
            out.append(f"- Composio, Facebook: not usable ({exc})")
        try:
            me = cp._run("INSTAGRAM_GET_USER_INFO", ig_user_id="me")
            out.append(f"- Composio, Instagram: connected as **@{me.get('username')}**")
        except Exception as exc:  # noqa: BLE001
            out.append(f"- Composio, Instagram: not usable ({exc})")
    if e.get("BUFFER_API_KEY"):   # Instagram and the Facebook Page through Buffer (no Meta developer account)
        from pipeline.publish.social import Buffer
        try:
            chans = Buffer(e["BUFFER_API_KEY"]).channels()
            out.append("- Buffer: connected, channels " + (", ".join(f"**{c['service']}** ({c['name']})" for c in chans) or "none"))
            out += [f"  - {s}: not connected in Buffer, so nothing posts there" for s in ("instagram", "facebook")
                    if sum(c["service"] == s for c in chans) != 1 and not e.get({"instagram": "INSTAGRAM_TOKEN", "facebook": "FACEBOOK_PAGE_TOKEN"}[s])]
        except Exception as exc:  # noqa: BLE001
            out.append(f"- Buffer: the saved key was refused ({exc}). Make a new one.")
    if e.get("YOUTUBE_REFRESH_TOKEN") and e.get("GOOGLE_CLIENT_ID"):
        t = requests.post("https://oauth2.googleapis.com/token", timeout=60, data={
            "client_id": e["GOOGLE_CLIENT_ID"], "client_secret": e.get("GOOGLE_CLIENT_SECRET", ""),
            "refresh_token": e["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"}).json()
        ch = requests.get("https://www.googleapis.com/youtube/v3/channels", timeout=60, params={"part": "snippet", "mine": "true"},
                          headers={"Authorization": f"Bearer {t.get('access_token', '')}"}).json().get("items", [])
        if ch:
            sn = ch[0]["snippet"]
            ok = sn.get("customUrl", "").lower().lstrip("@") == expected_channel() or not expected_channel()
            out.append(f"- YouTube: connected to **{sn['title']}** ({sn.get('customUrl', '')})"
                       + ("" if ok else " ⚠️ NOT the show's channel: connect again and pick AI This Week")
                       + (" · analytics allowed" if "yt-analytics" in str(t.get("scope", "")) else " · no analytics permission"))
        else:
            out.append("- YouTube: the saved sign-in was refused. Connect again.")
    else:
        out.append("- YouTube: sign-in saved" if e.get("YOUTUBE_REFRESH_TOKEN") else "- YouTube: not connected")
    out.append("- TikTok: sign-in saved" if e.get("TIKTOK_REFRESH_TOKEN") else "- TikTok: not connected")
    return "\n".join(out) + "\n"


def exchange(platform: str, raw: str) -> None:
    code, e = code_of(raw), os.environ
    if "code=" not in raw and (not code or code.startswith("http")):
        sys.exit("The address you pasted has no sign-in code in it (GitHub can drop it from the address bar). "
                 "For LinkedIn and Instagram, make the token on the platform's own page instead: see docs/SOCIAL.md.")
    if platform == "youtube":
        d = _json(requests.post("https://oauth2.googleapis.com/token", timeout=60, data={
            "code": code, "client_id": e["GOOGLE_CLIENT_ID"], "client_secret": e["GOOGLE_CLIENT_SECRET"],
            "redirect_uri": GOOGLE_REDIRECT, "grant_type": "authorization_code"}), "Google")
        if not d.get("refresh_token"):
            sys.exit("Google gave no refresh token: sign in again with the link (it asks for consent each time)")
        me = requests.get("https://www.googleapis.com/youtube/v3/channels", timeout=60,
                          params={"part": "snippet", "mine": "true"},
                          headers={"Authorization": f"Bearer {d['access_token']}"}).json().get("items", [])
        if not me:
            sys.exit("This Google identity has no YouTube channel: sign in again and pick the AI This Week channel")
        print(f"YouTube channel: {me[0]['snippet']['title']} ({me[0]['snippet'].get('customUrl', '')})")
        want = expected_channel()
        got = str(me[0]["snippet"].get("customUrl", "")).lower().lstrip("@")
        if want and got != want:   # 2026-11-19: the personal channel was picked and replaced the show's sign-in
            sys.exit(f"That is not the show's channel (@{want}). Nothing was saved. Open the link again and, "
                     "when Google asks which account or channel, pick AI This Week.")
        ok = store_secret("YOUTUBE_REFRESH_TOKEN", d["refresh_token"])
    elif platform == "instagram":
        short = _json(requests.post("https://api.instagram.com/oauth/access_token", timeout=60, data={
            "client_id": e["INSTAGRAM_APP_ID"], "client_secret": e["INSTAGRAM_APP_SECRET"],
            "grant_type": "authorization_code", "redirect_uri": redirect(), "code": code}), "Instagram")
        long = _json(requests.get("https://graph.instagram.com/access_token", timeout=60, params={
            "grant_type": "ig_exchange_token", "client_secret": e["INSTAGRAM_APP_SECRET"],
            "access_token": short["access_token"]}), "Instagram long-lived")
        me = requests.get("https://graph.instagram.com/me", timeout=60, params={
            "fields": "user_id,username,account_type", "access_token": long["access_token"]}).json()
        print(f"Instagram account: @{me.get('username')} ({me.get('account_type')})")
        ok = store_secret("INSTAGRAM_TOKEN", long["access_token"])
    elif platform == "facebook":
        short = _json(requests.get(f"{FB}/oauth/access_token", timeout=60, params={
            "client_id": e["META_APP_ID"], "client_secret": e["META_APP_SECRET"], "redirect_uri": redirect(),
            "code": code}), "Facebook")
        long = _json(requests.get(f"{FB}/oauth/access_token", timeout=60, params={
            "grant_type": "fb_exchange_token", "client_id": e["META_APP_ID"], "client_secret": e["META_APP_SECRET"],
            "fb_exchange_token": short["access_token"]}), "Facebook long-lived")
        # a Page token made from a long-lived user token does not expire
        page = facebook_page(long["access_token"], (e.get("FACEBOOK_PAGE_NAME") or "AI This Week").lower(),
                             e.get("FACEBOOK_PAGE_ID") or setting("facebook_page_id"))
        print(f"Facebook Page: {page.get('name', page['id'])}")
        ok = store_secret("FACEBOOK_PAGE_ID", page["id"]) and store_secret("FACEBOOK_PAGE_TOKEN", page["access_token"])
    elif platform == "tiktok":
        d = _json(requests.post("https://open.tiktokapis.com/v2/oauth/token/", timeout=60,
                                headers={"Content-Type": "application/x-www-form-urlencoded"}, data={
            "client_key": e["TIKTOK_CLIENT_KEY"], "client_secret": e["TIKTOK_CLIENT_SECRET"], "code": code,
            "grant_type": "authorization_code", "redirect_uri": redirect()}), "TikTok")
        me = requests.get("https://open.tiktokapis.com/v2/user/info/", timeout=60, params={"fields": "display_name"},
                          headers={"Authorization": f"Bearer {d['access_token']}"}).json()
        print(f"TikTok account: {me.get('data', {}).get('user', {}).get('display_name')}  scopes: {d.get('scope')}")
        ok = store_secret("TIKTOK_REFRESH_TOKEN", d["refresh_token"])
    elif platform == "linkedin":
        d = _json(requests.post("https://www.linkedin.com/oauth/v2/accessToken", timeout=60, data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": redirect(),
            "client_id": e["LINKEDIN_CLIENT_ID"], "client_secret": e["LINKEDIN_CLIENT_SECRET"]}), "LinkedIn")
        me = requests.get("https://api.linkedin.com/v2/userinfo", timeout=60,
                          headers={"Authorization": f"Bearer {d['access_token']}"}).json()
        from datetime import datetime, timedelta, timezone
        until = (datetime.now(timezone.utc) + timedelta(seconds=int(d.get("expires_in", 5184000)))).strftime("%Y-%m-%d")
        print(f"LinkedIn profile: {me.get('name')}  token valid until {until}")
        ok = store_secret("LINKEDIN_TOKEN", d["access_token"]) and store_secret("LINKEDIN_TOKEN_UNTIL", until)
    else:
        sys.exit("platform: youtube | instagram | facebook | tiktok | linkedin")
    if not ok:
        sys.exit("token obtained but not stored: add the SECRETS_PAT secret (see docs/SOCIAL.md)")
    print("Connected and stored.")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "links":
        print(links())
    elif len(sys.argv) >= 2 and sys.argv[1] == "check":
        print(check())
    elif len(sys.argv) == 4 and sys.argv[1] == "exchange":
        exchange(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
