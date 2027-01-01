# Monetisation playbook: rules for every episode

Source: the founder's "AI This Week — YouTube Monetization Playbook" (four-model research, 2026-11-16),
adopted by the founder on 2026-11-17 for all future episodes. The writer, reviewer and critic read this
file on every run. Where it and an older rule disagree, this file wins, except the channel standards in
CLAUDE.md (facts traced to a source, no invented figures, no investment advice, no third-party clips).

## Length and shape
- English episode 11 to 12 minutes; Arabic 10 to 12. Never pad: the extra minutes are analysis, not more stories.
- Open cold on the week's biggest story, with why it matters inside the first 15 seconds.
- Every story has three beats, in this order: what happened (attributed) → why it matters → the regional
  lens (what it means for the Gulf, the Levant and the wider region: a customer, a regulator, a build-out,
  a cost, a comparison). A story with no honest regional lens says so in one line and moves on.
- The switch from fact to analysis is marked in every deep story (founder 2026-11-23, a colleague's feedback:
  "split facts and news from analysis"): one spoken line that the news ends here and the reading of it starts,
  with a `[Visual: title شو يعني؟]` card ("What it means" in English). The analysis stays next to its story,
  never in one block after all the news: a viewer who leaves midway still takes the "so what" with them, and a
  straight run of news is a "reading of other materials". «رأي وسام» stays the label for the one personal view.
- Where there is an honest one, "why it matters" carries one line for the end user (founder 2026-11-23, viewer
  feedback): what changes for a person using these tools at work. One line inside the beat, not a fourth beat.
- The bottom line (founder 2026-11-23): after the last story and before the sign-off, one closing segment of
  45 to 60 seconds, «خلاصة الأسبوع» / "The bottom line", gathers the week's three conclusions for the industry
  and the region and the questions to watch. No new facts or figures, never what to buy or sell, and it comes
  out of the analysis time, not on top of the episode length.
- The stories and their order come from the week's approved ranking (founder 2026-11-22): about three deep
  stories of 60 to 180 seconds, three quick ones of 30 to 45 seconds, three radar lines with a reason each.
  A deep story ends on what to ask or watch next: a question for a vendor or a team, never what to buy or sell.
  One sentence, the week's thesis, ties the episode together, and the cold open
  hooks on one story; it may end with one sentence on what else is coming.
- At least half of the spoken words are analysis and explanation, not a reading of the source. YouTube
  does not pay for "readings of other materials".
- A clear break between stories (the title card, key change and chime already mark it): YouTube places
  mid-roll ads on natural breaks.

