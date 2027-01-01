# Shorts, Reels and TikTok — on the platforms' own APIs

YouTube, TikTok and LinkedIn post on the platforms' own APIs. Instagram and the Facebook Page have no token
of their own (Meta's developer sign-up is blocked), so they go through Composio, or Buffer if that is set
(`social.relay`); this replaces "no third-party posting service" (founder, 2026-11-13). Code:
`pipeline/publish/social.py`, `scripts/social.py`, `scripts/connect.py`; workflows `social` (hourly) and `connect`.

## What goes where (checked against the code, the repository's secrets and each live account, 2026-12-11)
What is connected is worked out in one place, `pipeline/publish/release_status.py`, from the settings and the
secrets that are set. The reply to `publish`, the "ready to check" message and `social.posters` all read it.

| Platform | Full episode | Shorts (weekly and breaking) | State on 2026-11-23 |
|---|---|---|---|
| YouTube | Uploaded private, public at the Sunday slot | Automatic | Connected |
| LinkedIn | Video, once the episode is public | Automatic | Connected |
| Facebook Page | Native video with our own Page token (`FACEBOOK_PAGE_ID`, `FACEBOOK_PAGE_TOKEN`); else a link post through Composio | Reel with our own Page token when set (AI label sent, Composio as fallback), else through Composio | Posting works through Composio (41 Reels live on 11 Dec). Own Page token: app permissions added 12 Dec; sign-in (`connect` → `facebook`) is the founder's step |
| Instagram | Never | Reel through our own Meta app when `INSTAGRAM_GRAPH_TOKEN` answers (2026-12-12), else through Composio | Own app "AI This Week Publisher" made 11 Dec; token saved 12 Dec, first Reel through it not yet seen. Composio stays as the fallback |
| TikTok | Never | Through Buffer, public, AI label on (`tiktok_via: buffer`, 2026-11-25) | Posting works (47 posts live on 11 Dec). Our own app is submitted for TikTok's review: "In review" on 11 Dec; the daily task `tiktok-audit-watch` watches Gmail for the decision |
| WhatsApp (your status) | By hand, from the "WhatsApp kit" issue | By hand, same issue | The AI This Week WhatsApp Channel is no longer promoted (founder 2026-11-28) |
| WhatsApp alerts to the founder | | | Off: `WHATSAPP_PHONE` and `CALLMEBOT_APIKEY` are not set |

A platform that is not connected is skipped, and now says so: a warning in the log, a `⏭️` line in the run
summary, and a note on the queue entry that the "posted" comment shows. The run still passes.

Shorts captions on YouTube, LinkedIn and Facebook end with "Follow us: Instagram · TikTok" (`social.follow`,
founder 2026-11-28; the WhatsApp Channel link was removed). Instagram and TikTok captions show no clickable links.

## How it runs each week
1. The edit makes three vertical clips (`output/<week>/shorts/`).
2. `social` with action **plan**, week `<week>`: the clips go to a public release `social-<week>`
   (Instagram fetches from that URL) and into `data/social_queue.json`, due Mon/Wed/Fri 15:00 UTC.
3. They wait for your OK: `social` action **approve**, week `<week>`.
4. Every hour `social` posts what is approved and due, on each connected platform, and records the
   result in the queue. A failed platform is retried next hour (3 tries), the others are not reposted.

TikTok: Shorts post public through Buffer (`social.tiktok_via: buffer`, since 2026-11-25). Our own app cannot post
publicly until TikTok approves its review (submitted; "In review" on 2026-12-11). When it is approved: remove
`tiktok_via: buffer`, set `tiktok_mode: direct` and `tiktok_privacy: PUBLIC_TO_EVERYONE`, test one post, then
disconnect TikTok in Buffer. Without `BUFFER_API_KEY` the direct route sends each Short to your TikTok drafts
(`tiktok_mode: inbox`).

A Buffer post whose status is still "sending" when the run's wait ends is recorded `unconfirmed`. The next hourly
run asks Buffer again (`social.settle_unconfirmed`): sent → recorded as posted with its link; a Buffer error → an
ordinary failure, retried as usual; still sending → asked again next hour.

## One-time setup (founder)

### 0. A key that lets the workflows store tokens — `SECRETS_PAT`
GitHub → Settings → Developer settings → Fine-grained tokens → Generate:
repository **ai-youtube-pipeline** only, permission **Secrets: Read and write**, expiry 1 year.
Save it as repository secret `SECRETS_PAT`. (Tokens are refreshed every run and written back with it.)

### 1. YouTube (Shorts) — reuses the Google app you already made
Google Cloud → Clients → your web client (`playground`) → Authorized redirect URIs → add `http://localhost`.

### 2. Instagram (Reels)
Instagram must be a **Professional** account (Business or Creator).
developers.facebook.com → My Apps → Create app → use case **Manage messaging & content on Instagram**
→ API setup with Instagram login → add your Instagram account as a tester and accept the invite
(instagram.com → Settings → App and websites → Tester invites) → Business login settings →
redirect URI `https://github.com/wisamk-ctrl/ai-youtube-pipeline` → copy the **Instagram app ID**
and **secret** into secrets `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET`.
In the app's permissions, keep **instagram_business_manage_comments** on: the daily inbox reads and answers comments with it.
No app review is needed while the only account is your own. The app must be **Live**: in Development mode posts are seen only by the app's own admins (2026-12-26).

### 2b. Instagram through our own Meta app (set up 2026-12-11/12; replaces step 2 for new apps)
Meta no longer offers "API setup with Instagram login" to new apps, so the app **AI This Week Publisher**
(developers.facebook.com, app 1171001005891391, business portfolio **AI This Week**) uses the unified login:
Use cases → Instagram → API setup with Unified login → **Generate token** next to aithisweekme. The token starts
with `EAA`, belongs to a system user and does not expire. It is shown once: save it as the secret
`INSTAGRAM_GRAPH_TOKEN`. The account it posts to is `social.instagram_user_id` in `config/settings.yaml`.
- Every run first asks the token who it is. If it does not answer, Instagram goes through Composio as before.
- A Reel the own app refuses before publishing goes through Composio instead, with a note on the queue entry.
  A failure at the publish call is `unconfirmed`: it may be live, so it is never sent again.
- An Instagram-login token (`INSTAGRAM_TOKEN`, `IGAA…`) still comes first if one is ever set.
- The template has no insights permission: Reel views still come from the weekly reach read.
- The Page and the Instagram profile moved from the K25X portfolio to **AI This Week** on 2026-12-12. Composio's
  Facebook access is tied to a portfolio (Facebook → Settings → Business integrations → Composio): it must list
  AI This Week, or `connect` check says "Composio, Facebook: no Page connected".

### 2c. Facebook Page through our own Meta app (2026-12-12)
The same app (**AI This Week Publisher**) has the use case "Manage everything on your Page" with
`pages_show_list`, `pages_manage_posts` and `pages_read_engagement` (no `publish_video`: Meta answers "Invalid Scopes").
Secrets `META_APP_ID` (set) and `META_APP_SECRET` (App settings → Basic → Show). Then `connect` → **links**, open the
Facebook link, continue as the Page's admin and tick the AI This Week Page; copy the whole address GitHub lands on and
run `connect` → **facebook** with it as **code** within a few minutes. The run stores `FACEBOOK_PAGE_ID` and
`FACEBOOK_PAGE_TOKEN` itself (a Page token made from a long-lived user token does not expire).
- With the token set, Reels post directly, marked AI-generated. A refusal before publishing sends that Reel through
  Composio (noted on the queue entry); a failure at the publish call is `unconfirmed`, never sent again.
- The episode post becomes a native video on the Page instead of a link post (`phase_announce`): watch the first one.
- The Page sits in a business portfolio, so Facebook's own list of Pages comes back empty after sign-in. The run then
  asks for the Page by `social.facebook_page_id`. If that fails too, the run's last line names the permissions granted.

### 3. TikTok
developers.tiktok.com → Manage apps → Connect an app → add products **Login Kit** and
**Content Posting API** (turn on Direct Post) → scopes `user.info.basic`, `video.upload`,
`video.publish` → redirect URI `https://github.com/wisamk-ctrl/ai-youtube-pipeline` →
copy **Client key** and **Client secret** into `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`.
Submit the app for review when you can (it lifts the private-only limit).

### 3b. LinkedIn (posts on your own profile)
linkedin.com/developers/apps → Create app (it asks for a company page: pick or create one; posting still goes
to your own profile) → Products: add **Share on LinkedIn** and **Sign In with LinkedIn using OpenID Connect**
→ Auth → Authorized redirect URLs: `https://github.com/wisamk-ctrl/ai-youtube-pipeline` → copy **Client ID**
and **Primary Client Secret** into `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`.
LinkedIn gives a personal app no refresh token: the sign-in lasts 60 days. The Saturday check opens a
"Show at risk" note 10 days before it ends; reconnecting takes a minute.

### 4. Connect (each platform, about a minute)
Actions → **connect** → Run workflow → platform **links**. The sign-in links appear on the
**Connect accounts** issue. Click one, sign in as the show's account, allow; copy the whole address
the browser lands on (for YouTube a "can't connect" localhost page — expected), then
Actions → **connect** → platform `youtube|instagram|tiktok`, paste it as **code**. The run prints the
account it connected, so you can see it is the right one.

## The daily comment inbox
Every morning (09:13 Gulf) the `inbox` workflow reads new comments, sorts them and drafts replies, then opens an
**Inbox: <date>** issue (GitHub e-mails it to you). Nothing substantive is posted until you answer that issue:

    approve 3 5        post the drafts numbered 3 and 5
    approve all        post every draft still waiting
    edit 3: your text  post your own words under comment 3
    skip 4             leave comment 4 unanswered

You can answer from the GitHub app or by replying to the e-mail. Only the repository owner's comment counts.

| Platform | Read comments | Reply | Like a comment |
|---|---|---|---|
| YouTube | yes | yes, after your approval | not offered to apps: the issue lists links |
| Instagram | yes, once connected | yes, after your approval | not offered to apps: the issue lists links |
| LinkedIn (your profile) | no: LinkedIn has closed that permission | no | no: the issue links your recent posts |
| TikTok | no: there is no comment access for a posting app | no | no: the issue links your recent posts |

- Positive comments are listed with one-tap links to like. `inbox.auto_thanks: true` in `config/settings.yaml`
  also posts a short fixed thank-you under them on YouTube and Instagram (off by default).
- A piece of feedback about the show that three different viewers raise is written to `docs/LESSONS.md`.
- The repository is public, so the Inbox issues are public too. The comments in them are already public
  on the platforms; the drafts are not until you approve them.

## The quick way to connect LinkedIn and Instagram (no address to copy)
The sign-in link ends on a GitHub page, and GitHub can drop the code from the address bar (it did on
2026-11-16). Both platforms can hand you the token directly instead:

- **LinkedIn:** linkedin.com/developers/tools/oauth/token-generator → pick your app → tick `openid`,
  `profile`, `w_member_social` → Request access token → sign in and allow → copy the token into a repository
  secret named `LINKEDIN_TOKEN`. Add a second secret `LINKEDIN_TOKEN_UNTIL` with the date 60 days ahead
  (YYYY-MM-DD) so the Saturday check reminds you to renew it.
- **Instagram:** in your Meta app → Instagram → API setup with Instagram login → next to your account,
  Generate token → copy it into a repository secret named `INSTAGRAM_TOKEN`. The pipeline keeps it fresh.

Then Actions → **connect** → platform **check**: it replies on the Connect accounts issue with the
account each saved sign-in reaches.

## Facebook Page, Instagram and WhatsApp (founder 2026-11-18)

**What posts where, automatically**
- Shorts (weekly and breaking): YouTube Shorts, Instagram Reels, **Facebook Page Reels**, TikTok, LinkedIn.
- Episode: YouTube, then native video on LinkedIn (`phase_announce`). On the Facebook Page it is native video
  only with a Page token; without one it is a link post through Composio (the case today).
- WhatsApp: no official API posts to a personal status or a Channel. The hourly "WhatsApp kit" issue
  (`scripts/channel.py`) hands the founder the clip and caption; the last tap is his.

**One-time setup (founder, about 30 minutes)**
1. Instagram: Settings → Account type → switch to **Professional** (Creator or Business).
2. Facebook: create the Page "AI This Week", then in Instagram link the account to that Page.
3. developers.facebook.com → Create app → type **Business**. Add two products:
   - **Facebook Login for Business**: valid OAuth redirect URI `https://github.com/wisamk-ctrl/ai-youtube-pipeline`.
   - **Instagram** → "API setup with Instagram login": same redirect URI; add the Instagram account as a tester and accept the invite in Instagram.
   Switch the app to **Live** (App settings → Basic: privacy policy, terms and data-deletion links, category; then
   Publish). In Development mode every Page post is seen only by people with a role on the app (2026-12-26).
4. GitHub → Settings → Secrets → Actions: `META_APP_ID`, `META_APP_SECRET` (App settings → Basic),
   `INSTAGRAM_APP_ID`, `INSTAGRAM_APP_SECRET` (Instagram → API setup).
5. Run the `connect` workflow with `links`, open each link from the "Connect accounts" issue, then run
   `connect` with `facebook` / `instagram` and the address the browser landed on. `check` confirms both.

## The weekly LinkedIn carousel (founder 2026-12-07)
A PDF document post on the founder's profile with the episode's main stories (cover, one page per story: what
happened, why it matters, what it means for the Gulf; then a closing page with the link and the AI-twin note).
1. Actions → **carousel** → week (`2026-W49-en` English, `2026-W49` Arabic), action **draft**. It writes
   `reviewed/<week>/carousel.json` from the approved script (every figure must be in the script) and attaches the
   PDF to the run. Edit the JSON if a line needs changing.
2. Actions → **carousel** → same week, action **post**: renders the PDF from the JSON and posts it, once per week.
Arabic pages are right to left, in MSA (text on screen), with Arabic hashtags only.

A stand-alone Instagram carousel (founder 2027-01-01, the saves test) has its own folder with only a `carousel.json`: the
slides written out under `slides`, and the approved `caption` and `first_comment`. Action **render** shows the PDF and checks
that Instagram answers, without posting; action **instagram** posts it once. First one: `2027-01-04-carousel-gulf-cloud-en`.

## Facebook Stories and picture posts (founder 2026-12-25)
Workflow **facebook** (`scripts/facebook.py`), with its own record `data/facebook.json`. Both parts are on since
2026-12-25.
- **Stories** (`social.facebook_stories`): a Reel out on the Page goes out as a Story within a day, with the AI label.
  Clips over 60 s are skipped. Test one: Actions → facebook → **story** with the Short's queue id (it is public).
- **Posts** (`social.facebook_posts`): Monday's issue "Facebook posts: <week>" shows the slides and one picture in both
  languages. Reply `facebook slides` or `facebook picture` (add `en` or `ar` for one language). They go out a day apart,
  English first. A post with a figure that is not in the script is refused.
- `unconfirmed` in the record: the publish call failed and the post may be live. Look at the Page; it is never resent.

## The YouTube community poll kit (founder 2026-12-07)
YouTube gives apps no way to post on the Community tab, so every Thursday 09:31 Gulf the `community-poll` workflow
opens an issue "Community poll: <date>" with the question (English and Arabic), four options from the week's biggest
AI stories in the news watch (most outlets first; the biggest regional story keeps a seat), a source for each, and
the steps to post it from the YouTube app. Reword or swap any option before posting. Actions → community-poll →
Run workflow (dry run) prints it without opening an issue.

## The episode keyword list (founder 2026-12-07)
Actions → **keywords** → week. It checks the episode's own terms (tags, story headlines, the show's standing terms)
against YouTube's search suggestions in the UAE and Saudi Arabia, then comments on the week's Review issue: which terms
people search, which Arabic spelling wins, whether the title carries a searched term, and suggested tags and hashtags
to copy into `reviewed/<week>/meta.yaml`. Suggestions show what is searched, not how much: YouTube publishes no volumes.
It runs on its own for every new episode: on the Arabic week right after the script (weekly run), and on the English
edition right after `translate`. The workflow stays for re-running a week by hand.

