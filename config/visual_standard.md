# Visual standard — «أسبوع الذكاء الاصطناعي»

Founder decision, 2026-10-25, tightened 2026-10-26 ("less of my face, more animation about
tech, AI and computers"): the channel looks like a premium YouTube explainer, not a talking head. The presenter's face earns trust in short appearances; pictures carry the story.
This file is the single source of truth. The director pass reads it on every run and the
shot-list check enforces its numbers. Change it here only.

## Screen time (minimal-face mode — founder, 2026-11-07)
- **The face is on screen only at the open and at the sign-off** (`visuals.face_mode: minimal`,
  up to `face_keep_seconds`, 8 s, at each end). Lip sync is visible on a full-frame face, so the
  face is kept to where it earns trust: the greeting and the goodbye. Everywhere else a visual is
  on screen with the presenter's voice over it.
- The old 10–20 % face share (`visuals.face_share`) applies only when `face_mode` is `normal`.
- **No single visual shot longer than 12 seconds**: a long passage gets several visuals in a row.
- **No card holds still longer than 5 seconds** (`visuals.max_card_seconds`): a longer source, number
  or title shot shows the card for 5 s, then continues with a house tech animation.
- **Cuts are hard, except at a `[Section]` boundary**: there a short dissolve (`visuals.dissolve_frames`,
  12 frames). The picture keeps its exact length; the voice is never touched.
- **Corner circle is OFF** (founder, 2026-11-07: it looked wrong). `visuals.corner.enabled: false`
  renders every `[Corner: …]` as a full-screen visual with the voice over it. The markers stay in
  the scripts so a better presence layout can be switched on later without redirecting.

## When the face is on screen (full frame)
- The cold open's first sentence, and the greeting.
- The sign-off.
- Nowhere else: a `[Face]` marker mid-episode becomes a visual from the house stock queries.

## The presenter's presence elsewhere
- The voice carries the presence. The first sentence of each story and every «ليش بيهمّنا؟» answer
  are the presenter's voice over a visual (the `[Corner: …]` markers, rendered full-screen).

## Sound and the sting
- The intro sting (`assets/intro_sting.mp4`, our own code-rendered sting) plays after the cold open.
- A music bed we synthesise ourselves (never licensed third-party music) sits ~24 dB under the voice
  and ducks under it; a soft synthesised whoosh marks each section cut. The master is −14 LUFS.

## Captions and lower-thirds
- Captions: bottom-centre, ~54 px at 1080p, in a translucent navy box; Latin runs are kept intact.
- Lower-thirds sit at 28 % from the bottom, clear of two-line captions.

## When a visual is on screen
- **Tech, AI and computer animation is the house look.** Abstract and animated: neural
  networks, glowing data streams, circuit boards, code on screens, servers and data centres,
  digital globes and network maps, chips under light. Prefer animation over live footage.
- **Every story shows its source** at least once: a clean news-clipping card with the
  publisher, the headline and the date. It is the on-screen attribution; never skip it.
- **Every important figure gets a number card**: the figure counting up, an Arabic label.
- **A concept or a chapter gets a title card**: a short Arabic phrase, large and calm.
- **No more than two cards in a row** (founder 2026-12-20; `visuals.max_cards_in_a_row`): source, number, title and
  list cards sit on one plate, so three in a row read as one long card. After two, the next shot is a picture: one
  of our library clips by its key, a stock search, a photo or a chart. A concept that has a library clip takes the
  clip, not a title card.
- **A tangle of dates or of who-owns-whom gets a chart** (founder 2026-11-30): a timeline or a relationship map,
  drawn from the week's `reviewed/<week>/charts.yaml`, only where the narration is about what the chart shows. It
  builds in (axis then events; boxes then labelled lines) and stays 6–10 s so it can be read; at most once each.
- **Several things named in one line get one list card** (founder 2026-12-15): `[Visual: list <title> | item | …]`,
  2–6 short items numbered in the order they are said, building in one by one, held 6–10 s like a chart; e.g. the six
  layers, the four reasons, the three takeaways.
- **Several Gulf places named in one line get one Gulf map card** (founder 2026-12-15):
  `[Visual: gulfmap <title> | place | …]`, 2–8 places in the order they are said. An outline of the Arabian Peninsula
  and the Gulf coast in the theme's colours; each place lights up in turn as a pulsing dot with its name (as written,
  in the episode's language), held 6–10 s like a chart. The map zooms to the northern emirates, the UAE, the Gulf or
  the whole peninsula, whichever holds every place. `A → B` draws a link that draws in (a cable, a deal, a
  connection); a place beyond the map (Italy, the US) is an arrow at the edge with its name, never plotted. A name
  the map does not know is listed beside it. E.g. Khazna's sites in Abu Dhabi, Dubai and Ajman; the GCC grid; cloud
  regions in Saudi Arabia, Qatar, the UAE, Bahrain and Oman. (`[Visual: map <id>]` is the charts.yaml relationship map.)
- **Cards animate**: a ~1 s intro (the card lifts in, the key line's gold highlight sweeps from the
  right, the source line appears; a number counts up), then a slow push-in that drifts sideways.
  Never a frozen still.
- **Stock search terms** are English, concrete and visual, and lean to animation:
  "neural network animation", "digital data flow", "circuit board macro", "code on screen".

## Digital, then real (founder 2026-11-20)
- **Alternate digital and real.** Digital: tech animation, generated clips, cards. Real: a photo of the person or
  company the story is about. No more than two digital shots in a row without a real one where the story names a
  person or company, and never the same stock search twice in one episode (the shot list flags both).
- **Real photos** (`[Visual: photo <subject>]`): the person, building or product the narration names at that
  moment, e.g. `Dario Amodei`, `Satya Nadella`, `NVIDIA headquarters`. Taken only from Wikimedia Commons under a
  licence that allows reuse with credit (CC0, public domain, CC BY, CC BY-SA); the author and licence go into the
  description. No such photo → the subject's name as a title card. Never news-agency or press-kit photos (their
  rights are unknown), never a lookalike from stock.
  **Shorts too** (founder 2026-11-27): breaking and explainer Shorts show the person or head office a line
  names the same way; the photo's author and licence go into each Short's caption on every platform.
