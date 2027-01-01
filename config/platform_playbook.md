# Platform playbook

What holds on every platform, and what holds on one only. Founder 2026-12-15: a finding from one platform's review is
not applied to the others unless it is listed here as cross-platform. Episode length, story beats, packaging and the
publish slot stay in `config/monetisation_playbook.md`.

Each rule names its source review and where it is enforced. A test result moves a rule between sections only on the
founder's word.

## Every platform (the clip is one file, posted to all five)

| Rule | Source | Enforced in |
|---|---|---|
| Shorts of 25-32 s plus the end card | TikTok review 2026-12-14: 245 median views at 35 s or less vs 162 longer | `post.shorts.max_seconds: 32`; breaking `SHAPE` (55-80 words) |
| One story, one payoff: no side-story line, even from the same article | TikTok review 2026-12-14 (DoorDash: the encryption-guidance line) | `breaking.SHAPE` |
| First line straight to the point, with the concrete consequence and a named company | Instagram review 2026-12-13 | `breaking.SHAPE` |
| One clip per 20 h across the queue; the other language 24 h later | Instagram review 2026-12-13 | `social.min_gap_hours`, `twin_gap_hours` |
| The opening (A/B/C) is under test until 28 Dec (extended from 23 Dec, founder 2026-12-23); the winner becomes `post.shorts.hook_variant` | TikTok review, test 1 | `post.shorts.hook_test` |
| Breaking Shorts on security and money stories first; another topic needs 3 outlets | Channel review 2026-12-15: 2-10x the views of launches on TikTok, Facebook, YouTube Shorts (founder: "shift the mix") | `breaking.prefer_topics`, `other_topics_min_sources` |
| Footage covers carry one accent per topic (security orange-red, money green, else gold), an EN / عربي tag, and the presenter on one story in three | Founder 2026-12-17 from the TikTok grid; one cover file serves every platform, so it is listed here | `short_cover.ACCENTS`, `post.shorts.cover.{topic_accent,lang_tag,face_every}` |

## TikTok

Role: awareness and pulling viewers to YouTube. TikTok's per-view pay is not open to UAE creators (review 2026-12-14).

| Rule | Source | Enforced in |
|---|---|---|
| TikTok gets its own cut of each news Short: footage fills the screen, one opening line over the first sentence, 2-4 words at a time, "Answer in the comments" on the closing question, no title or end card. Variant D (E: the presenter speaks the first sentence, only after the founder approves that narration) | reach review and founder 2026-12-31; two-week test to 14 Jan, read at 72 h: watch time first (4-9 s before, aim 10+), then views | `post.shorts.tiktok_cut`, `post/tiktok_cut.py`, `presenter_ok` in `reviewed/<week>/shorts.yaml` |
| Arabic first, the English version a day later (it waits at most 12 h for its Arabic twin) | founder 2026-12-31: median 341 views Arabic (8 posts) against 151 English (47) | `per_platform.tiktok.lead_lang` |
| No "Full episode on YouTube" line in the caption; the link stays in the bio | review 2026-12-14 (launch posts with it: 0-2 views) | `social.per_platform.tiktok.more` |
| Tags: the Short's company tag, then #AI #CyberSecurity #UAE #Dubai (Arabic: the Arabic set), 5 at most | review 2026-12-14 | `per_platform.tiktok.hashtags_*` |
| 17:00-23:00 Dubai only, 3 h apart (two a day at most), Arabic first (above). The 20 h gap of the other platforms does not apply | founder 2026-12-25 (17:00: review 2026-12-14, both ~1K-view breakouts went out around then) | `per_platform.tiktok.hour_utc`, `until_hour_utc`, `min_gap_hours`, `own_spacing` |
| Every topic goes to TikTok again from 25 Dec (security and money only, 16-24 Dec) | founder 2026-12-25: the rule skipped 5 stories in a row and nothing was posted after 19 Dec | `per_platform.tiktok.topics_until`, `social.topic_words` |
| Every post is logged and read 72 h after posting | review 2026-12-14 | `data/tiktok_tests.csv`, `scripts/tiktok_tracker.py` |

### Tests (one variable at a time; judged at 72 h)

