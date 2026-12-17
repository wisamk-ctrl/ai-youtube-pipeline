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
| The opening (A/B/C) is under test until 23 Dec; the winner becomes `post.shorts.hook_variant` | TikTok review, test 1 | `post.shorts.hook_test` |
| Breaking Shorts on security and money stories first; another topic needs 3 outlets | Channel review 2026-12-15: 2-10x the views of launches on TikTok, Facebook, YouTube Shorts (founder: "shift the mix") | `breaking.prefer_topics`, `other_topics_min_sources` |

## TikTok

Role: awareness and pulling viewers to YouTube. TikTok's per-view pay is not open to UAE creators (review 2026-12-14).

| Rule | Source | Enforced in |
|---|---|---|
| No "Full episode on YouTube" line in the caption; the link stays in the bio | review 2026-12-14 (launch posts with it: 0-2 views) | `social.per_platform.tiktok.more` |
| Tags: the Short's company tag, then #AI #CyberSecurity #UAE #Dubai (Arabic: the Arabic set), 5 at most | review 2026-12-14 | `per_platform.tiktok.hashtags_*` |
| 17:00 Dubai slot; at most one TikTok post per 20 h | review 2026-12-14 (both ~1K-view breakouts went out around 17:00) | `per_platform.tiktok.hour_utc`, `min_gap_hours` |
| Until 28 Dec, only security and money stories go to TikTok | review 2026-12-14 (2.5-3x the views of policy stories) | `per_platform.tiktok.topics`, `social.topic_words` |
| Every post is logged and read 72 h after posting | review 2026-12-14 | `data/tiktok_tests.csv`, `scripts/tiktok_tracker.py` |

### Tests (one variable at a time; judged at 72 h)

| Test | Dates | Variants | Metric | Adopt when |
|---|---|---|---|---|
| 1. Opening | 16-23 Dec | A current (2) · B presenter speaking from 0:00 (3) · C one bold line over moving footage (3) | average watch time | the variant's median beats A's by 50% (about 8 s vs 4 s) |
| 2. Ending | 22-28 Dec, after test 1 | winning opening + caption question · + question spoken at 0:02 and at the end | comments + shares per 100 views | 1 comment per 100 views |
| 3. Topic and language | 29 Dec-4 Jan | same story EN and AR 3 h apart (3 pairs) + 2 non-security controls | views at 72 h, viewers by country | median within 20% of the security EN baseline |

The samples are small (2-3 posts a variant): a result is directional. Variant B costs about $0.30 a Short (HeyGen face
clip, founder's go-ahead 2026-12-15) and falls back to C when no clip can be made. Test 2 changes the script (a spoken
question), so it is built after test 1 decides the opening.

If no opening lifts watch time, the next test is a 15 s face-to-camera phone clip of the founder. If Arabic stays near
340 views whatever the opening, Arabic is a steady baseline, not a growth lever.

### Covers (plan, 17 Dec; not built)

Finding (founder, 17 Dec): the TikTok profile grid shows near-identical tiles. TikTok uses the first frame as the cover
when none is set (developers.tiktok.com, Direct Post `video_cover_timestamp_ms`), and the Buffer route sends none, so
every tile is the opening title card. The For You feed autoplays (99% of TikTok views), so covers matter mainly on the
profile and in search, where visitors decide to follow (56 followers on 17 Dec). Priority: medium-low, cheap.

1. **Same cover rule as the other platforms:** the 15 Dec footage cover (the Short's own b-roll, company in gold, one
   or two lines) is the TikTok cover too, so the cover no longer depends on the opening under test.
2. **Route, to check live before building:** Buffer's API documents a `thumbnailUrl` on a video asset; its help pages
   say TikTok covers can only be a frame of the video. Try `thumbnailUrl` = `cover_jpg_url` on one post and read the
   tile. If it does not land, use a frame: place the cover as a single frame inside the end card and point TikTok at
   it (own app: `video_cover_timestamp_ms`; Buffer: its frame setting, if the API exposes one). Never as the first
   frame: that is the opening under test.
3. **Open for the founder:** whether the cover also carries the presenter's face and an EN/AR tag, and one accent
   colour per topic (security, money). Recommended, not decided.
4. **Measure:** profile views against new followers in TikTok Studio, the two weeks before and after.

## YouTube

Review 2026-12-15: 68 subscribers, 26 long-form watch hours in 12 months, episodes half gone by 33-37 s, 4 in 10 views
from the US through the Shorts feed. The only platform with a payout, and the pick for paid ads: $150 from
12 to 25 Jan 2027 (founder 2026-12-15: not over the holidays), UAE/KSA/Qatar/Kuwait, judged on cost per subscriber.

Unchanged by the TikTok review. Captions link the latest episode and the channel; the Short's related video is its
own-language episode; the first comment carries the channel's answer and is pinned. YouTube Studio's "viewed vs
swiped away" figure is a free second read on test 1's openings.

## Instagram

Review 2026-12-15 (`docs/research/2026-12-15-channels-review.md`): median 23 views (EN), average play 4 s, 2 follows
in 30 days. The same opening fault as TikTok; no Instagram-only change yet.

Instagram review 2026-12-13 rules stand: place tags over generic ones, topic tags only when the Short names them,
one clip a day, the two languages a day apart.

## Facebook

Review 2026-12-15: median 17 views, average play 3 s, 11 shares, no follows, no earnings. Kept (founder 2026-12-15).
Creator payments join automatically once the criteria are met (content monetisation: 10,000 followers and 150,000
views in 28 days; Stars: 500 followers for 30 days; Subscriptions: 5,000); there is no form.

## LinkedIn

Review 2026-12-15: the strongest channel. 6,394 impressions in 28 days, 21 comments, audience senior and enterprise IT.
Episode posts lead (744 and 684 impressions). Its numbers go in the sponsor media kit; no ads here (organic already
reaches the right people).

## Facebook and LinkedIn (captions)

Unchanged. Captions name and link the episode; LinkedIn keeps its own three tags.