- **Generated clips** (`[Visual: generated <scene>]`): concept scenes we generate (HeyGen video, Higgsfield models)
  in the house look, e.g. `glowing server hall at night, slow dolly`. Never a real person's face, a logo, a real
  event or readable text. The Review issue lists them to make; until a clip is listed in
  reviewed/<week>/visuals.yaml the shot uses stock footage for the same words.

## Never
- Clips from other companies' keynotes, other YouTube channels, films or TV: copyright risk.
- Stock shots that pretend to show a specific real person, product or event (a real person is a licensed
  `photo` shot, or not shown).
- A generated image or clip of a real person: a likeness we made is a deepfake, whatever the intent.
- Stock that shows figures: charts, graphs, dashboards, tickers, trading screens. Their numbers are
  nobody's, and the viewer cannot tell them from ours. A figure on screen is always our own number
  card, traced to a source (founder rule 2026-11-15; `NO_FIGURES` in the stock filter enforces it).
- Logos animated or altered; text-heavy visuals the viewer cannot read in two seconds.
- A visual that contradicts or adds to what the narration says.

## Shot markers (written by the director pass, never spoken)
- `[Face]` — full-frame presenter from this sentence on.
- `[Visual: source <item id>]` — the news-clipping card for that source item.
- `[Visual: number <figure> | <Arabic label>]` — e.g. `[Visual: number 80% | من الأسئلة بتنحلّ بدون مهندس]`.
- `[Visual: title <short Arabic phrase>]` — e.g. `[Visual: title نافذة السياق]`.
- `[Visual: stock <English search terms>]` — e.g. `[Visual: stock server racks in a data centre, blue light]`.
- `[Visual: photo <subject>]` — e.g. `[Visual: photo Dario Amodei]` (licensed Wikimedia Commons photo).
- `[Visual: generated <English scene>]` — e.g. `[Visual: generated glowing server hall at night, slow dolly]`.
- `[Visual: timeline <id>]` / `[Visual: map <id>]` — a chart from `reviewed/<week>/charts.yaml`, e.g.
  `[Visual: map g42-family]`; only ids that file holds (schema in `pipeline/post/charts.py`).
