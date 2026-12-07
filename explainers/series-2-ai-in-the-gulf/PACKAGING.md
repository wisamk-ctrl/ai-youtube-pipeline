# "AI in the Gulf": packaging proposal (2026-11-30)

**Everything here is a proposal for the founder's review.** It was prepared while he was away. Nothing is published,
scheduled or uploaded. The per-episode values sit in `reviewed/2026-s2e0N-*-en/meta.yaml`. The description is built
by `pipeline/publish/description.py` from these values plus:
- the chapter times from the render
- the sources in `items.json`
- the AI-digital-twin disclosure and "Informational only; not investment or legal advice"

## Titles, thumbnail words, hashtags

Titles re-checked against YouTube search on 2026-12-07: see `explainers/TITLES_2026-12-07.md`.

| # | Title (under 60 characters) | Thumbnail words | Hashtags |
|---|---|---|---|
| 1 | Arabic AI Models Explained: Jais, Falcon, ALLaM, Fanar | HALF A PERCENT | #ArabicAI #UAE #SaudiArabia #Qatar |
| 2 | G42, MGX and MBZUAI Explained: Who Runs AI in the UAE? | WHO RUNS UAE AI? | #UAE #AbuDhabi #AI #G42 |
| 3 | HUMAIN AI Explained: Saudi Arabia's AI Build-Out | 600,000 VS 35,000 | #SaudiArabia #HUMAIN #AI #Vision2030 |
| 4 | What Is Sovereign AI? Why the Gulf Wants Its Own | 270-DAY DEADLINE | #SovereignAI #UAE #SaudiArabia #AI |
| 5 | AI Data Centers Explained: The Gulf's Gigawatt Build-Out | 5 GIGAWATTS | #DataCentres #UAE #SaudiArabia #AI |
| 6 | AI Regulation in the Gulf: UAE, Saudi and Qatar Explained | ONE TOOL, THREE LAWS | #UAE #SaudiArabia #DataProtection #AI |
| 7 | AI in the Middle East: Qatar, Egypt, Türkiye and Beyond | THE OTHER AI BETS | #Qatar #Egypt #Turkiye #AI |

The council's alternative titles:
- **Episode 2:** "G42 Explained: Who Owns It, Who Runs It, What It Builds"
- **Episode 4:** "Sovereign AI Explained: Who Holds the Off-Switch?" Not recommended: the reputation seat flagged "off-switch" framing.
- **Episode 6:** "UAE Data Protection Law Explained: PDPL, DIFC and ADGM"

Thumbnails are text only, with no person's face other than the presenter's and no leader's photo. Making the images
needs HeyGen image credits (2 each), so that waits for the founder's OK.

## Shorts (two or three per episode, 30 to 45 seconds each)

These are the review council's picks. Check each start and end line against the final script, because the scripts
changed after the review.

**Episode 1:**
- The cashier and small coins (why Arabic costs more tokens)
- TII's line that a model can "understand every word of an Emirati sentence while still missing its intended meaning"
- "Almost every maker claims the top spot", up to "check who measured them, and against what"

**Episode 2:**
- Microsoft's $1.5bn investment in G42 and the conditions that came with it
- Stargate UAE: 1 GW inside the 5 GW campus, and OpenAI's "first country to enable ChatGPT nationwide"
- The airline-group map of the UAE's AI system

**Episode 3:**
- 600,000 chips announced against 35,000 approved, then the October 2026 plan for about 27,000 GPUs
- The airline that ordered 600 planes (announced versus delivered capacity)
- Watts of data-centre capacity per person: Saudi Arabia about 12, the UAE and the US about 50 (Alvarez and Marsal)

**Episode 4:**
- Owning the restaurant but not the ovens
- The US approval of up to 35,000 GB300 systems each, "on rigorous security and reporting requirements"
- The July 2026 US rule: approved entities, and G42 and Core42's 270 days

**Episode 5:**
- The home electricity connection in a Gulf summer, ending "That is one 100-megawatt AI site"
- Heat and water: the 18–27 °C range, every UAE data centre above 27 °C, water use rising to over 426 billion litres
- AWS's own statement that data in a single zone could not be restored, and the "is it in a safe place?" question

**Episode 6:**
- Same city, still a visa: data from mainland Dubai into the DIFC is a cross-border transfer
- A law with no fines yet: the PDPL's penalties are left to a Cabinet decision
- Banks must be able to switch AI off: the central bank's AI guidance note

**Episode 7:**
- Jordan publishes how many of its 68 AI projects are done (about 62 per cent)
- Egypt's Karnak and the Karnak Chat pilot
- Türkiye's industrial-scale plan: the gigawatt target and its home-grown models

## Release calendar

Per `series.yaml`: two episodes first, then the other five after 48 hours of viewing data, on Mondays, Wednesdays
and Fridays around the Sunday episode. All times are 17:00 Dubai.

| Date | Episode | Why |
|---|---|---|
| Wed 2 Dec | 2: Who runs AI in the UAE? | follows the Mira episode; scored best with the council |
| Fri 4 Dec | 6: AI rules in the Gulf | the most practical for business viewers |
| Sun 6 Dec | weekly episode | (not part of this series) |
| Mon 7 Dec | 1: Arabic AI models | the broadest search intent |
| Wed 9 Dec | 4: Sovereign AI | frames episodes 3 and 5 |
| Fri 11 Dec | 3: Saudi Arabia's build-out | |
| Mon 14 Dec | 5: Gulf data centres | |
| Wed 16 Dec | 7: Beyond the UAE and Saudi Arabia | the series finale; points to AI Explained |

This calendar works only if the second drafts, the face clips and the final renders are approved in time. The first
two need final renders by about Tuesday 1 December.

## Leader photos

Rulers, royals and ministers appear only from hand-checked photos in `config/photo_pins.yaml`. Anyone without a pin
gets a name-and-role card. The pins verified on 2026-11-30 are listed in that file. Any leader not listed appears
as a name card.
