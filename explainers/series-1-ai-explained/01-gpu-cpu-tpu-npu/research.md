# Research: GPU, CPU, TPU, NPU: what's the difference, and why NVIDIA is worth so much

Episode slug: `01-gpu-cpu-tpu-npu` (series 1, "AI Explained"). Researched 2026-11-30. All facts below come from
pages fetched for this episode; sources are in `items.json`.

## Facts

### What each chip is (definitions)
1. Arm defines the CPU as "the core engine of a computing system", often called the "brain" of a device; it performs calculations, executes instructions and manages data flow [01-gpu-cpu-tpu-npu-18].
2. Arm says a CPU works in a repeating cycle: fetch an instruction, decode it, execute it, store the result [01-gpu-cpu-tpu-npu-18].
3. Arm says that in AI work the CPU coordinates inference tasks and data pipelines and works alongside specialised accelerators [01-gpu-cpu-tpu-npu-18].
4. NVIDIA's CUDA guide says the GPU was "born as a special-purpose processor for 3D graphics" [01-gpu-cpu-tpu-npu-04].
5. NVIDIA says a CPU is built to run a sequence of operations as fast as possible and can run "a few tens" of these threads in parallel, while a GPU is built to run "thousands of threads in parallel", trading single-thread speed for total throughput [01-gpu-cpu-tpu-npu-04].
6. NVIDIA says GPUs devote more transistors to data processing, while CPUs devote more to caching and flow control [01-gpu-cpu-tpu-npu-04].
7. Google says CPUs, GPUs and TPUs are "progressively more specialized"; CPUs were invented in the late 1950s and GPUs came around in the late '90s [01-gpu-cpu-tpu-npu-13].
8. Google defines TPUs as its own custom-developed application-specific integrated circuits (ASICs) for machine learning, designed for large matrix operations [01-gpu-cpu-tpu-npu-09].
9. Google says a "tensor" is the generic name for the data structures used in machine learning, which is where the T in TPU comes from [01-gpu-cpu-tpu-npu-13].
10. Google says TPUs are found only in Google data centres; customers rent them through Google Cloud [01-gpu-cpu-tpu-npu-13] [01-gpu-cpu-tpu-npu-09].
11. AWS defines an NPU as "a specialized processor for machine learning inference workloads", with higher throughput and lower power needs than CPUs and GPUs for that job [01-gpu-cpu-tpu-npu-14].
12. Qualcomm says the NPU "is built from the ground-up for accelerating AI inference at low power", and splits the work: CPU for sequential control, GPU for streaming parallel data, NPU for core AI maths [01-gpu-cpu-tpu-npu-15].
13. AWS lists Apple Neural Engine, Qualcomm Hexagon NPU and Intel AI Boost as NPUs built into phones and laptops, and AWS Inferentia as a cloud example [01-gpu-cpu-tpu-npu-14].
14. AWS says "NPUs are not meant to replace CPUs and GPUs, but to augment them" [01-gpu-cpu-tpu-npu-14].

### How they differ in practice
15. Google's first TPU blog gives operations per clock cycle: CPU "a few", GPU "tens of thousands", TPU "hundreds of thousands" [01-gpu-cpu-tpu-npu-10].
16. Google compares its matrix processor to printing a document a whole page at a time, rather than one character or one line at a time [01-gpu-cpu-tpu-npu-10].
17. Google's own guidance: CPUs for quick prototyping and simple models; GPUs for models with many custom operations; TPUs for models "dominated by matrix computations" that train for weeks or months [01-gpu-cpu-tpu-npu-09].
18. Google says TPUs are not suited to work with frequent branching or high-precision arithmetic [01-gpu-cpu-tpu-npu-09].
19. Microsoft says an NPU "excels at machine learning calculations while using far less power" than a CPU or GPU, freeing them for other work [01-gpu-cpu-tpu-npu-17].
20. AWS says TOPS (trillions of operations per second) measures an NPU's capability, but warns it should not be the only metric, because the precision of the maths (INT8 versus INT4) changes what the number means [01-gpu-cpu-tpu-npu-14].
21. AWS warns that a model compiled for one vendor's NPU usually cannot run on another's [01-gpu-cpu-tpu-npu-14].
22. Microsoft says many NPUs only do lower-precision integer maths such as INT8, so models have to be converted ("quantized") to run on them [01-gpu-cpu-tpu-npu-16].
23. Microsoft says Copilot+ PCs are Windows 11 machines with an NPU of more than 40 TOPS, and that many Windows AI features require it; the NPUs come from Qualcomm, Intel and AMD [01-gpu-cpu-tpu-npu-16].
24. Microsoft says AI that "once required compute that cost thousands of dollars" can now run on devices costing hundreds, and that small models run on the NPU while large ones still need the cloud [01-gpu-cpu-tpu-npu-17].

