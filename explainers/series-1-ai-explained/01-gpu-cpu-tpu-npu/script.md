CPU, GPU, TPU, NPU. [Pause] And one chipmaker whose data-centre business brought in 193.7 billion dollars in a single fiscal year. [Pause] By the end, you'll know which chip does what, and which one your budget is really paying for.

[On-Screen Text: NVIDIA Data Center revenue, fiscal year ended 25 Jan 2026: $193.7bn (NVIDIA 10-K)]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: The CPU, the generalist]

Let's start with the chip that's inside almost everything: the CPU.

[Pause] CPU stands for central processing unit. Arm, a company that designs processors, calls it "the core engine of a computing system". It's often called the brain of a device. It does the calculations, follows the instructions and manages the flow of data.

[Pause] Arm says it works in a repeating cycle. Fetch an instruction. Decode it. Execute it. Store the result. Then do it again.

So the CPU is a generalist. It handles almost any task, one step after another, very quickly. [Pause] Google says CPUs were invented in the late 1950s.

Does AI still need it? Yes. Arm says that in AI work, the CPU coordinates inference and data pipelines. Inference means using a trained AI model to produce an answer. [Pause] The CPU works alongside accelerators, chips built to do one kind of work faster. The accelerators get the headlines, but a CPU is still coordinating the work.

[Pause] Here's a picture to keep in mind. Imagine a mountain of 10,000 exam papers to mark. The CPU is one brilliant professor, marking them one at a time. Fast, and able to judge any question. But still one person. [Pause]

[On-Screen Text: CPU = one brilliant professor]

[Section: The GPU, thousands of hands]

Next, the chip that powered the AI boom: the GPU.

GPU means graphics processing unit. [Pause] NVIDIA, the chip company at the centre of this story, says the GPU was born as a special-purpose processor for 3D graphics. NVIDIA says it invented the GPU in 1999.

[Pause] Here's the key difference, in NVIDIA's own words. A CPU runs a sequence of steps, called a thread, as fast as possible. [Pause] It can run a few tens of these threads side by side. A GPU is built to run thousands of threads in parallel. It gives up speed on any single task to get far more work done in total.

[On-Screen Text: CPU: a few tens of threads · GPU: thousands (NVIDIA)]

[Pause] You can see it in the design. NVIDIA says CPUs spend more of their transistors on cache, a small, fast memory beside the processor. They also spend more on flow control, which decides what happens next. GPUs spend more transistors on processing the data itself.

[Pause] Why does AI care? Google's documentation describes AI models "dominated by matrix computations". A matrix is just a big grid of numbers, multiplied by other grids, over and over. It's the same simple step, repeated enormous numbers of times. Many hands beat one genius. [Pause]

In 2017, Google gave a sense of scale. Per tick of the chip's clock, a CPU did a few operations. [Pause] A GPU did tens of thousands.

[Pause] Two moments turned graphics chips into AI chips. In 2006, NVIDIA launched CUDA, software that lets programmers use the GPU for almost any computing, not just graphics. [Pause] Then in 2012, a model called AlexNet won ImageNet, an image recognition contest. NVIDIA says AlexNet was trained on NVIDIA GPUs.

[On-Screen Text: GPU 1999 · CUDA 2006 · AlexNet 2012 (NVIDIA)]

[Pause] Back to our exam papers. The GPU is a hall of 5,000 teaching assistants. Each marks the same multiple-choice question on two papers at once. None is as clever as the professor. But the pile is done in minutes. [Pause] These are the chips that Saudi Arabia's HUMAIN, the Abu Dhabi technology group G42 and Qatar's data-centre operator Ooredoo are buying by the thousand.

[Section: TPU and NPU, the specialists]

Now, two chips built for AI and little else: the TPU and the NPU. [Pause]

Google says CPUs, GPUs and TPUs are "progressively more specialized". [Pause] TPU means tensor processing unit. A tensor, Google says, is the generic name for the data structures used in machine learning. Google calls the TPU an application-specific integrated circuit. In plain words, a chip designed for one kind of job.

