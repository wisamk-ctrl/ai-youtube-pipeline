# Channel strategy: what is built, what is switched off, what waits for the founder

Written 2026-12-11 on branch `channel-strategy`, from the per-channel strategy document of 2026-12-06 (tabs
"Channel strategy", "Second opinions" and the nine channel playbooks). Merging this branch changes nothing that is
posted: every item that touches a public post is behind a switch in `config/settings.yaml` that ships off.

The strategy was written on 6 December. Much of it was built in the week after, so its "Today" lines are out of
date: LinkedIn already gets native video, a PDF carousel and a newsletter draft; Facebook and Instagram get Reels;
TikTok posts public through Buffer; every platform label is requested. The tables below say where each item lives.

## What this branch adds

| Item | Where | Switch (default) | To turn on |
|---|---|---|---|
| Link-free Short captions per platform: the episode is named, not linked | `pipeline/publish/social.py` `caption` | `social.link_free: []` | `link_free: [facebook, linkedin]`. Applies to clips queued afterwards |
| A fixed "send this on" line on Instagram captions | `pipeline/publish/social.py` `caption` | `social.send_prompt: {en: "", ar: ""}` | Write the line per language (Arabic in Modern Standard Arabic). `social.send_prompt_platforms` widens it past Instagram |
| The episode's first comment lists its sources | `pipeline/publish/playlists.py` `description_sources`, `first_comment_text`; `scripts/release.py` | `publish.first_comment.sources: 0` | Set the number of sources, e.g. `3`. They are read from the published description, never written fresh. Pin the comment in Studio |
| Studio-only steps on the hourly kit issue (pin, end screen, card, Test & Compare, translations; a Short's related video) | `scripts/channel.py` `studio_steps`, `kit_body` | `publish.studio_checklist: false` | `true`. The issue keeps its "WhatsApp kit" title |
| Keyword list: notes when the title is over 60 characters or its searched term starts after character 40 | `pipeline/publish/keywords.py` `title_notes` | none: a note on the Review issue | Runs with the keyword list |
| Keyword list: notes on the written LinkedIn and Facebook post (opens by announcing an episode, more than 3 hashtags; in Arabic, a line that opens in Latin letters, a link beside Arabic words, Latin hashtags) | `pipeline/publish/announce.py` `text_notes`; `keywords.py` `post_notes` | none: a note on the Review issue | Shows once `linkedin_post_en` / `linkedin_post_ar` is in `reviewed/<week>/meta.yaml`; re-run the `keywords` workflow after adding it |
| Monday report: viewers still watching at 0:30 per recent episode, and subscribers per 1,000 views over 7 days | `pipeline/publish/dashboard.py` `watching_at`, `kpi_lines`; `scripts/channel.py` `report` | none: two lines in "Weekly numbers" | Runs with the Monday report. Under 100 views in 7 days it says so and gives no rate |

Tests: `tests/test_social.py`, `test_playlists.py`, `test_facebook.py`, `test_keywords.py`, `test_announce.py`,
`test_dashboard.py`. `test_the_channel_strategy_switches_ship_off` fails if a switch is committed on.

## Classification

- **a** already in the pipeline (file named)
- **b** built on this branch, or buildable later (said which)
- **c** needs the founder: an account setting, a decision or a habit
- **d** not worth building, with the reason

### 1. YouTube English

| Recommendation | Class | Where, or why |
|---|---|---|
| Pull 3 to 5 outlier videos from AI-news channels each week | b, later | Not built. `scripts/thumb_survey.py` already fetches the tracked channels' latest thumbnails and titles; an outlier column needs each channel's median views and a founder-approved channel list |
| Three title and thumbnail options before writing | a | `title_options` in `pipeline/scripting/translate.py` (`titles.md`); thumbnail A and B in `pipeline/post/packaging.py` |
| Retitle the explainers after real searches | a | `explainers/TITLES_2026-12-07.md` |
| Description: first two lines answer the query, then chapters | a, partly | `pipeline/publish/description.py` opens on the cold-open hook, then chapters, sources, disclosure, hashtags. A lead written as the answer to a search is a writer-prompt proposal (below) |
| Cold open on the biggest story and its Gulf stake in 15 s | a | `config/monetisation_playbook.md`, Length and shape |
| Test & Compare on every upload, winners logged | c | Studio only. On the checklist (`publish.studio_checklist`) |
| Series playlist and topic playlists | a | `publish.playlists`, `pipeline/publish/playlists.py` |
| One playlist per explainer cluster | c | A new public playlist: add an entry under `publish.playlists` when the founder names it |
| End screen and a spoken line to one explainer | c | End screen is Studio only (checklist). The spoken line is a writer-prompt proposal |
| Community posts 2 to 3 a week | a, partly | The Thursday poll kit: `pipeline/publish/community.py`, workflow `community-poll`. YouTube gives apps no Community posting, so the Sunday post and the number card are by hand |
| Premieres once 50 subscribers have notifications on | c | A Studio setting and the founder in chat |
| Apply to the Partner Program at 500 subscribers | c | Progress is tracked: `dashboard.monetisation_rows`, `monetisation.csv` |
| Sources card in every episode | a | Source cards are part of the look: `config/visual_standard.md` |
| Sources in the pinned comment | b, built | `publish.first_comment.sources`; the pin itself is by hand |
| Keyword sheet into title options | a + b, built | `pipeline/publish/keywords.py`; `title_notes` added |
| Checklist issue for end screens, cards, Test & Compare | b, built | `publish.studio_checklist` |
| KPI: 30-second retention | b, built | `dashboard.kpi_lines` |
| KPI: subscribers per 1,000 views | b, built | `dashboard.kpi_lines` |
| KPI: average view duration, CTR | a | `scripts/channel.py` report; `pipeline/publish/growth.py` (impressions, CTR per video) |
| KPI: CTR on browse vs search, returning viewers | c | Read in Studio. Not confirmed that the reporting API splits CTR by traffic source or gives returning viewers |

### 2. YouTube Arabic

| Recommendation | Class | Where, or why |
|---|---|---|
| One channel for 4 more weeks, then decide | c | The data is collected: `data/dashboard/countries.csv` |
| Translated title and description both ways | a | `description.localizations`, `publish.localizations` |
| Arabic titles checked against search, spelling variants | a, partly | `keywords.py` checks Arabic terms and «الذكاء الاصطناعي» against «ذكاء اصطناعي». A brand name in Latin letters against its Arabic spelling is not compared yet: a small later addition to `report` |
| Titles in searchable Modern Standard Arabic | c | A decision: see Conflicts |
| Right-to-left thumbnails (upper right, Western digits, heavy type) | not touched | The thumbnail renderer is in `pipeline/post/`, outside this branch's scope. Proposal only |
| Keep Sunday 18:00, test 20:00 to 21:00 | c | A slot decision |
| Ramadan 2027 series, collaborations, host persona | c | Editorial and outreach |
| Three Arabic title options and thumbnail B | proposal | Title options are written for the English edition only (`translate.py`); the Arabic writer prompt would need the same field |
| An Arabic bio | c | The code reads `publish.host_bio` for the Arabic description (`description.build_description`); the setting is empty. The founder supplies the text |
| KPI: viewer country split | a | `countries.csv` |
| KPI: returning-viewer overlap with English | c | Studio only |

### 3. YouTube Shorts

| Recommendation | Class | Where, or why |
|---|---|---|
| Turn on `publish.shorts.enabled`, 2 to 4 a week per language | c | Conflicts with a founder decision: see Conflicts. Breaking Shorts already post in both languages (`pipeline/breaking.py`, `pipeline/breaking_ar.py`) |
| Frame 1 is the claim, no sting or greeting | a | `post.shorts.hook_mode: overlay` |
| 20 to 45 s, ending loops back to the hook | c | Conflicts with the playbook's 20 to 35 s and the presenter's closing line |
| Burned-in captions, English and Modern Standard Arabic | a | `pipeline/breaking_ar.py`, `scripts/msa_captions.py` |
| Related-video link on every Short | c | Studio only, as far as known. On the checklist |
| Title: entity and event first, `#Shorts` plus 2 to 3 tags | a | `social.youtube_poster`, `social.hashtag_limits` |
| Own music only; a fresh hook, never a plain trim | a | `CLAUDE.md`; `config/monetisation_playbook.md`, Shorts |
| Per-story clips in Arabic | a | `breaking.arabic_twin` |
| Viewed vs swiped away in the Monday report | c | Read in Studio. Not confirmed that the Analytics API returns it |
| KPI: engaged views | b, later | Not built: the metric name in the Analytics API is not confirmed |
| KPI: subscribers per Short | a | `youtube_videos.csv`, `subscribers_gained` |
| KPI: clicks to the long video | c | Studio only |

### 4. LinkedIn English

| Recommendation | Class | Where, or why |
|---|---|---|
| Profile: Follow as the main button, headline, Featured, bio line | c | Account settings |
| Posts written as the founder, not the twin | c | The founder's own words; the episode post is already his text in `meta.yaml` |
| Native vertical clip, no link | a + b, built | Native video: `social.LinkedIn.post_video`. No link: `social.link_free` |
| PDF carousel | a | `pipeline/publish/carousel.py`, workflow `carousel` |
| Newsletter edition carrying the link | a | `pipeline/publish/newsletter.py` writes the issue to paste; LinkedIn has no newsletter API |
| Opinion post or poll on Thursday | c | The founder writes it |
| Monday to Thursday, 08:00 to 10:00 Gulf | c | Shorts post Monday, Wednesday, Friday at 19:00 Gulf (`social.days`, `social.hour_utc`); the episode post follows the release. Changing either is a slot decision |
| Hook in the first 140 characters | b, built | `announce.text_notes` |
| 0 to 3 hashtags | a + b, built | `social.hashtag_limits`; `text_notes` counts them in the written post |
| Tag only people and companies in the story | d | A LinkedIn mention needs each member's or company's id; by hand it takes seconds |
| Replies after each post, comments on leaders' posts | c | A habit |
| Lead-capture line in the newsletter | c | The founder's wording, then one line in the newsletter prompt (proposal) |
| Four different post texts drafted each week | proposal | A new writer prompt |
| KPIs | c | LinkedIn gives a personal profile no analytics through an app (`dashboard.BY_HAND`); views are read by hand into `reach.csv` |

### 5. LinkedIn Arabic

| Recommendation | Class | Where, or why |
|---|---|---|
| Separate Arabic posts | a | `announce.post_key`: the Arabic edition has its own all-Arabic post |
| Register: light Modern Standard Arabic | a | Founder 2026-12-08, `docs/SOCIAL.md` |
| Native Arabic clip with burned-in captions | a | Arabic breaking Shorts go to the same platforms |
| Sunday to Thursday mornings | c | A slot decision |
| A Saudi and Vision 2030 angle on every story | c | See Conflicts |
| Right-to-left check | b, built | `announce.text_notes` (a line that opens in Latin letters, a link beside Arabic words, Latin hashtags). The phone preview stays by hand |
| Arabic PDF carousel, right to left | a | `carousel.py` |
| Arabic newsletter, a show Page | c | Later decisions |

### 6. TikTok

| Recommendation | Class | Where, or why |
|---|---|---|
| Post public through Buffer, or pass the audit | a | `social.tiktok_via: buffer`; our own app is in review |
| AI-generated label on every clip | a | `is_aigc` on the direct route; the label is on through Buffer (`docs/SOCIAL.md`) |
| Keep the C2PA metadata | d | The pipeline writes none, so there is nothing to keep |
| Shared clips, own caption | a | One caption per platform: `social.caption` |
| Topic spoken first, on screen and in the caption | a, partly | The first line names the company (playbook, Shorts); the caption carries the title and the week's tags |
| One language per video, one account | a | Arabic posts carry Arabic tags only; the account question is the founder's |
| 19:00 Gulf | a | `social.hour_utc: 15` |
| Weekly photo-carousel recap | b, later | Not built: a new kind of post that needs the founder's go and one watched test |
| Fixed title card, same weekly time | a | The theme and the slots |
| KPIs: completion, shares, profile visits | c | Read in TikTok Studio. Followers are collected (`growth.tiktok_followers`) |

### 7. Instagram

| Recommendation | Class | Where, or why |
|---|---|---|
| AI label on every Reel | a, not proven | `is_ai_generated` is sent on both routes, but the label did not show in the app on 11 December through Composio. See the checklist |
| AI-generated profile label, "AI digital twin" in the bio | c | Account settings; the profile tag already shows |
| Native files, no watermark | a | The clips are our own renders |
| A closing "send this" line | b, built | `social.send_prompt`, in the caption only. A spoken line is a conflict: see Conflicts |
| 3-second hook, burned-in captions | a | `post.shorts.hook_mode`; captions as above |
| Weekly recap carousel, 4:5 | b, later | The pages are already 1080 by 1350 (`carousel.SIZE`). Missing: an image export and a carousel post through the relay, with one watched test |
| Trial Reels | b, later | Looked at and written up in `docs/SOCIAL.md`; not built |
| Collab posts, Stories | c | Outreach and the app |
| At most 5 hashtags | a | `social.hashtag_limits` |
| KPIs: sends per reach, saves, non-follower reach | c | Needs our own Instagram token for insights. Views and likes are collected (`posts.csv`) |

### 8. Facebook

| Recommendation | Class | Where, or why |
|---|---|---|
| Page token, Reels API | a + c | `social.FacebookPage.post_reel`; Reels go through Composio until the Page token exists |
| Full episode as native video | a + c | Code is there; it needs the Page token. Without it the episode is a link post |
| Links only in the first comment | b, partly built | `social.link_free: [facebook]` takes the link out of Short captions. Posting the link as a comment is not built: an untested call on the relay |
| "AI info" on every video | a | `is_ai_generated` on Page Reels |
| AI label on the Page | c | A Page setting |
| Stories that matter in Egypt and Jordan | c | Editorial |
| Groups, never automated | c | Nothing is built, as the playbook asks |
| Test Meta's Arabic dubbing | c | See Conflicts |
| KPIs | a, partly | Views and likes in `posts.csv`; followers in `followers.csv`; followers by country by hand |

### 9. WhatsApp, email, X and others

| Recommendation | Class | Where, or why |
|---|---|---|
| WhatsApp Channel in two languages | not built | Founder decision: the Channel is not active. Nothing was built for it |
| Email list | c | Provider and whether it mirrors the LinkedIn newsletter. The issue text already exists (`newsletter.py`) |
| X threads | d, for now | Posting needs a paid API tier; the strategy itself holds it to phase 3 |
| Snapchat and Telegram | d | The strategy parks them |
| Guest spots, newsletter swaps, press, speaking | c | Outreach from the founder's own accounts |
| Audio podcast feed | b, later | Phase 3 in the strategy; not small |

## Conflicts with founder decisions or platform rules

1. **WhatsApp Channel in phase 1.** The founder stopped promoting the Channel on 2026-11-28 and it is not active.
2. **"Turn on `publish.shorts.enabled`".** The founder stopped the weekly episode's own Shorts on 2026-11-18 and
   2026-11-23 (viewers called them old news), and cut to fewer, better Shorts on 2026-12-08.
3. **Shorts of 20 to 45 s that loop back to the hook.** The playbook says 20 to 35 s, and the Short ends on the
   presenter's closing line with one spoken ask, "Follow" (founder 2026-11-30).
4. **A spoken "send this to someone" line on Reels.** Same rule: one spoken ask. Built as a caption line only.
5. **Arabic titles in Modern Standard Arabic.** `CLAUDE.md` says colloquial, never formal. The founder moved
   captions (2026-12-06) and written LinkedIn and Facebook text (2026-12-08) to Modern Standard Arabic; titles
   were not named in either decision.
6. **"Replace the current LinkedIn auto-post".** All channels keep posting. `social.link_free` only changes the
   caption of what already posts.
7. **"No greeting before the payoff".** The founder asked to be introduced on every video (2026-11-20,
   `publish.host_intro_*`).
8. **"A Saudi and Vision 2030 angle on every story".** The playbook asks for an honest regional lens and says a
   story without one says so in a line. A forced angle risks an unsourced claim.
9. **Meta's Arabic dubbing.** The strategy's own main tab says no unreviewed auto-dubbing; and the Arabic voice is
   the founder's trained Ammani voice.
10. **Instagram's label rule.** Since 2 December 2026 unlabelled realistic AI content is not recommended. Our Reels
    request the label, but it did not show on 11 December. Until it does, the account is exposed.
11. **A paid boost** (Second opinions). Not a playbook item and nothing was built; it is the founder's call.
12. **Explainer Shorts.** Dropped by the founder, yet `explainer.enabled` is still `true` in `config/settings.yaml`.
    Left as found, since it is outside this work.

## Proposals for the writer, reviewer and critic prompts (not committed)

- A description lead written as the answer to the search the title targets, in the first two lines, in place of
  the cold-open hook.
- One spoken line near the end of each episode pointing to one named explainer.
- Three Arabic title options, like the English `title_options`.
- A Short's title with the company and the event inside its first 40 characters.
- Four LinkedIn post drafts a week from the approved script, each on a different point, for the founder to edit.
- One lead-capture line in the newsletter issue, in the founder's wording.

## Checklist for the founder

- [ ] Instagram: open the newest Reel in the app and look for "AI info". If it is missing, finish the Meta app and
      save `INSTAGRAM_TOKEN`, so the direct route can prove the label
- [ ] Facebook: create the Meta app and save `FACEBOOK_PAGE_ID` and `FACEBOOK_PAGE_TOKEN` (native episode video)
- [ ] Bios: "AI digital twin" on Instagram, TikTok, Facebook and LinkedIn; self-label the Facebook Page
- [ ] LinkedIn profile: Follow as the main button, the headline, Featured
- [ ] Decide which switches to turn on: `social.link_free`, `social.send_prompt` (and its two lines),
      `publish.first_comment.sources`, `publish.studio_checklist`
- [ ] Write the Arabic host bio for `publish.host_bio`
- [ ] Decide: Arabic titles in Modern Standard Arabic or colloquial
- [ ] Decide: weekly-episode Shorts on or off; Short length; the Arabic slot test; LinkedIn posting days
- [ ] Decide: an "AI explained" playlist per explainer series
- [ ] Decide: `explainer.enabled`, now that explainer Shorts are dropped
- [ ] Each week in Studio: pin the first comment, end screen, card, Test & Compare, a Short's related video
- [ ] Each week by hand: the Community post, replies on LinkedIn, the numbers Studio alone shows
- [ ] Later: email provider, the one-channel question, Premieres, collaborations, the Ramadan series

## Not verified

- No live run: nothing was posted, no workflow was dispatched and no paid service was called. The new caption
  lines, the comment text, the kit section and the report lines are covered by unit tests only.
- That YouTube's API cannot set a Short's related video, pin a comment, or return "viewed vs swiped away",
  returning viewers or CTR by traffic source. These rest on the repository's own notes and general knowledge.
- Where the Arabic edition's 18:00 slot is set: `publish.publish_hour_utc` holds one hour, 17:00 Gulf.
- The figures in the strategy document were not re-checked; its own "unconfirmed" marks stand.
