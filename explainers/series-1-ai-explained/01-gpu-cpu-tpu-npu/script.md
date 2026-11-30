[On-Screen Text: CPU · GPU · TPU · NPU]

Four chips, four sets of initials: CPU, GPU, TPU and NPU. [Pause] By the end, you'll know which chip does what, why NVIDIA sits at the centre, and which one your budget really pays for.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: The CPU, the generalist]

CPU stands for central processing unit. Arm, a company that designs processors, calls it "the core engine of a computing system". It's often called the brain of a device. It does the calculations, follows the instructions and manages the flow of data.

So the CPU is a generalist. It handles almost any task, one step after another, very quickly.

Does AI still need it? Yes. Arm says that in AI work, the CPU coordinates inference and data pipelines. Inference means using a trained AI model to produce an answer. [Pause] The CPU works alongside accelerators, chips built to do one kind of work faster. The accelerators get the headlines, but a CPU is still coordinating the work.

[Pause] Here's a picture to keep in mind. Imagine a mountain of 10,000 exam papers to mark. The CPU is one brilliant professor, marking them one at a time. Fast, and able to judge any question. But still one person.

[On-Screen Text: CPU = one brilliant professor]

[Section: The GPU, thousands of hands]

Next, the chip that powered the AI boom: the GPU, or graphics processing unit. [Pause] NVIDIA, the chip company at the centre of this story, says the GPU was born as a special-purpose processor for 3D graphics, and that it invented the GPU in 1999.

[Pause] Here's the key difference, in NVIDIA's own words. A CPU runs a sequence of steps, called a thread, as fast as possible. It can run a few tens of these threads side by side. [Pause] A GPU is built to run thousands of threads in parallel. It gives up speed on any single task to get far more work done in total.

[On-Screen Text: CPU: a few tens of threads · GPU: thousands (NVIDIA)]

[Pause] Why does AI care? Google says the models that suit its own AI chips are "dominated by matrix computations". A matrix is just a big grid of numbers, multiplied by other grids, over and over. It's the same simple step, repeated enormous numbers of times. Many hands beat one genius.

[Pause] Two moments turned graphics chips into AI chips. In 2006, NVIDIA launched CUDA, software that lets programmers use the GPU for almost any computing, not just graphics. [Pause] Then in 2012, a model called AlexNet won ImageNet, an image recognition contest. NVIDIA says AlexNet was trained on NVIDIA GPUs.

[On-Screen Text: GPU 1999 · CUDA 2006 · AlexNet 2012 (NVIDIA)]

[Pause] Back to our exam papers. The GPU is a hall of 5,000 teaching assistants. Each takes two papers and marks the same simple question. None is as clever as the professor. But the pile is done in minutes. [Pause] Saudi Arabia's HUMAIN, the Abu Dhabi technology group G42 and Qatar's Ooredoo Group have all announced projects built on these chips.

[Pause] So which chip for which job? Google's own rule of thumb: CPUs for quick prototypes and simple models. GPUs for models with many custom steps. [Pause] And its own TPUs for big, matrix-heavy models that train for weeks or months.

[On-Screen Text: CPU: prototypes · GPU: custom models · TPU: weeks-long training (Google)]

[Section: TPU and NPU, the specialists]

Now, two chips built for AI and little else: the TPU and the NPU.

[Pause] You can't buy a TPU. TPU means tensor processing unit, and Google says they sit only in its data centres. Customers rent them through Google Cloud. [Pause] Google calls the TPU an application-specific integrated circuit. In plain words, a chip designed for one kind of job.

[Pause] Why build one? Google says that in 2013, it realised growing AI demand "could require us to double the number of data centers we operate". [Pause] So it designed, built and deployed the TPU in 15 months.

Google uses a printing picture. A CPU prints a letter at a time. A GPU, a line. A TPU, the whole page.

