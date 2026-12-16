# Arabic models blind test, 2026-12-16

The founder judged, blind, which Arabic version of an English line they would put on air. 30 lines from the S2E7
English script (`../lines.json`), the same instructions and style guide (sections 1, 2, 3 and 5) for every writer
(`scripts/arabic_models_test.py`, `.github/workflows/arabic-models.yml`). Letters were shuffled per line (`key.json`).

| Writer | How it ran | Lines it competed on |
|---|---|---|
| Claude (`scripting.model`, the show's writer) | API, one line per call | 30 |
| Jais 3 7B (`IFM/Jais-3-7B-GGUF`, Q4) | llama.cpp on a GitHub CPU runner | 30 |
| Falcon H1 7B (`tiiuae/Falcon-H1-7B-Instruct-GGUF`) | llama.cpp on a GitHub CPU runner | 30 |
| Jais Chat (jaischat.ai, Jais 3, size not stated) | pasted by the founder, 10 lines in one message | 10 (lines 1, 4, 7, 9, 14, 17, 20, 23, 27, 30) |

## Result (28 of 30 lines judged; 4 and 6 left blank)

| Writer | Lines won | Fair count (without 5, 12, 22) |
|---|---|---|
| Claude | 16 | 16 of 25 |
| Jais 3 7B | 8 | 5 of 25 |
| Jais Chat | 4 (of 9 four-way lines; Claude won the other 5) | 4 |
| Falcon H1 7B | 0 | 0 |

Lines 5, 12 and 22 were judged while Claude's answer was blank (5, 12) or cut off (22); Claude's fixed versions went on
the page afterwards, and the founder's picks on them stood. `picks.json` holds every pick with its writer.

## What it means
- Claude stays the writer, and the only one trusted with facts.
- Falcon is out: no line won, and it invented content on some lines.
- Jais wrote the more natural line when Claude carried an English idiom or a formal term («بتكتب شيكات كبيرة» against
  «بتدفع مبالغ كبيرة»; «حقوق الملكية» against «رأس المال») or padded the line («باختصار»، «لحالك»). Both lessons are in
  `config/lessons_editorial.md`.
- Jais Chat nearly tied Claude head to head. Next, if wanted: Jais 2 70B on the founder's machine (needs 64 GB) or all
  30 lines through Jais Chat, and a Jais model as a second-opinion wording reader (never a source of facts: Jais 3
  scores 8.5 on Arabic SimpleQA).
