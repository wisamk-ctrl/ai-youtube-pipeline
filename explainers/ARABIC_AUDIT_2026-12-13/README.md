# Arabic clarity audit of the 19 explainer scripts (2026-12-13)

The founder's "clear before short" rules (2026-12-11, `pipeline/breaking_ar.py`) were written after six Arabic news
Shorts nobody could follow by ear. This audit applies the same rules to the Arabic explainer scripts
(`reviewed/2026-sXeYY-<slug>/script.md`), each checked line by line against its English twin (`…-en/script.md`).

**Nothing in the scripts has changed.** Each file here is a table: where, current line (exact), proposed line,
why, severity. The founder picks; only approved lines are edited, then voiced with phase `voicelisten` and heard
before any render (CLAUDE.md working rules).

## Totals

| Episode | Verdict | must | should |
|---|---|---|---|
| S1.1 GPU/CPU/TPU/NPU | a few fixes | 1 | 14 |
| S1.2 What is an LLM | a few fixes | 1 | 11 |
| S1.3 Training vs inference | needs a pass | 3 | 17 |
| S1.4 Open vs closed models | a few fixes | 1 | 8 |
| S1.5 AI agents | a few fixes | 3 | 25 |
| S1.6 Hallucinations | a few fixes | 1 | 20 |
| S1.7 RAG and fine-tuning | a few fixes | 1 | 12 |
| S2.1 Arabic AI models | a few fixes | 6* | 11 |
| S2.2 UAE AI who's who | a few fixes | 7* | 8 |
| S2.3 Saudi AI build-out | needs a pass | 9* | 9 |
| S2.4 Sovereign AI | a few fixes | 6* | 10 |
| S2.5 Gulf data centres | needs a pass | 17 | 25 |
| S2.6 AI rules in the Gulf | a few fixes | 5 | 25 |
| S2.7 Beyond UAE and Saudi | a few fixes | 2 | 28 |
| S3.1 Questions for AI vendors | needs a pass | 3* | 19 |
| S3.2 What AI really costs | needs a pass | 7* | 11 |
| S3.3 Data residency | a few fixes | 5* | 10 |
| S3.4 Company AI policy | a few fixes | 1* | 12 |
| S3.5 AI and jobs in the Gulf | a few fixes | 5* | 4 |
| **Total** | | **84 (75 real)** | **279** |

\* These counts include one "must" for the host's name «وسام كيشك». **Withdrawn after checking the code:** the voice
text goes through `config/pronunciation.yaml` first («كيشك» → Kishshek), then `config/pronunciation_eleven.yaml`
(Kishshek → «كِشِّك»), so the name is voiced as agreed. Skip those rows (9 in all).

## The worst lines (fix these first)

1. **S1.4, factual distortion:** "as of August 2026" became «لغاية آب 2026» (until August): it tells listeners Mistral
   stopped using the Apache licence. Fix: «بتقول، بآب 2026، إنه…».
2. **S3.1, a line not in the English:** «ومين فينا بيقرأ هالتفاصيل لآخرها؟» adds a judgement. Fix: delete it.
3. **S2.5 L66, the opposite meaning:** «ما بدّه تأخير قليل» (can't stand a little delay) for "does not need low
   latency". Fix: «ما بيفرق معه إذا في تأخير».
4. **S2.5 L473:** «تتضاعف أربع مرات» (doubles four times, 16x) for "quadruples". Fix: «تصير أربع أضعاف».
5. **S1.1 L117:** «غالباً ما بيشتغل» can be heard as "it often works"; the English says it usually won't. Fix:
   «بالعادة ما بيشتغل…».
6. **S2.4 L483:** talent is "the obstacle" (English: the *shortage* of talent), and «التنين» may be voiced "the dragon".
7. **S2.2 L369:** heard as G42's own share in Microsoft (it is Microsoft's stake in G42), and the figure lacks «دولار».
8. **S1.5, the bank quote:** «بينخلقوا وهمّ محكومين» heard as "born convicted" (meant: born governed).
9. **S1.5, TAMM:** a bare «تم» is read as the verb "was done". Fix: «خدمة تمّ».

## Patterns across the series (one rule fixes many lines)

- **«لحد / لغاية» for "by 20xx" or "as of"**: about 30 lines. The founder's rule: these mean "until". Use «قبل» for
  a deadline, «بـ…» for "as of"; keep «لحدّ» only for "up to" an amount.
- **Banned words still present:** «البنا» (S2.1, S2.3 ×2, S2.4, S2.5 ×2, S2.7, S3.2), «تضرّر» (S2.5),
  «عطل/أعطال» (S3.3).
- **«بنت» meaning "built"** is read «بِنت» (girl / daughter of): S1.1, S1.2 ×3, S2.1 ×2, S2.2, S2.4 ×2.
- **«نص» without a vowel** is heard as "text" instead of "half/middle" (S1.7 mostly).
- **Water as «مية»** (S2.5, nine times, next to "119 billion litres"): the style guide says «مي».
- **Names with no "what it is"** the first time: HUMAIN, TechCrunch, AWS, the Atlantic Council, Gulf News, Khaleej
  Times, The National, CNBC, T3 AI, Turkcell, Fast Company, O2 Global Energy and others: add «شركة / جريدة /
  مركز أبحاث…».
- **Words heard as something else:** «تكييف» (air-conditioning), «الانقلاب» (a coup), «المنطقة» (cloud region heard as
  "the Middle East"), «رخصة» (driving licence / cheap), «التطبيق» (enforcement heard as "the app"), «الداخلة».
- **«لازم» as advice in the show's own voice:** S3.4 L157, L205, L270. Use «هل المفروض…» questions.

## Suggested way through (founder's call)

1. Approve the "must" rows (75) as a batch, or episode by episode; say which "should" rows to take.
2. Consider adding the recurring patterns to the writer's prompt and `config/lessons_editorial.md`, so new
   explainers avoid them (as `breaking_ar.py` already does for Shorts).
3. Edited lines only are re-voiced (`voicelisten`), heard, then rendered.

Audited from `main` as of 2026-12-13 05:00 UTC; line numbers refer to that copy.
