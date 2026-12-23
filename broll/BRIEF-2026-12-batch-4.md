# B-roll brief, batch 4: the subjects stock searches keep failing on

Draft of 2026-12-21, for the founder to approve, cut or reorder. Nothing here is made yet.
The rules every clip follows are in `broll/README.md` ("Adding a clip"); this brief only says which clips and why.

**Status, 2026-12-21.** The four screen clips (1 to 4) and the four legal-paper clips (5 to 8) were made in code that
day. The founder rejected them: "these look primitive, and I don't like the purple, it looks like AI slop". The
screen clips were withdrawn from the catalogue the same day and the legal ones never merged. `broll3d/README.md`
already said it (2026-12-12: the code-drawn clips are "not realistic enough"): **this batch is to be made in Blender**
(`broll3d/<slug>/scene.py`), real materials and light, no violet wash. The subjects, keys and searches below still
stand; "Origin" under "Per clip" no longer does.

**Status, later that day.** The founder approved the Blender look test of clip 6 ("yes this look great"); its scene
is `broll3d/contract-seal-desk/`. All 73 failed searches were then mapped against the library: clips 7, 9 and 10 are
not needed (`rulebook-lectern`, `regulation-chamber` and `sovereign-data-vault` now list those searches). Still to
make in Blender: 1 to 5 and 8.

**Status, 2026-12-22.** Clip 6 is made: its master is on `broll-v3` and in the catalogue. Clip 4 was tried as
briefed (three monitors of coloured bars) and rejected twice: "it looks ai slop". What passed is a different
picture, `broll3d/code-line-flagged/`: a close, angled look at one monitor whose "code" is glyph-sized marks, one
line marked gold. Coloured pill bars for text and whole-device views are what read as fake; clips 1, 2, 3 and 5
need the same treatment (type you cannot quite resolve, a low close shot, one sharp detail).

**Status, later on 22 December.** `code-line-flagged` has its master. Clip 2 is made as
`broll3d/phone-assistant-chat/`: a low macro across the phone's glass, the chat in thin-stroke marks, the newest
answer edged gold, the black-and-gold pen beside it (the founder: "I like the pen"). Look tests of clips 5 and 8
(the consent form, the passport and identity card) have passed as stills. Still to make: 1 and 3.

Clip 5 is made as `broll3d/consent-form-tablet/` (a low look across a tablet's glass: ticked boxes, the last one
gold, a signature, the pen).