## The presenter is a digital twin
- **Every episode carries one main «رأي وسام» (Wissam's view) segment** (founder 2026-11-23: "a differentiator, and
  people really like it"; first viewer praise on W47). One main view, on the week's biggest or most debated story, 45 to 90
  seconds, after the facts of that story, opened with a [Visual: title رأي وسام] card and a spoken line that says it is
  his view, not news. Use his stance from config/founder_views.md when one fits the story; otherwise draft one in his
  voice (responsibility of the builders, practical regional angle, a fair counterpoint) and mark the section
  «[DRAFT VIEW: founder to confirm]» in the script so the review shows it. No figures or legal claims inside the view
  unless they are sourced.
- **Short views on the other stories too** (founder 2027-01-01: "we should add more (my view on the other topics!) people
  like it"). Besides the main view, two to four short ones, about 15 seconds (30 to 40 words) each, as the last lines of
  their own story: a [Visual: title رأي وسام] card (English: Wissam's view), a first line that opens «برأيي» ("In my
  view"), then one stock shot. Voice over footage, no [Face]. One plain idea a person outside tech can retell, said as
  people here say it, never an English image put into Arabic («ما حدا ماسكه» was sent back). None on a story about a
  government body or regulator itself, unless the view is only about the idea; none where there is nothing real to say.
  Mark each «[DRAFT VIEW: founder to confirm]» too: every view is approved by the founder before voicing. They count
  inside the episode's target length.
- **The view never judges a company or a person from our region** (founder 2026-12-24): no praise and no criticism of a
  named one, in the Gulf, the Levant or the wider region. Global companies and figures may be judged there. When the
  week's biggest story is about a regional company or person, the view speaks about the issue, the practice or the
  question for companies here, not about them. Pride in the region as a whole is fine.
- The twin reports and explains, and it may also give the founder's own view (founder 2026-11-17: "I want to keep
  posting my view through my digital twin since I will not be earning any money from YouTube anyway. We will
  reconsider this later"). A view is always the founder's own words or approved by him, is labelled on screen
  "Wissam's view", and is kept apart from the reported facts. Review this rule before the channel applies for
  monetisation: the playbook's original advice was that the twin never gives a personal view on politics,
  regulation, law, health or money, with `[Wissam on camera: …]` marking a spot for him to record himself.
- Finance stays factual: figures with their source, no stock calls, no price targets, nothing about what
  a viewer should buy, sell or hold. No personal-finance, FIRE or K25x content on this channel.
- Politics and regulation: say what a government or regulator did and who reported it. No verdicts.
- No generated realistic footage of real people or real events, and no invented quotes.
- Titles and thumbnails: no conflict imagery, no baiting with sensitive events.

## Packaging
- Title: the story and why it matters, about 50 to 60 characters, no clickbait (YouTube's own test picks
  the winner on watch time). Give three title options per episode for Test & Compare.
- The packaging check (founder 2026-12-16) tests every title and thumbnail against these rules and the packaging
  lessons, for both editions: `python -m pipeline.publish.packaging_check reviewed/<week>`. Its report is in the
  assemble and publish logs and on the review issue; for now it warns and never holds a publish.
- Sign-off: one short line asking viewers to like the video if it helped, then subscribe and comment
  (founder 2026-11-29: "like", not "Hype", which this line said until then).
  An evergreen series episode says one more line just before it (founder 2026-12-17): that the episode is part of
  its series, by name, and that the series is on the channel. English: "This episode is part of our series,
  AI in the Gulf. You'll find the series on the channel." Arabic: «هاي الحلقة جزء من سلسلة "الذكاء الاصطناعي
  بالخليج". والسلسلة بتلاقوها عالقناة.» Only the last episode of a series to come out (S2 ep 7, S3 ep 5, S1 ep 7)
  says "the whole series" / «وكل السلسلة», because only then is it true (founder 2027-01-01). It also names the series right after the
  welcome (founder 2026-12-21, config/lessons_editorial.md, "Evergreen series").
- The description carries the digital-twin disclosure and "informational only, not financial advice".

## Shorts
- One or two a day (founder 2026-11-24, to grow Shorts views): breaking Shorts as news lands, plus up to seven
  explainer Shorts a week from the approved ranking. Each opens with a new line of its own that is not the
  episode's sentence, and points to the full episode at the end. Raw cuts rank worse.
- The first two seconds decide a swipe (founder 2026-11-24): the voice starts at once, with the opening line laid
  over the picture for 2 s (`post.shorts.hook_mode: overlay`), not on a card before it.
- 20 to 35 seconds (55 to 80 spoken words, 6 to 9 lines). The first line names the best-known company, product or
  person in the story; the regional angle comes after it.
- The last line asks viewers a short question they can answer in the comments, never about money, investing,
  law, tax or health.
- Judge each change on the dashboard: % watched and views in the first two days, per Short.
- Covers (founder 2026-12-01, after a council): every Short gets a cover image in the episode-thumbnail look, in one
  of three styles so the Shorts tab is not one repeated tile. Big number when the Short opens on a number card (the
  figure is read from the script, never written fresh); a drawn object for the rest; the presenter's face only when
  `cover: face` is set in `reviewed/<week>/shorts.yaml`, for one or two Shorts a week. Words stay inside the centre
  square, because profile grids crop to it. `post/short_cover.py`; the cover is made but not yet set on any platform.

## Publishing
- Upload on Saturday as private and scheduled; it goes public on Sunday at 17:00 Gulf time, so the
  ad-suitability review is finished before the first-day viewers arrive (founder 2026-11-24: kept after weighing
  07:00 and 15:00; Sunday daytime stays free to fix anything). A `publish` sent on Sunday after 17:00 goes out
  within minutes, not a week later.
- Never delete and re-upload the same file. Change titles and thumbnails in place.

## Numbers to watch (weekly, from YouTube Studio)
Share of viewers reaching the first mid-roll, average view duration, returning viewers, and watch hours
per month (670 a month is 8,000 a year, the threshold from 1 February 2027).

## Breaking-news Shorts (founder 2026-11-18)
- Viewers called the week-old Shorts "old news". Shorts now go out the day the news breaks; the Sunday episode
  carries the fuller story and the regional lens.
- Flow: the news watch (every two hours) flags a story → a 20–35 s Short is made from the collected articles
  (every claim traced, `reviewed/<date>-brk-<slug>-en/`, with `breaking.yaml`) → sent to the founder → posted to
  YouTube, TikTok and LinkedIn within a couple of hours of his OK.
- It ends with "More on this in Sunday's episode of AI This Week. Follow so you don't miss it."
- The ending (founder 2026-11-30): the presenter is on screen while the closing line is spoken, with his name
  ("Wissam Kishek") and the show's name on the card. It adds no seconds. One spoken ask only, "Follow"; no
  separate like or subscribe line in a Short. His clip is made once per outro recording
  (`assets/brand/shorts_outro*_en.mp4`, `post.shorts.face_outro`); without it the plain card is used.
- Pace (founder 2026-11-23, viewers found the Shorts slow): every Short, breaking or explainer, is spoken faster
  than the episode (`video.voicefirst.tempo_short_en`), in 6 to 9 short lines with a new picture on each, and its
  first line reaches the point in 10 words at most. The episode keeps its calmer pace. The rule lives in
  `pipeline/breaking.py` (`SHAPE`).
- Pace varies (founder 2026-11-24, one quick pace throughout was too fast): the opening line and the closing line
  are spoken at the episode's pace, the middle a little quicker (`tempo_short_en`, `pace_short_ends`).
- The weekly episode's own Shorts are no longer posted days later. Confirmed 2026-11-23: `publish` does not
  queue them, and the two W45 Shorts still waiting were marked skipped.
- Captions that show links (YouTube, LinkedIn, Facebook) end with "Follow us: Instagram · TikTok" (`social.follow`).
  The AI This Week WhatsApp Channel is no longer promoted (founder 2026-11-28); WhatsApp is only the founder's
  own status, shared by hand from the "WhatsApp kit" issue. Instagram and TikTok captions carry no links.
- Explainer Shorts (founder 2026-11-23): when the week's ranking is approved, its "explainer" candidates (seven at
  most since 2026-11-24, one a day) are written fresh as 20–35 s Shorts that explain one idea, with the same line-by-line source checks as a
  breaking Short and no words that date them. They are not cuts of the episode. Same check and `post <id>` reply.