[Pause] Why build one? Google says that in 2013, it realised growing AI demand "could require us to double the number of data centers we operate". [Pause] So it designed, built and deployed the TPU in 15 months.

Google compares its approach to printing a whole page at once, instead of one letter or one line at a time.

[On-Screen Text: CPU: a letter · GPU: a line · TPU: a page (Google's comparison)]

In 2017, Google published its own figures for that first chip. [Pause] It said the TPU was 15 to 30 times faster than the CPUs and GPUs of its day. Treat that as history, and as Google's own claim.

You can't buy a TPU. Google says they sit only in its data centres, and customers rent them through Google Cloud. [Pause] Google says frontier models, including its Gemini and Claude from the AI company Anthropic, train and run on TPUs.

[Pause] In April 2026, Google split its eighth generation into two chips. TPU 8t is for training, TPU 8i for inference. Training means teaching the model from data.

[Pause] The catch: Google says TPUs don't suit frequent branching, meaning lots of if-this-then-that decisions. Nor do they suit high-precision arithmetic. In our exam hall, the TPU is an optical mark-reading machine, built only for multiple-choice sheets. Unbeatable at that. Useless for essays.

[Pause] The NPU, or neural processing unit, lives closer to you. AWS, Amazon's cloud business, calls it "a specialized processor for machine learning inference". [Pause] AWS lists Apple's Neural Engine, Qualcomm's Hexagon NPU and Intel's AI Boost as examples in phones and laptops.

[Pause] Microsoft says an NPU handles machine learning calculations "while using far less power" than a CPU or GPU. Small models run on the NPU, while large ones still need the cloud. [Pause] And as AWS puts it, NPUs are not meant to replace CPUs and GPUs, but to augment them. The NPU is the battery-powered scanner on the teacher's desk. It handles the daily quizzes without sending them to the central office.

[Pause] One practical point if you buy laptops for staff. NPUs are rated in TOPS, trillions of operations per second. [Pause] Microsoft's bar for a Copilot+ PC is an NPU of more than 40 TOPS. That's Microsoft's own threshold, and it may change.

[On-Screen Text: Copilot+ PC: NPU above 40 TOPS (Microsoft)]

But AWS warns TOPS shouldn't be your only number. It depends on precision, how detailed each calculation is, such as INT8 versus INT4. [Pause] Microsoft says many NPUs only do lower-precision maths. So models must be quantized, meaning converted into that simpler format. [Pause] And AWS warns a model compiled for one vendor's NPU usually won't run on another's. [Pause] For companies here, TPUs mean renting from Google Cloud, while NPUs arrive in the laptops on your next purchase order.

[Section: Why NVIDIA is worth so much]

So why is one GPU maker worth so much? NVIDIA's own filings point to three reasons.

[On-Screen Text: Explainer only. This is not investment advice.]

First, demand. NVIDIA's fiscal year runs ahead of the calendar. Fiscal 2026 ended in January 2026. [Pause] In fiscal 2024, its Data Center revenue was 47.5 billion dollars. [Pause] In fiscal 2025, it was 115.2 billion. [Pause] In fiscal 2026, it reached 193.7 billion.

[On-Screen Text: NVIDIA Data Center revenue: FY2024 $47.5bn · FY2025 $115.2bn · FY2026 $193.7bn (year ended 25 Jan 2026). Source: NVIDIA 10-K]

Now take a single quarter, the one ended 25 October 2026. [Pause] Data Center revenue was 107.6 billion dollars. That's one quarter, not a year. [Pause] The company says it was up 110 per cent on a year earlier.

[On-Screen Text: One quarter, ended 25 Oct 2026: $107.6bn Data Center revenue (NVIDIA)]

Second, software. [Pause] NVIDIA's annual report says over 7.5 million developers use CUDA and its other software tools. So switching chips can also mean switching tools, skills and code.

[Pause] Third, complete systems. NVIDIA sells more than single chips. HUMAIN, owned by Saudi Arabia's Public Investment Fund, announced a supercomputer built on Grace Blackwell, NVIDIA's own line of AI systems. [Pause] It is linked by NVIDIA's own networking.

The same filing lists risks. [Pause] One direct customer made up 22 per cent of fiscal 2026 revenue. Another made up 14 per cent. The filing doesn't name them. [Pause] NVIDIA doesn't make its own wafers, the silicon discs that chips are cut from. It relies on foundries, meaning contract chip factories, such as TSMC and Samsung. [Pause] And US licensing rules cover exports of some of its chips.

And the share price? It moves daily, so here are dated snapshots only. [Pause] Reuters reported that in October 2025, NVIDIA became the first company worth over 5 trillion dollars. [Pause] According to Reuters, Apple overtook it as the world's most valuable company on 17 July 2026. [Pause] On 9 November 2026, Al Jazeera put NVIDIA's market value at 4.5 trillion dollars.

[On-Screen Text: $5tn+: Oct 2025 (Reuters) · Apple overtakes NVIDIA: 17 Jul 2026 (Reuters) · $4.5tn: 9 Nov 2026 (Al Jazeera)]

[Section: What this means in our region]

Finally, what this means across the Gulf, Türkiye and Africa.

[Pause] In May 2025, HUMAIN announced a first phase of 18,000 NVIDIA GB300 chips. [Pause] Its plan is AI factories of up to 500 megawatts over five years. A megawatt is a measure of electrical power.

In Abu Dhabi, G42 announced Stargate UAE in May 2025, with NVIDIA systems. [Pause] At announcement, the first 200 megawatts was expected to go live in 2026.

In Qatar, Ooredoo launched an AI cloud on NVIDIA GPUs in July 2025. [Pause] CNBC reported in 2024 that Ooredoo's deal covered 26 data centres. They span Qatar, Kuwait, Oman, Algeria, Tunisia and the Maldives.

[Pause] Cassava Technologies, which calls itself Africa's first NVIDIA Cloud Partner, says it runs an AI factory in South Africa. As of March 2026, it planned to expand to Nigeria, Kenya, Egypt and Morocco.

[Pause] In Türkiye, TÜBİTAK ULAKBİM, which runs the national TRUBA computing infrastructure, added 192 NVIDIA H200 GPUs in 2025. [Pause] It says its ARF-ACC supercomputer climbed from 266th to 145th place. That was on the November 2025 TOP500 list, a ranking of supercomputers.

[On-Screen Text: HUMAIN · Stargate UAE · Ooredoo · Cassava · TÜBİTAK ULAKBİM]

[Pause] Many of these are announced plans. And NVIDIA's own filing says US licensing rules cover exports of some chips to Saudi Arabia and the UAE.

[On-Screen Text: Wissam's view]

[DRAFT VIEW: founder to confirm]

This next part is my personal view, not my employer's, and nothing here is investment advice. [Pause] I feel real pride seeing our region on this map. But in enterprise software, I've learned the chip is rarely the first question. The first question is the job. [Pause] Are you training models, running them, or putting AI on staff laptops? [Pause] Then ask your vendors three plain things. Which chip actually serves my workload? Can my models move if I change provider? And where does the power come from? [Pause] Google says power, not just chip supply, is a binding constraint. If that's right, energy may matter as much as chip orders. [Pause] So match the chip to the job, not to the biggest number on the sticker. [Pause] Here's my question for you: will our region's real advantage be its electricity, rather than the chips it buys? Tell me in the comments.

[Section: The bottom line]

Three things to remember.

One: the CPU is the generalist, our professor. It still runs and coordinates everything.

[Pause] Two: the others are specialists. The GPU is the hall of assistants, built for parallel maths. The TPU is the mark-reading machine, rented only through Google Cloud. The NPU is the desk scanner, saving power on your laptop or phone.

[Pause] Three: NVIDIA's value rests on demand, its CUDA software and complete systems. Its own filing also lists real risks: a few big customers, outside factories and export licences.

[Pause 2s]

Next in AI Explained: what is a large language model? We'll unpack parameters, tokens and model size, in plain words.

If this helped, please like the video. Then subscribe, and tell me in the comments which chip your budget is paying for.
