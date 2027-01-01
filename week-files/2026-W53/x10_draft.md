## x10 review · draft · `2026-W53`

**16 to fix now**, 0 pipeline changes.

### Fix list (ranked)
1. **fix now** · sound · minor: The music bed sits only 11 dB under the voice (aim about 24 dB): it competes with the words. → Lower post.audio.music_db or check the ducking.
2. **fix now** · words · minor · 0:00: «الافتتاحية» drags: 101 words a minute against the episode's 128 (38 s). → Look for long pauses, a slow chunk or a section that says one thing twice; cut there.
3. **fix now** · picture · minor · 0:10: One background for about 10 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
4. **fix now** · picture · minor · 0:55: One background for about 18 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
5. **fix now** · picture · minor · 2:17: One background for about 12 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
6. **fix now** · picture · minor · 3:10: One background for about 12 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
7. **fix now** · picture · minor · 3:32: Shot 32, a title card, is on screen 3.8 s for 8 words: about 4.2 s is needed to read it. → Shorten the card's words or let it hold longer.
8. **fix now** · picture · minor · 4:00: One background for about 10 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
9. **fix now** · picture · minor · 4:32: One background for about 10 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
10. **fix now** · picture · minor · 4:52: One background for about 12 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
11. **fix now** · picture · minor · 5:15: One background for about 12 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
12. **fix now** · picture · minor · 5:52: One background for about 30 s: 3 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
13. **fix now** · picture · minor · 6:37: One background for about 18 s: 3 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
14. **fix now** · picture · minor · 7:05: One background for about 10 s. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
15. **fix now** · picture · minor · 7:52: One background for about 10 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.
16. **fix now** · picture · minor · 10:47: One background for about 10 s: 2 shots change only what is written on it. → Put a different or moving picture inside this stretch: cards on one plate read as one long card.

<details><summary>Measurements</summary>

- file: `{"name": "final_subtitled.mp4", "width": 1920, "height": 1080, "duration": 694.666667, "video": true, "audio": true}`
- sound: `{"loudness": {"lufs": -14.1, "lra": 2.7, "true_peak": -1.8}, "dead_air": [], "pauses": {"count": 169, "median_s": 0.46, "longest_s": 0.96}, "music_bed_db": -11.3}`
- picture: `{"frames": 278, "every_s": 2.5, "same_background_s": 175.0}`
- words: `{"captions_match": 1.0, "heard_match": 0.005, "pace": [{"title": "الافتتاحية", "start": 0.0, "seconds": 38.0, "words": 64, "wpm": 101.0}, {"title": "موافقة الشرائح", "start": 38.02, "seconds": 85.4, "words": 191, "wpm": 134.2}, {"title": "قواعد مركز دبي المالي", "start": 123.42, "seconds": 89.3, "words": 194, "wpm": 130.4}, {"title": "سرقة شيفرة جيميناي", "start": 212.7, "seconds": 80.4, "words": 182, "wpm": 135.9}, {"title": "الذكاء الاصطناعي أولاً بالسعودية", "start": 293.07, "seconds": 60.3, "words": 125, "wpm": 124.4}, {"title": "الأمن السيبراني بالإمارات", "start": 353.35, "seconds": 49.6, "words": 103, "wpm": 124.6}, {"title": "سبيس إكس وكلود", "start": 402.96, "seconds": 64.3, "words": 151, "wpm": 140.9}, {"title": "اختبار أنثروبيك", "start": 467.24, "seconds": 53.1, "words": 115, "wpm": 130.0}, {"title": "رأي وسام", "start": 520.33, "seconds": 41.3, "words": 89, "wpm": 129.4}, {"title": "الرادار", "start": 561.6, "seconds": 57.0, "words": 118, "wpm": 124.1}, {"title": "خلاصة الأسبوع", "start": 618.65, "seconds": 51.1, "words": 102, "wpm": 119.8}, {"title": "الختام", "start": 669.75, "seconds": 9.9, "words": 21, "wpm": 127.0}]}`

</details>

**Still for a human:** (1) The founder's listen: delivery, tone, and names said right (Whisper's transcript only points at candidates; X10_REVIEW.md: listen, do not read). (2) Face clips: framing, lip sync, how the last second ends (a sampled frame cannot judge motion). (3) Whether a picture is the RIGHT person (the visual check never names a face; post/photos.py checks the name). (4) Figures on screen against the source map (scripts/number_check.py checks the cards' numbers).

Model cost of this stage: about $0.015.