| Test | Dates | Variants | Metric | Adopt when |
|---|---|---|---|---|
| 1. Opening | 16-28 Dec (extended from 23 Dec: 3 reads by then) | A current (2) · B presenter speaking from 0:00 (3) · C one bold line over moving footage (3) | average watch time | the variant's median beats A's by 50% (about 8 s vs 4 s) |
| 2. Ending | after test 1; not run in Dec (test 1 extended to 28 Dec) | winning opening + caption question · + question spoken at 0:02 and at the end | comments + shares per 100 views | 1 comment per 100 views |
| 3. Topic and language | 25 Dec-4 Jan (from 29 Dec; founder 2026-12-25) | same story EN and AR 3 h apart (3 pairs) + 2 non-security controls | views at 72 h, viewers by country | median within 20% of the security EN baseline |
| 4. Surprising fact first | from 15 Jan, after the full-screen cut's test is read (founder 2027-01-01, `docs/research/2027-01-01-tiktok-creator-academy.md`) | the story's most surprising confirmed fact or quote as the opening line, on screen and spoken ("Humans are stupid", not "Meta AI Chief Says He's Sorry") · the opening as now | average watch time at 72 h, then views | the median beats the full-screen cut's own by 30% |

The samples are small (2-3 posts a variant): a result is directional. Variant B costs about $0.30 a Short (HeyGen face
clip, founder's go-ahead 2026-12-15) and falls back to C when no clip can be made. Test 2 changes the script (a spoken
question), so it is built after test 1 decides the opening.

If no opening lifts watch time, the next test is a 15 s face-to-camera phone clip of the founder. If Arabic stays near
340 views whatever the opening, Arabic is a steady baseline, not a growth lever.

### Covers (founder 2026-12-17)

The TikTok grid showed near-identical tiles: TikTok used each Short's first frame, because the Buffer route sent
no cover. The For You feed autoplays (99% of views), so covers matter on the profile and in search.

| Rule | Enforced in |
|---|---|
| The 15 Dec footage cover is the TikTok cover too, so it no longer depends on the opening under test | `buffer_tiktok_poster` sends `cover_jpg_url` as Buffer's `thumbnailUrl`; refused, the post goes without it |

To check on the first post: does the TikTok tile show the cover? If Buffer's `thumbnailUrl` does not reach TikTok,
the next step is a cover frame inside the end card with TikTok pointed at it (never the first frame, the opening
under test). Measure: TikTok Studio profile views against new followers, two weeks before and after. The cover's
design (accent, tag, presenter) is under "Every platform" above.

## YouTube

Test from 1 January 2027 (`docs/research/2027-01-01-youtube-shorts-reach-review.md`, founder "Start YouTube test"): Shorts use the
full-screen cut, the title is the opening line (fact-checked with the script since then), and news older than 3 days is not uploaded
(`per_platform.youtube`: `full_screen`, `title_from_hook`, `max_age_days`). Judge on engaged views as a share of starts: 23% before.

Review 2026-12-15: 68 subscribers, 26 long-form watch hours in 12 months, episodes half gone by 33-37 s, 4 in 10 views
from the US through the Shorts feed. The only platform with a payout, and the pick for paid ads: $150 from
12 to 25 Jan 2027 (founder 2026-12-15: not over the holidays), UAE/KSA/Qatar/Kuwait, judged on cost per subscriber.

Unchanged by the TikTok review. Captions link the latest episode and the channel; the Short's related video is its
own-language episode; the first comment carries the channel's answer and is pinned. YouTube Studio's "viewed vs
swiped away" figure is a free second read on test 1's openings.

| Rule | Source | Enforced in |
|---|---|---|
| Shorts send no subscriber alert, so episodes get YouTube's 3 alerts a day (Shorts also leave the Subscriptions feed) | Founder 2026-12-24: subscribers got no alerts; 45 of 4,310 views came from them, mostly on Shorts | `social.youtube_shorts_notify` |
| At most 3 uploads in any 24 h, episodes included; a Short waits, an episode never does | Founder 2026-12-24 (YouTube Help 7389684) | `social.per_platform.youtube.max_per_24h` |

## Instagram

