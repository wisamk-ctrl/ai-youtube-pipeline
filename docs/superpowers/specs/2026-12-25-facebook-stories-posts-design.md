# Facebook Stories and picture posts (2026-12-25)

**Status:** approach chosen by the founder on 2026-12-25 ("Stories and posts"). Built switched off; it goes live after
the founder has seen one test Story and one sample set of slides.

## Why
The Page gets Reels and full episodes automatically, but no Stories and no picture posts. Reach is low (7 followers,
median 17 views, 11 shares in 30 days on 15 Dec), so this must cost almost no attention and be easy to drop.

## Approaches
1. **Stories and posts (chosen).** Stories run by themselves; posts wait for the founder's word.
2. Stories only: the least work, but Stories mostly reach existing followers.
3. Posts only: more shareable, but two approvals a week and no Stories.

## Design
- **Stories.** Within 24 h of a Reel going out on the Page, the same clip goes out as a Story with the AI label. One per
  hourly run. Clips over 60 s are skipped and recorded (Meta's limit). No caption or link: Meta's API lists neither.
- **Posts.** Every Monday an issue "Facebook posts: <week>" shows, in English and Arabic, (a) the week's slides
  (`carousel.json`, the LinkedIn slides) and (b) one picture with one number, or the question if no story has a number.
  The founder replies `facebook slides` or `facebook picture` (add `en` or `ar` for one language). Approved posts go
  out one per 24 h, English first.
- **Facts.** A post with a number that is not in the script is refused, not only flagged. The check reads digits, not
  units, so the founder's look at the samples still counts. An approval covers the words shown: slides changed
  afterwards need a new reply.
- **Never twice.** `data/facebook.json` is pushed to main before each publish, and nothing is sent if that fails. A
  failure at or after the publish call is `unconfirmed`
  and never sent again; an earlier failure is retried, three times at most.
- **Kept apart.** Own workflow (`facebook.yml`) and record, so a fault cannot touch the Reels queue.
- **Switches.** `social.facebook_stories` and `social.facebook_posts` in `config/settings.yaml`, both `false`. A
  manual run (`story` with an id, `draft` with a week) works while they are off; approved posts wait for the switch.

## Limits known from Meta's pages (read 2026-12-25)
- Stories: 3-60 s, 9:16. "Can not have been used in a previously published post": each Story is a fresh upload of the
  file; only a real test shows whether Meta accepts it.
- Photos: up to 10 MB, no AI-label field. The last slide carries the AI-twin note.

## Not in scope
Instagram Stories, paid boosts, changes to Reels, comment replies.

## Review after four weeks
Compare Story views, shares and new followers with the 15 Dec figures; switch off what does not earn its place.

## Build order (tests first in each)
1. `FacebookPage.post_story`, `post_photos` (`pipeline/publish/social.py`).
2. `pipeline/publish/facebook_posts.py`: what is due, approval parsing, captions, the picture, the record.
3. `scripts/facebook.py`, `.github/workflows/facebook.yml`, settings, health limit, `.gitattributes`, docs.