## Instagram trial Reels: looked at, not built (2026-12-07)
The strategy lists trial Reels (shown to non-followers first) to test hooks and English against Arabic. Meta added
them to the publishing API on 3 December 2025: an optional `trial_params` object with `graduation_strategy`
(`MANUAL` or `SS_PERFORMANCE`) on the Reel's media container, for professional accounts Instagram has enabled
([Meta changelog](https://developers.facebook.com/docs/instagram-platform/changelog)). Not built yet, for three reasons:
- Our Reels go out through Composio, and it is not known whether its Instagram tool passes `trial_params` on.
- It cannot be tested without posting a real Reel, and the breaking Shorts post on their own: an untested field on
  that path could stop them.
- The account is small, so nearly every view already comes from non-followers; a trial tells us little until there
  are followers to compare against.
To build it later: a `social.instagram_trial` setting (off by default) passed to `Instagram.post_reel` and
`Composio.post`, tried first on one approved weekly clip with the founder watching.

## Written Arabic on LinkedIn and Facebook: Modern Standard Arabic (founder 2026-12-08)
The show is spoken in Ammani Arabic, but anything written for LinkedIn or the Facebook Page (the episode post
`linkedin_post_ar` in `reviewed/<week>/meta.yaml`, the carousel, captions) is in clear Modern Standard Arabic, like
the on-screen text. The W49 episode post of 2026-12-07 was written in colloquial before this decision.