Test 31 Dec to 14 Jan (`docs/research/2026-12-31-instagram-reach-review.md`, founder "Start Instagram test"): the full-screen
cut made for TikTok, and English only for stories whose title names the Gulf (`per_platform.instagram.full_screen`,
`gulf_only_lang`, `gulf_only_until`, `social.gulf_words`; `keep_on: [instagram]` on a clip lets one through). A Reel in the new cut
carries `cut` in its post record. Read plays at 72 h: Arabic median 113 and English 20 before.

Review 2026-12-15 (`docs/research/2026-12-15-channels-review.md`): median 23 views (EN), average play 4 s, 2 follows
in 30 days. The same opening fault as TikTok; no Instagram-only change yet.

Instagram review 2026-12-13 rules stand: place tags over generic ones, topic tags only when the Short names them,
one clip a day (two from 26 Dec: the 10 h gap below), the two languages a day apart.

Arabic first, English kept (founder 2026-12-26; also under Facebook): the Arabic version goes out here first and the
English one 24 h after it; an English breaking Short waits at most 12 h for its Arabic twin's `post`, then goes alone.
Meta keeps its own 10 h gap and posts 09:00-23:00 Gulf only (founder 2026-12-30, `hours_utc`). Evidence: Instagram Arabic Reels 99-128 views vs English mostly 10-55; Facebook before 13
Dec, Arabic median about 48 vs English about 21. Enforced by `per_platform.{instagram,facebook}.lead_lang`.

## Facebook

Review 2026-12-15: median 17 views, average play 3 s, 11 shares, no follows, no earnings. Kept (founder 2026-12-15).
Creator payments join automatically once the criteria are met (content monetisation: 10,000 followers and 150,000
views in 28 days; Stars: 500 followers for 30 days; Subscriptions: 5,000); there is no form.

Arabic first, English kept (founder 2026-12-26; also under Instagram): the Arabic version goes out here first and the
English one 24 h after it; an English breaking Short waits at most 12 h for its Arabic twin's `post`, then goes alone.
Meta keeps its own 10 h gap and posts 09:00-23:00 Gulf only (founder 2026-12-30, `hours_utc`). Evidence: Instagram Arabic Reels 99-128 views vs English mostly 10-55; Facebook before 13
Dec, Arabic median about 48 vs English about 21. Enforced by `per_platform.{instagram,facebook}.lead_lang`.

## LinkedIn

Review 2026-12-15: the strongest channel. 6,394 impressions in 28 days, 21 comments, audience senior and enterprise IT.
Episode posts lead (744 and 684 impressions). Its numbers go in the sponsor media kit; no ads here (organic already
reaches the right people).

Shorts go out 09:00-23:00 Gulf only (founder 2026-12-30, `per_platform.linkedin.hours_utc`), 20 h apart.

## Facebook and LinkedIn (captions)

Unchanged. Captions name and link the episode; LinkedIn keeps its own three tags.

## Hashtags in use now, on every Short (founder, 31 December 2026)

Checked just before each post (`pipeline/publish/trending.py`, settings `social.trending_tags`). At most two new tags on
topic and two off topic; the platform's cap (Instagram and TikTok accept 5; Facebook 6), the Short's first tag and one place tag stay.

| Rule | Why |
|---|---|
| One tag in use on the story's own topic, read on that platform this week and confirmed true of the Short | the raw list for a story on one Indian bank held #vodafone, #australia and other banks' names |
| Up to two light, neutral tags may be off topic, for reach: TikTok, Instagram, Facebook. The most viewed first, never under 50,000 views in the week | founder: "we can do even 2 off topic, as long as they're very high rank and gives us more reach" |
| Never off topic on YouTube | its help page: unrelated hashtags "may result in the removal of your video" (support.google.com/youtube/answer/6390658) |
| Not off topic on LinkedIn | it bars irrelevant posts, and shows no such trends |
| Never war, deaths, religion, politics, named people, places or brands as the off-topic tag | that day's top Gulf trend was a deadly missile attack on Riyadh |

What a waiting post would get: workflow `social`, action `tags` (posts nothing). What each post got: `hashtags` on its record in
`data/social_queue.json`. Instagram says hashtags help search and do not add reach, so judge this by views, not by belief.