Clip 8 is made as `broll3d/passport-id-chip/` (a plain navy passport booklet with an identity card lying on it, the
card's gold chip sharp). Of the ten briefed clips, 1 and 3 remain (the search field; shopping and delivery).

**Status, 23 December.** Clip 1 is made as `broll3d/search-field-typing/` (a macro of a laptop: a question typed into a
prompt field behind a gold caret). Clip 3 is made as `broll3d/parcel-delivery-phone/` (a kraft parcel, a phone
against it, a gold dot on a route), not as product tiles on a screen. With it the batch is complete: seven clips made in
Blender (1 to 6 and 8), three not needed (7, 9 and 10).

## Why this batch
- Between 12 and 17 December, ten commits replaced stock searches that found nothing: 124 replacements in
  17 episodes, 73 distinct searches. 73 of the 124 became cards (59 title, 8 list, 6 number).
- Those cards feed the card runs: of the time 6 finished edits spent on one unchanged background, 40% came from a
  picture that was planned and did not appear.
- The library answers 24 of the 73 searches on topic and would be picked for 7. It is built around chips, data
  centres and AI ideas; the failures are about screens, papers, rooms and places.

| Group | Distinct failed searches | This batch |
|---|---|---|
| Servers and data centres | 16 | 1 clip (we hold several; each is used once an episode) |
| People at work: offices, meetings, officials | 15 | 1 clip, a room with no people |
| City skylines and places | 12 | none (see "Not in this batch") |
| Screens, code and phone apps | 12 | 4 clips |
| Chips and hardware close-ups | 7 | none: answered by clips we hold (catalogue `also`, 2026-12-21) |
| Legal papers and forms | 6 | 4 clips |
| Security symbols, payments, power | 5 | none |

## What the library's rules mean for these subjects
- **Nothing to read.** A screen shows blocks, bars and shapes, never letters, digits, a logo or a real app's layout.
  A page shows ruled lines and blank fields; a seal is a plain disc.
- **No people.** A room is empty; a hand may enter the frame (a pen, a tap on glass), never a face or a figure.
- **No flag, emblem or real document.** The passport is a plain booklet with a chip mark, no crest, no country.
- Dark violet ground, at least three of the house hues, gold for the one thing that matters; 12 s seamless loop.

## The ten clips

| # | slug | key (what is SEEN) | says | failed searches it answers (catalogue `also`) |
|---|---|---|---|---|
| 1 | `search-field-typing` | glowing search field, blank blocks typed in one by one | A question is put to a system and an answer begins. | search bar typing animation; typing cursor on a glowing blue screen |
| 2 | `phone-assistant-chat` | phone on desk, chat bubbles of blank lines rising | An assistant on a phone answers in turns. | smartphone app AI assistant chat; person talking to voice assistant on smartphone; smartphone notification alert |
| 3 | `phone-basket-courier` | phone screen, product tiles sliding into a basket, courier dot on a route | AI inside everyday shopping and delivery apps. | online shopping on a smartphone; delivery app on a smartphone; online shopping product safety check |
| 4 | `code-monitors-audit` | three monitors of scrolling code bars, one line lit gold | Software is checked line by line; one finding stands out. | lines of code on multiple monitors; audit log code scrolling on a monitor; security vulnerability code highlighted on a screen; log entries scrolling on a monitor |
| 5 | `consent-form-tablet` | tablet form, checkboxes ticking, gold signature stroke | A person agrees to how their data is used. | customer filling in a consent form on a tablet; filling in an online form in a web browser |
| 6 | `contract-seal-desk` | contract pages on desk, pen signing, gold seal pressed | A rule or a deal becomes binding. | lawyer signing a contract; official documents with a stamp; company lawyer writing a formal reply letter |
| 7 | `law-book-lamp` | open law book on desk, pages turning under lamp | What the law itself says, read closely. | legal code book open on a desk; person reading detailed rules in a printed document |
| 8 | `passport-id-chip` | plain passport and identity card on desk, chip glinting | Identity documents and the data they carry. | passport and identity card close-up |
| 9 | `policy-table-empty` | empty round table, folders and tablets, city window at dusk | Officials or a board deciding a policy. | regulators reviewing documents at a long table; officials discussing a draft policy; government cabinet meeting room; city council meeting room |
| 10 | `server-cage-door` | server racks behind glass door, badge reader turning gold | Who may reach the machines: access and custody. | server racks behind a secure glass door; secure server room with locked cabinets; security guard at a data center entrance |

Episodes that would use them first: `2026-s2e06-ai-rules-in-the-gulf` (5, 6, 7, 9), `2026-s2e02-uae-ai-whos-who`
(9, 10), `2026-W50` and weekly episodes (1, 2, 3, 4), `2026-s1e05-ai-agents` (2, 3).

## Per clip, to settle before making
- `avoid` for each (the lines it must not go under). First thoughts: 5 and 6 never under a line about a named
  company's contract; 8 never under a line about one country's passport; 9 never under a line naming a government.
- Origin: 1 to 5 and 8 suit code (`broll/<slug>/clip.html`); 6, 7, 9 and 10 suit Blender (`broll3d/<slug>/scene.py`)
  for depth and real light.
- `policy-table-empty` sits close to the clip we hold, «empty boardroom table, dark blue light»: make it clearly a
  public-body room (round table, folders), or drop it.

## Not in this batch
- **Real cities** (Abu Dhabi, Dubai, Istanbul, Athens; 12 searches). A named skyline cannot be faked and the rules
  bar a real building. These need licensed footage, a photo card, or a Gulf map card.
- **People doing things** (developers at desks, a training room, founders pitching). No faces is a rule; an empty
  room covers the meeting, not the activity.
- **Padlocks, shields, card payments, a substation**: 5 searches, each failed once.

## Done when
- Each clip passes `python scripts/broll_render.py <slug> --preview` and its loop score is under 1.0.
- Each has a catalogue entry with `also` listing the searches above, and `python scripts/broll_catalog.py
  --check-urls` passes.
- `python scripts/stock_diag.py` (or the stock scan) shows the listed searches taking the new clips.
