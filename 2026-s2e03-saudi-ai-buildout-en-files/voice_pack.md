# Voice-first pack · 2026-s2e03-saudi-ai-buildout-en

8 chunks · about 11.1 min of speech, 27 s of face · ≈ 45 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-s2e03-saudi-ai-buildout-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-face (face, 116 chars)

```
In late 2025, HUMAIN, Saudi Arabia's national AI company, said its NVIDIA project would include about 600,000 chips.
```

## 02-voice (voice, 105 chars)

```
US approvals reported so far cover up to 35,000. So how much is actually plugged in? Here is how to tell.
```

## 03-face (face, 144 chars)

```
Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.
```

## 04-voice (voice, 2396 chars)

```
Start with how the kingdom got here: five years from a strategy document to a national company. The first building block is SDAIA, the Saudi Data and AI Authority. It was set up by Royal Order and reports directly to the Prime Minister. Its research arm, the National Center for AI, known as NCAI, built the kingdom's Arabic model. More on that later. In July 2020, the National Strategy for Data and AI was approved. It was unveiled that October, at the first Global AI Summit in Riyadh. According to SDAIA, its 2030 targets include a place among the top 15 AI countries. They also include more than 20,000 data and AI specialists. SDAIA cites about 75 billion riyals of investment. It also targets over 300 startups. Its priority sectors are education, government, healthcare, energy and mobility. Then came Arabic AI. NCAI developed ALLaM, a family of large language models. A large language model is software trained on huge amounts of text, so it can read and write. The ALLaM research paper went public in July 2024. Then, on 12 May 2025, Saudi Arabia announced HUMAIN. It was launched under the Public Investment Fund, or PIF. The fund says HUMAIN's job is to build the entire AI stack: data centres, cloud infrastructure, models and applications. Its chief executive is Tareq Amin. Amin's ambition, as he told CNBC: "We want to be the third-largest AI provider in the world, behind the United States and China." Next, the partners, and the gap between chips announced and chips approved. <break time="0.8s"/> First, two terms. A GPU is a graphics chip. It does the heavy maths that trains and runs AI. Data centre size is measured in power. A megawatt is a million watts. A gigawatt is a thousand megawatts. In May 2025, NVIDIA and HUMAIN announced AI factories of up to 500 megawatts. An AI factory is NVIDIA's name for a data centre built to run AI. They would run on several hundred thousand NVIDIA GPUs over five years. The first phase is a supercomputer with 18,000 GB300 chips, NVIDIA's high-end AI processors. By November 2025, that had become the 600,000 chips you heard at the start, with Elon Musk's xAI as the first customer. AMD and HUMAIN said they would invest up to 10 billion dollars. The aim is 500 megawatts over five years, at sites from Saudi Arabia to the United States. AWS announced a planned investment of more than 5 billion dollars in an AI Zone in Saudi Arabia.
```

## 05-voice (voice, 2379 chars)

```
That is separate from Amazon's own Saudi cloud region, which Amazon puts at 5.3 billion dollars. AWS also committed with PIF to train 100,000 Saudis in cloud and generative AI. Qualcomm's deal is about inference. Inference means running a trained model to answer questions, rather than training it. In October 2025, HUMAIN said it was targeting 200 megawatts of Qualcomm inference racks, starting in 2026. xAI plans a 500 megawatt data centre with HUMAIN. In February 2026, HUMAIN announced an investment of 3 billion dollars in xAI, later converted into SpaceX shares, Arab News reports. In August 2026, Microsoft said it plans to offer ALLaM through Microsoft Foundry, its platform for businesses to build with AI models. ALLaM would also come to the Microsoft 365 Copilot ecosystem. For a Saudi ministry or bank already on Microsoft, that is how ALLaM could arrive inside tools it already uses. HUMAIN also has a joint venture with stc's data centre arm, Center3, for up to 1 gigawatt, starting at 250 megawatts. So how many of those chips can actually ship? That's Washington's call. Advanced US chips need export approval. Export controls are government rules on who may receive sensitive technology. In November 2025, Fortune reports, the US authorised exports of up to 35,000 GB300 chips to HUMAIN. Announced plans are far larger than approved exports. The next concrete step came in October 2026. HUMAIN announced plans with NVIDIA for around 27,000 GPUs. The plan uses up to 84 megawatts, starting in the last quarter of 2026. Large-scale deployment is planned from mid-2027. Chips need somewhere to live. So how big is it meant to get, where is it being built, and who pays? Start with the base. Official Saudi data cited by Fortune puts national data centre capacity in 2021 at 68 megawatts. By early 2026, it had reached 467 megawatts. CNBC, Fortune and S&P have reported HUMAIN's 2030 target as 1.9 gigawatts. Since November 2026, its owners cite 3 gigawatts by 2030. The sources don't explain the difference. They may be counting different things. Further out, several outlets report about 6 gigawatts by 2034. S&P gives a range up to 6.6. On the ground, HUMAIN broke ground in Riyadh and Dammam in August 2025. Each site was planned at 100 megawatts. Both were expected to open in the second quarter of 2026. None of the sources we checked confirms they went live.
```