### Why the TPU exists, and where it is now
25. Google says that in 2013 it realised the growth of neural networks "could require us to double the number of data centers we operate", and built the TPU in 15 months [01-gpu-cpu-tpu-npu-10].
26. Google says its first TPU was 15 to 30 times faster and 30 to 80 times more efficient per watt than contemporary CPUs and GPUs (Google's own 2017 figures) [01-gpu-cpu-tpu-npu-10].
27. Google says frontier models including Gemini and Anthropic's Claude train and serve on TPUs, and that Anthropic plans to access up to 1 million TPUs (November 2025) [01-gpu-cpu-tpu-npu-11].
28. In April 2026 Google split its eighth-generation TPU into two chips: TPU 8t for training and TPU 8i for inference [01-gpu-cpu-tpu-npu-12].
29. Google says "power, not just chip supply, is a binding constraint" in data centres, and that the new TPUs give up to twice the performance per watt of the previous generation, Ironwood [01-gpu-cpu-tpu-npu-12].
30. Google also makes its own Arm-based CPU, Axion, which runs beside its TPUs [01-gpu-cpu-tpu-npu-11] [01-gpu-cpu-tpu-npu-12].

### Why NVIDIA is worth so much (dated, attributed figures only)
31. NVIDIA says it invented the GPU in 1999, launched CUDA in 2006 to open the GPU to general computing, and that AlexNet, trained on NVIDIA GPUs, won the ImageNet competition in 2012 [01-gpu-cpu-tpu-npu-03] [01-gpu-cpu-tpu-npu-04].
32. NVIDIA's 10-K says "there are over 7.5 million developers worldwide using CUDA and our other software tools" [01-gpu-cpu-tpu-npu-03].
33. NVIDIA's 10-K: Data Center revenue was $47,525 million in fiscal 2024, $115,186 million in fiscal 2025 and $193,737 million in fiscal 2026 (year ended January 25, 2026) [01-gpu-cpu-tpu-npu-03].
34. NVIDIA's total fiscal 2026 revenue was $215.9 billion, up 65% [01-gpu-cpu-tpu-npu-02] [01-gpu-cpu-tpu-npu-03].
35. NVIDIA reported Data Center revenue of $107.6 billion in the single quarter ended October 25, 2026, up 110% from a year earlier, out of total quarterly revenue of $115.8 billion [01-gpu-cpu-tpu-npu-01].
36. NVIDIA's 10-K says one direct customer accounted for 22% and another for 14% of fiscal 2026 revenue [01-gpu-cpu-tpu-npu-03].
37. NVIDIA does not make its own wafers; its 10-K says it uses foundries such as TSMC and Samsung [01-gpu-cpu-tpu-npu-03].
38. NVIDIA's 10-K says US licensing rules cover exports of some of its chips to country groups that include Saudi Arabia and the UAE [01-gpu-cpu-tpu-npu-03].
39. Reuters reported that NVIDIA became the first company to pass a $5 trillion market value in October 2025 [01-gpu-cpu-tpu-npu-05].
40. Reuters reported that on July 17, 2026 Apple (about $4.88 trillion) overtook NVIDIA (about $4.86 trillion) as the world's most valuable company; NVIDIA had held the top spot since June 2025 [01-gpu-cpu-tpu-npu-05].
41. Al Jazeera put NVIDIA's market capitalisation at $4.5 trillion on November 9, 2026 [01-gpu-cpu-tpu-npu-06].

### Regional facts (Gulf, Türkiye, Africa)
42. Saudi Arabia: HUMAIN, owned by the Public Investment Fund, announced with NVIDIA in May 2025 a first phase of 18,000 NVIDIA GB300 Grace Blackwell chips, and AI factories of up to 500 megawatts using several hundred thousand NVIDIA GPUs over five years [01-gpu-cpu-tpu-npu-19].
43. UAE: Stargate UAE, a 1-gigawatt cluster in Abu Dhabi built by G42, will use NVIDIA GB300 systems; the first 200 megawatts is expected to go live in 2026 (announced May 2025) [01-gpu-cpu-tpu-npu-20].
44. Qatar: in July 2025 Ooredoo launched an AI cloud in Qatar built on NVIDIA Hopper GPUs in local data centres, for energy, finance, logistics and healthcare [01-gpu-cpu-tpu-npu-21].
45. Gulf and North Africa: CNBC reported in June 2024 that Ooredoo's deal would put thousands of NVIDIA GPUs in 26 data centres across Qatar, Kuwait, Oman, Algeria, Tunisia and the Maldives [01-gpu-cpu-tpu-npu-22].
46. Africa: Cassava Technologies says it is running an NVIDIA-powered AI factory in South Africa and plans to expand to Nigeria, Kenya, Egypt and Morocco, renting out GPU capacity to local firms (March 2026) [01-gpu-cpu-tpu-npu-23].
47. Türkiye: TÜBİTAK ULAKBİM says its ARF-ACC supercomputer added 192 NVIDIA H200 GPUs in 2025 and climbed from 266th to 145th in the November 2025 TOP500 list [01-gpu-cpu-tpu-npu-24].

## Conflicts and dates
- **NVIDIA market value moves daily.** Dated figures: first above $5 trillion in October 2025 (Reuters, cited in a July 2026 article); about $4.86 trillion on July 17, 2026 (Reuters); $4.5 trillion on November 9, 2026 (Al Jazeera, newer). On air, always say "on [date], according to [outlet]". Never say "is worth" without a date.
- **NVIDIA's fiscal year runs ahead of the calendar.** "Fiscal 2026" ended January 25, 2026. The quarter ended October 25, 2026 is "third quarter fiscal 2027". Put the end date on screen so viewers don't misread it.
- **Quarterly versus annual.** $107.6 billion (one quarter, to Oct 2026) and $193.7 billion (full fiscal 2026) are both Data Center figures. Do not put them side by side without labels.
- **Leadership news (keep out of the evergreen script).** NVIDIA's November 17, 2026 results named Colette Kress as interim CEO and mentioned an independent board investigation. Al Jazeera (Nov 9) reported the board was investigating whether Jensen Huang had been targeted by a Chinese intelligence operation; China called the allegations groundless. NVIDIA said it reinstated Huang as CEO on November 23, 2026, and that the investigation continues. AP reported the board reversed itself after President Trump urged it to. These are live allegations and a running story. They should not be in an episode meant to stay true for a year. If mentioned at all: one attributed line, no verdict.
- **Google calls GPUs ASICs.** Google's 2024 "Techspert" article calls the GPU "a type of ASIC". Google's own TPU docs and NVIDIA's docs describe GPUs as programmable, general parallel processors. Do not use that line; it confuses the core distinction.
- **The TPU speed-up figures are Google's own and from 2017** (15 to 30 times, against 2015-era chips). Present them as history, attributed to Google, not as a current comparison.
- **TOPS is not comparable across chips** unless the precision matches (AWS). The 40 TOPS Copilot+ threshold is Microsoft's own bar, and it may change.
- **Changes often:** TPU generations (Ironwood Nov 2025; 8t/8i Apr 2026; 8tx/8i Max announced Nov 2026, not fetched), NVIDIA product names (Blackwell, Vera Rubin), the CUDA developer count (7.5 million in the Feb 2026 10-K), customer concentration percentages, and US export rules for the Gulf.

## Unverified
- NVIDIA's share of the AI accelerator market (often quoted as 80-90%). No primary or reputable dated source was fetched. Leave it out.
- Reuters headline (Nov 20, 2026) that NVIDIA's share slide put it below Alphabet in value. Only the headline was seen; the page was blocked. Not used.
- Yahoo Finance headline (late Nov 2026) about an SEC probe into NVIDIA's accounting and a near-$500 billion one-day fall. Not fetched; an allegation. Not used.
- Google TPU 8tx and TPU 8i Max (announced Nov 9, 2026). Seen in search snippets only.
- Who NVIDIA's two largest direct customers are (22% and 14%). The 10-K does not name them.
- A Levant (Jordan, Lebanon, Syria, Iraq, Palestine) example of buying or using GPUs, TPUs or NPUs. None found from an official or reputable source in this pass.
- Türkiye's Turkcell and Google Cloud region (USD 3 billion joint investment, invest.gov.tr, Nov 2025) was fetched. It is not specifically about chips, so it is left out of items.json. It could be added if the script needs "TPU access in Türkiye", but the page does not mention TPUs.
- An official Saudi or UAE source confirming GB300 deliveries have arrived. The May 2025 announcements are plans; delivery depends on US export approvals.

## Proposed outline

**Working title (≤60 chars):** CPU vs GPU vs TPU vs NPU: AI Chips Explained (44 characters)

**First 15 seconds:** "Four chips, four letters, and one company that reported $193 billion of data-centre revenue in a single fiscal year. By the end of this video you'll know which chip does what, and which one your next budget line is really paying for."

**Chapter 1: The CPU, the generalist (about 2 min).** What a CPU is and why it is still in every server and laptop. Facts 1-3, 7. Plain line: it does almost any task, one step after another, very quickly.

**Chapter 2: The GPU, thousands of hands (about 3 min).** It started in graphics, then CUDA opened it up in 2006, then AlexNet in 2012. Why parallel maths is what AI needs. Facts 4-6, 15, 31. Analogy below.

**Chapter 3: TPU and NPU, the specialists (about 3 min).** Google built its own chip because it would otherwise have needed twice the data centres. The TPU in the cloud versus the NPU in your laptop or phone. Training versus inference in one sentence (link to episode 03). Facts 8-14, 16-30. Practical point for buyers: TOPS, the 40 TOPS Copilot+ bar, and vendor lock-in on NPU models (facts 20-23).

**Chapter 4: Why NVIDIA is worth so much (about 3 min).** Three reasons, each tied to a filing. (1) Demand: Data Center revenue $47.5bn (FY24), $115.2bn (FY25), $193.7bn (FY26). (2) Software: CUDA and 7.5 million developers, so switching chips also means switching tools. (3) Full systems: GPUs, CPUs and networking sold together. Then the risks NVIDIA itself lists: two customers making up 36% of revenue, dependence on TSMC and Samsung, export licences. Market value only as dated, attributed figures (facts 39-41), with "this is not investment advice" on screen. Facts 32-41.

**Chapter 5: What this means in our region (about 1.5 min).** A quick map: HUMAIN, Stargate UAE, Ooredoo across the Gulf and North Africa, Cassava in South Africa, TÜBİTAK in Türkiye. Close on fact 38: the region's access to top chips depends on US licences. Point viewers to series 2 ("AI in the Gulf", ep. 03 Saudi build-out, 05 data-centre boom) for depth. Facts 38, 42-47.

**Analogy for the hardest idea (parallel versus serial; not a restaurant):** exam marking. A CPU is one brilliant professor marking 10,000 exam papers one at a time: fast, and able to judge any question. A GPU is a hall of 5,000 teaching assistants, each marking the same multiple-choice question on two papers at once; none of them is as clever as the professor, but the pile is done in minutes. A TPU is an optical mark-reading machine built only for multiple-choice sheets: unbeatable at that, useless for essays. An NPU is a small, battery-powered scanner on the teacher's desk that handles the quick daily quizzes without sending them to the central office (the cloud).

**On-screen visuals (no third-party video):**
- Four-column comparison card: CPU / GPU / TPU / NPU, with rows for "best at", "where you find it", "who makes it", and "typical buyer question".
- Transistor-budget diagram based on NVIDIA's description: CPU die mostly cache and control, GPU die mostly compute units (redrawn, not copied).
- "Printing one letter / one line / one page" animation for CPU / GPU / TPU (Google's comparison).
- Bar chart: NVIDIA Data Center revenue FY2024 / FY2025 / FY2026 from the 10-K, with the fiscal year-end date and the source on the card.
- Timeline: GPU 1999, CUDA 2006, AlexNet 2012, first TPU revealed 2016 (Google's 2017 post says "announced last year"), Copilot+ 40 TOPS, TPU 8t/8i 2026.
- Map: HUMAIN (Riyadh), Stargate UAE (Abu Dhabi), Ooredoo (Doha + Kuwait, Oman, Algeria, Tunisia), Cassava (South Africa, then Nigeria, Kenya, Egypt, Morocco), TÜBİTAK ARF (Ankara).
- Number cards for market value, each with its date and outlet ("$4.5tn, 9 Nov 2026, Al Jazeera").

**Closing "what to watch next" question:** "If power, not chips, is now the limit, as Google says, will the Gulf's advantage be its energy rather than its chip orders? Next: what actually happens when an AI model runs, and why running it costs more than building it." (Leads to episode 03, training vs inference.)

## Shorts (20-35 seconds, "AI in 30 seconds")
1. **"One professor or 5,000 assistants?"** Fact: NVIDIA's own guide says a CPU runs a few tens of tasks in parallel, while a GPU runs thousands [01-gpu-cpu-tpu-npu-04]. Takeaway: AI is mostly the same simple maths repeated billions of times, so it rewards many hands over one genius.
2. **"Google's chip that saved it from doubling its data centres."** Fact: Google says in 2013 it worked out that neural networks could force it to double its data centres, so it built the TPU in 15 months [01-gpu-cpu-tpu-npu-10]. Takeaway: at large scale, buying off-the-shelf can cost more than building your own, which is why the big cloud firms now design chips.
3. **"What does 40 TOPS on your laptop sticker mean?"** Fact: Microsoft requires an NPU of more than 40 trillion operations per second for a Copilot+ PC [01-gpu-cpu-tpu-npu-16], and AWS warns TOPS isn't comparable unless the precision matches [01-gpu-cpu-tpu-npu-14]. Takeaway: when buying AI PCs for staff, ask which AI features you will actually use, not just how many TOPS the chip has.