[On-Screen Text: CPU: a letter · GPU: a line · TPU: a page (Google's comparison)]

[Pause] Google says frontier models, including its Gemini and Claude from the AI company Anthropic, train and run on TPUs. And in April 2026, Google announced its eighth generation as two chips: TPU 8t for training, and TPU 8i for inference. Training means teaching the model from data.

[Pause] The catch: Google says TPUs don't suit lots of if-this-then-that decisions, or high-precision arithmetic. In our exam hall, the TPU is an optical mark-reading machine, built only for multiple-choice sheets. Very fast at that. No help with essays.

[Pause] The NPU, or neural processing unit, lives closer to you. AWS, Amazon's cloud business, calls it "a specialized processor for machine learning inference". [Pause] AWS lists Apple's Neural Engine, Qualcomm's Hexagon NPU and Intel's AI Boost as examples in phones and laptops.

[Pause] Microsoft says an NPU handles machine learning calculations "while using far less power" than a CPU or GPU. It says AI that once needed computing worth thousands of dollars can now run on devices costing hundreds. [Pause] Small models run on the NPU, while large ones still need the cloud. The NPU is the battery-powered scanner on the teacher's desk. It handles the daily quizzes without sending them to the central office.

[Pause] One practical point if you buy laptops for staff. NPUs are rated in TOPS, trillions of operations per second. [Pause] Microsoft's bar for a Copilot Plus PC is an NPU of more than 40 TOPS. That's Microsoft's own threshold, and it may change.

[On-Screen Text: Copilot+ PC: NPU above 40 TOPS (Microsoft)]

But AWS warns TOPS shouldn't be your only number. It depends on how detailed each calculation is, eight-bit or four-bit, for example. [Pause] And a model compiled for one vendor's NPU usually won't run on another's. [Pause] For companies here, TPUs mean renting from Google Cloud, while NPUs arrive in the laptops on your next purchase order.

[Section: Why NVIDIA sits at the centre]

So why does one GPU maker sit at the centre of all this? NVIDIA's own annual filing points to three reasons.

[On-Screen Text: Explainer only. This is not investment advice.]

First, demand. NVIDIA's fiscal year runs ahead of the calendar, and fiscal 2026 ended in January 2026. [Pause] In fiscal 2024, its Data Center revenue was 47.5 billion dollars. In fiscal 2026, it reached 193.7 billion.

[On-Screen Text: NVIDIA Data Center revenue: FY2024 $47.5bn · FY2025 $115.2bn · FY2026 $193.7bn (year ended 25 Jan 2026). Source: NVIDIA 10-K]

Second, software. [Pause] NVIDIA's filing says over 7.5 million developers use CUDA and its other software tools. So switching chips can also mean switching tools, skills and code.

[Pause] Third, complete systems. NVIDIA sells more than single chips. HUMAIN, majority-owned by Saudi Arabia's Public Investment Fund, announced a supercomputer built on Grace Blackwell, NVIDIA's own line of AI systems.

The same filing lists risks. [Pause] Two direct customers made up 22 and 14 per cent of fiscal 2026 revenue, and the filing doesn't name them. [Pause] NVIDIA doesn't make its own wafers, the silicon discs that chips are cut from. It relies on contract chip factories such as TSMC and Samsung. [Pause] And as of that February 2026 filing, US licensing rules covered exports of some of its chips.

[Section: What this means in our region]

Finally, what this means across the Gulf, Türkiye and Africa.

[Pause] In May 2025, HUMAIN announced a first phase of 18,000 NVIDIA GB300 chips, with AI factories of up to 500 megawatts over five years. A megawatt is a measure of electrical power.

In Abu Dhabi, G42 announced Stargate UAE in May 2025, with NVIDIA systems. [Pause] At announcement, the first 200 megawatts was expected to go live in 2026.

In Qatar, Ooredoo launched an AI cloud on NVIDIA GPUs in July 2025. [Pause] CNBC reported in 2024 that Ooredoo's deal covered 26 data centres, from Qatar and Kuwait to Algeria and Tunisia.

[Pause] In South Africa, Cassava Technologies says it runs an NVIDIA-powered AI factory and rents out GPU capacity to local firms. That's the realistic route for most companies: renting, not buying.

[Pause] And in Türkiye, the national research network TÜBİTAK ULAKBİM added 192 NVIDIA GPUs in 2025. It says its supercomputer climbed from 266th to 145th place on the TOP500 list of supercomputers.

[On-Screen Text: HUMAIN · Stargate UAE · Ooredoo · Cassava · TÜBİTAK ULAKBİM]

[Pause] Many of these are announced plans. Our series "AI in the Gulf" covers the region's build-out in depth.

[On-Screen Text: Wissam's view]

[DRAFT VIEW: founder to confirm]

This next part is my personal view, not my employer's, and nothing here is investment advice. [Pause] It means a lot to me to see Saudi Arabia, Abu Dhabi and Qatar on this map. [Pause] But in enterprise software, I've learned the chip is rarely the first question. The job is. [Pause] Are you training models, running them, or putting AI on staff laptops? Then three plain questions for any vendor. Which chip actually serves my workload? Can my models move if I change provider? And where does the power come from? [Pause] Google says power, not just chip supply, is a binding constraint. [Pause] So here's my question: will our region's real advantage be the chips it buys, or the electricity behind them? Tell me in the comments.

[Section: The bottom line]

Three things to remember.

One: the CPU is the generalist, our professor. It still runs and coordinates everything.

[Pause] Two: the others are specialists. The GPU is the hall of assistants, built for parallel maths. The TPU is the mark-reading machine, rented only through Google Cloud. The NPU is the desk scanner, saving power on your laptop or phone.

[Pause] Three: NVIDIA sits at the centre because of demand, its CUDA software and complete systems. Its own filing also lists real risks: a few big customers, outside factories and export licences.

[Pause 2s]

Next in AI Explained: what is a large language model? We'll unpack parameters, tokens and model size, in plain words. Every one of these chips is busy running them.

If this helped, please like the video. Then subscribe, and tell me in the comments which chip your budget is paying for.