## 06-voice (voice, 2312 chars)

```
On the Red Sea coast, DataVolt, a Saudi data-centre developer, plans a 1.5 gigawatt AI campus at Oxagon, in NEOM. HUMAIN agreed to develop about 100 megawatts of the campus's first phase, due in 2028. Nebius, an AI cloud company, signed a preliminary framework for up to 50 megawatts. Here's the easiest way to read all these numbers. A megawatt target is like an airline ordering hundreds of planes. It tells you the plan. What counts is how many are delivered and cleared to fly: power connected, chips approved and installed. Then, how many seats are sold: customers like xAI or Nebius. Now the money. As of August 2025, CNBC reported that HUMAIN did not disclose an overall investment target. On 1 November 2026, Aramco completed its purchase of 49 per cent. PIF keeps 51 per cent, so since then HUMAIN has been majority PIF-owned. Aramco says it contributes about 9.9 billion riyals in cash in 2026, plus AI and compute assets. Debt is arriving too. HUMAIN signed 2.5 billion riyals of financing with the National Infrastructure Fund, including a chip facility of about 25 megawatts. Earlier, in May 2026, Arab News, citing Reuters, reported that HUMAIN had hired Goldman Sachs to arrange at least 20 billion riyals. And Fortune says Amin is preparing for a stock market listing, an IPO. He has spoken of listing in Riyadh and New York by 2029. No timetable or size has been announced. This next part is my personal view. Nothing here is investment advice. I've watched this region sign big partnerships for most of my career, and it means a lot to me to see Riyadh at the centre of a deal sheet like this. HUMAIN has signed with NVIDIA, AMD, AWS, Qualcomm and Microsoft in about eighteen months. But in my experience, a signed partnership is where the work starts. The scorecard I'd watch is simpler. How many megawatts are switched on? How many approved chips are racked and running? And which paying customers are using them? So the next time I see a big gigawatt headline, I'll ask the airline question. <break time="0.8s"/> How many planes are flying, and how many seats are sold? Chips are only half the story. The other half is models and people. We met ALLaM, and how it was trained, in the Arabic models episode. Its 7B version was trained from scratch on 5.2 trillion tokens, small chunks of text.
```

## 07-voice (voice, 2124 chars)

```
HUMAIN Chat, also from that episode, runs on ALLaM 34B and is hosted end to end inside the kingdom. HUMAIN says more than 600 domain experts helped refine it. Aramco has its own industrial model, METABRAIN. In February 2025, Aramco said a 70-billion-parameter version was in service. It said a one-trillion-parameter model was in development. Then people. SDAIA's "One Million Saudis in AI" programme passed one million citizens trained, the Saudi Press Agency reported. Fifty-two per cent of those who registered were women. Yet His Excellency Ahmed Al-Rajhi, Saudi Arabia's Minister of Human Resources and Social Development, has said AI roles face a 50 per cent hiring gap. Training at scale and hiring experts are not the same problem. Finally, how Saudi Arabia and the UAE compare, using only what the sources compare. The consultancy Alvarez and Marsal estimates about 12 watts of data centre capacity per person in Saudi Arabia. It puts the UAE and the US at around 50. So Saudi capacity is growing from an earlier stage. By 2030, S&P expects the two countries together to add about two to three gigawatts. It says Saudi capacity will mostly arrive later in the decade, while the UAE is accelerating. The research firm 451 Research puts average build costs at about 11 million dollars per megawatt in the UAE. In Saudi Arabia, it's about 13 million dollars. The UAE's 5 gigawatt AI campus is anchored by Stargate UAE, a one gigawatt cluster. And on export rules, in July 2026 the US moved the UAE to a category Washington calls A-five. That is a group with easier access to US chips. Three things to remember. One: in five years, Saudi Arabia went from a national AI strategy to HUMAIN, a full-stack company. Since November 2026, it's majority PIF-owned, with Aramco holding 49 per cent. Two: the targets are large, up to 3 gigawatts by 2030 according to its owners. But announced chips run far ahead of approved ones. Three: models like ALLaM and a million trained citizens matter. The hiring gap and US export approvals are the things to watch. Next in this series: Sovereign AI, and why Gulf states want their own.
```

## 08-face (face, 156 chars)

```
If this helped, give the video a like, subscribe, and tell me in the comments which number you'd track: chips approved, megawatts live, or paying customers.
```