- `[Visual: list <title> | <item> | <item>]` — several things on one card, e.g.
  `[Visual: list ست طبقات | الشرايح | مراكز البيانات | الكلاود | الموديلات | البيانات | الناس]`.
- `[Visual: gulfmap <title> | <place> | <place>]` — Gulf places lighting up on a map, e.g.
  `[Visual: gulfmap مواقع خزنة | أبوظبي | دبي | عجمان]`, `[Visual: gulfmap Khazna | Abu Dhabi → Italy | Dubai]`.
- `[Visual: illustration <English description>]` — the idea the line explains, made by Recraft as a miniature
  architectural model in carved limestone, brushed brass and dark walnut, photographed in soft daylight (founder
  2026-12-18; look chosen 2026-12-20 over violet-and-gold drawings, which read as generic AI art), e.g.
  `[Visual: illustration a row of small server cabinets where one stands open with its lights off]`. No real person,
  company, logo, flag, landmark or written word; never a figure (a number card shows those). For ideas footage
  cannot film; 3 to 8 an episode, never two in a row. Describe a physical mechanism for a process, and write
  "glass sphere" or "sealed box", not "capsule", which comes out as a medicine pill (free test 2026-12-21).
- `[Corner: <same forms as Visual>]` — that visual with the presenter in the corner circle (full-screen while the circle is off).
Each marker sits on its own line directly before the sentence where the shot starts. A shot
lasts until the next shot marker.

## Fallbacks (the episode never fails for want of a picture)
- Stock footage comes from Pixabay (Pexels if configured), then Wikimedia Commons video (founder 2026-12-15: real,
  freely licensed footage, above all of Gulf places; reusable licences only, credited by author and licence like a
  Commons photo, and only where the file names the place asked for). A hit must share a tag with
  the query and carry no off-brand subject (people, food, animals, nature, fantasy) the query did not
  ask for; among relevant hits the most relevant wins, animation first on a tie. No key, or no result: the shot becomes a generated tech animation
  (a moving network of nodes in the brand colours, no text), never a face shot.
- An asset that fails to render: the shot becomes a face shot.
- A source id that is not in the week's items: the shot becomes a title card with the
  section title.
- A chart id that is not in charts.yaml (or a charts.yaml that fails its check): the shot becomes a house
  animation, and the shot list says why.
- An illustration that cannot be made (no `RECRAFT_API_TOKEN`, a refusal, past the episode's cap of
  `visuals.illustrations.max_per_episode`): a house animation, and the shot list says why. A drawing is bought
  once and cached, so a re-render or the 4K final reuses it.
- Stock credits (photographer and link) are saved with the episode for the description.

## Every visual relates to what is said (founder 2026-12-01)
Each clip, animation, photo or generated shot connects to the sentence under it. Nothing decorative or off-topic
(SEO or ranking graphics, calendars, celebrations, cartoons). An analogy is not filmed literally unless the founder
chose the shot (UAE airline comparison: Etihad aircraft for Abu Dhabi, Emirates for Dubai). No on-topic footage:
use a card or chart, never filler.

## Searches that return a clip (W51 draft x10, 2026-12-14)
- **Our library first.** For a Gulf place, a recurring theme or a key moment, name one of our library clips by its
  exact key (`config/clip_library.yaml`). Such a clip makes no search and always lands.
- **No place name in a stock search** unless the line is about that place. A search naming «Gulf», «Dubai»,
  «Abu Dhabi» or «Riyadh» keeps only clips tagged with that place, and most such searches came back empty, as did
  «Gulf office», «Gulf financial district» and «Abu Dhabi skyline». Search the subject («team meeting in an office»)
  and let the line carry the place.
- **No banned word in a stock search.** The NEVER list includes «rocket», «launch», «orbit», «satellite», «space»,
  «microphone», «lamp», «lantern», «smoke» and «fire». A search using one can never return a clip; the shot gate now
  refuses it before rendering.
- **A line longer than about 9 seconds gets two shot markers**, each with its own on-topic picture. A long shot is
  cut in two, and the second part needs a picture of its own.
- **People's photos are pinned before the draft** (`config/photo_pins.yaml`). A group photo is fine for a
  well-known figure the audience recognises, such as Brad Smith or Dario Amodei (founder 2026-12-16).
