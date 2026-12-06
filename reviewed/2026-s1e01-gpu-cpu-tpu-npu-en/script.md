[On-Screen Text: CPU · GPU · TPU · NPU]

Four chips, four sets of initials: CPU, GPU, TPU and NPU. [Pause] By the end, you'll know which chip does what, why NVIDIA sits at the centre, and which one your budget really pays for.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: The CPU, the generalist]

CPU stands for central processing unit. Arm, a company that designs processors, calls it "the core engine of a computing system". It's often called the brain of a device. It does the calculations, follows the instructions and manages the flow of data.

How does it actually work? Arm describes a loop the CPU repeats without stopping. It fetches an instruction. It decodes it, meaning it works out what is being asked. It executes it. Then it stores the result, and fetches the next one.

[On-Screen Text: Fetch · Decode · Execute · Store (Arm)]

So the CPU is a generalist. It handles almost any task, one step after another, very quickly.

[Pause] It's also the oldest of our four. Google says CPUs were invented in the late 1950s, and GPUs came along in the late 1990s. Google calls these chips "progressively more specialized". Each newer one gives up some flexibility to go faster at fewer kinds of work.

[Pause] Why is the CPU so flexible? NVIDIA's programming guide explains where it spends its effort. Every chip has a fixed budget of transistors, the tiny electronic switches that do the work. A CPU spends more of that budget on caching and flow control.

A cache is a small, fast memory right beside the processor, so the data it needs is close at hand. Flow control means deciding what to do next, often based on the last result. That makes the CPU good at if-this-then-that work: checking a login, applying a business rule, choosing the next step.

Does AI still need it? Yes. Arm says that in AI work, the CPU coordinates inference and data pipelines. Training means teaching a model from data. Inference means using the trained model to produce an answer. [Pause] The CPU works alongside accelerators, chips built to do one kind of work faster. The accelerators get the headlines, but a CPU is still coordinating the work.

[Pause] A common misconception is that AI makes the CPU obsolete. It doesn't. Even Google, which builds its own AI chips, has also announced its own CPU, called Axion.

[Pause] Here's a picture to keep in mind. Imagine a mountain of 10,000 exam papers to mark. The CPU is one brilliant professor, marking them one at a time. Fast, and able to judge any question. But still one person.

[On-Screen Text: CPU = one brilliant professor]

[Section: The GPU, thousands of hands]

Next, the chip that powered the AI boom: the GPU, or graphics processing unit. [Pause] NVIDIA, the chip company at the centre of this story, says the GPU was born as a special-purpose processor for 3D graphics, and that it invented the GPU in 1999.

[Pause] Here's the key difference, in NVIDIA's own words. A CPU runs a sequence of steps, called a thread, as fast as possible. It can run a few tens of these threads side by side. [Pause] A GPU is built to run thousands of threads in parallel. It gives up speed on any single task to get far more work done in total.

[On-Screen Text: CPU: a few tens of threads · GPU: thousands (NVIDIA)]

[Pause] Remember the transistor budget. NVIDIA says a GPU spends it the other way round. More goes on data processing, the parts that actually do the arithmetic. Less goes on cache and flow control. So a GPU is weaker at decisions, and far stronger at volume.

[On-Screen Text: CPU: cache and control · GPU: arithmetic (NVIDIA)]

[Pause] Why does AI care? Google says the models that suit its own AI chips are "dominated by matrix computations". A matrix is just a big grid of numbers, multiplied by other grids, over and over. It's the same simple step, repeated enormous numbers of times. Many hands beat one genius.

Where do those grids come from? Google says machine learning keeps its data in structures called tensors, which are grids of numbers. The words a model reads, and what it has learned, are all held that way. So producing an answer is mostly multiplying grids together.

[Pause] That also clears up a common mistake. A GPU is not simply a faster CPU. Give it one long chain of decisions, each depending on the last, and the professor still wins. The GPU only shines when the same step can be split across thousands of hands.

[Pause] Two moments turned graphics chips into AI chips. In 2006, NVIDIA launched CUDA, software that lets programmers use the GPU for almost any computing, not just graphics. [Pause] Then in 2012, a model called AlexNet won ImageNet, an image recognition contest. NVIDIA says AlexNet was trained on NVIDIA GPUs.

NVIDIA's guide says CUDA was built so that any computing workload could use the GPU's throughput. Throughput means how much work gets done in total, not how fast one task finishes. That one idea is the whole GPU story.

[On-Screen Text: GPU 1999 · CUDA 2006 · AlexNet 2012 (NVIDIA)]

[Pause] Back to our exam papers. The GPU is a hall of 5,000 teaching assistants. Each takes two papers and marks the same simple question. None is as clever as the professor. But the pile is done in minutes.

[Pause] In our region, three groups have announced projects built on these chips: HUMAIN, majority-owned by Saudi Arabia's Public Investment Fund; the Abu Dhabi technology group G42; and Qatar's Ooredoo Group. We'll come back to them in the last chapter.

[Pause] So which chip for which job? Google's own rule of thumb: CPUs for quick prototypes and simple models. GPUs for models with many custom steps. [Pause] And its own TPUs, which we meet next, for big, matrix-heavy models that train for weeks or months.

[On-Screen Text: CPU: prototypes · GPU: custom models · TPU: weeks-long training (Google)]

[Section: TPU and NPU, the specialists]

Now, two chips built for AI and little else: the TPU and the NPU.

[Pause] You can't buy a TPU. TPU means tensor processing unit, and Google says they sit only in its data centres. Customers rent them through Google Cloud. [Pause] Google calls the TPU an application-specific integrated circuit. In plain words, a chip designed for one kind of job.

And the "tensor" in the name is those grids of numbers again. So a tensor processing unit is, quite literally, a processor for grids of numbers.

[Pause] Why build one? Google says that in 2013, it realised growing AI demand "could require us to double the number of data centers we operate". [Pause] So it designed, built and deployed the TPU in 15 months.

Google has also put the worry in everyday terms. If every user talked to Google for three minutes a day, it would need to double the computers in its data centres.

[Pause] What did specialising buy? A chip runs to an internal clock, and each tick is one beat of work. In Google's 2017 description, a CPU managed a few operations per tick. A GPU managed tens of thousands. [Pause] The first TPU managed hundreds of thousands.

[On-Screen Text: Per clock tick: CPU a few · GPU 10,000s · TPU 100,000s (Google, 2017)]

[Pause] Google also says its first TPU was 15 to 30 times faster than the CPUs and GPUs of its day. [Pause] On energy, it claimed 30 to 80 times more work for each watt of power. Those are Google's own figures from 2017, against chips of that time. Treat them as history, not a current comparison.

[On-Screen Text: First TPU: 15-30x faster, 30-80x per watt (Google's 2017 figures)]

Google uses a printing picture. A CPU prints a letter at a time. A GPU, a line. A TPU, the whole page.

[On-Screen Text: CPU: a letter · GPU: a line · TPU: a page (Google's comparison)]

[Pause] Google says frontier models, including its Gemini and Claude from the AI company Anthropic, train and run on TPUs. [Pause] In November 2025, Google said Anthropic plans to access up to one million TPUs. So GPUs are not the only route, even for the biggest AI builders.

[On-Screen Text: Anthropic: up to 1 million TPUs (Google, Nov 2025)]

[Pause] Then in April 2026, Google announced its eighth generation as two chips: TPU 8t for training, and TPU 8i for inference.

Why split one generation into two chips? Training is a long effort of learning from data. Inference is answering a steady stream of questions, quickly and cheaply. Our third episode explains why those two jobs pull chip design in different directions. [Pause] Google says both new chips deliver up to twice the performance per watt of the previous generation, called Ironwood.

[Pause] The catch: Google says TPUs don't suit lots of if-this-then-that decisions, or high-precision arithmetic. In our exam hall, the TPU is an optical mark-reading machine, built only for multiple-choice sheets. Very fast at that. No help with essays.

[Pause] The NPU, or neural processing unit, lives closer to you. AWS, Amazon's cloud business, calls it "a specialized processor for machine learning inference". [Pause] AWS lists Apple's Neural Engine, Qualcomm's Hexagon NPU and Intel's AI Boost as examples in phones and laptops.

AWS also gives a cloud example, its own Inferentia chip. So the word NPU describes the job, inference, more than the place it sits. And AWS says NPUs are meant "to augment" CPUs and GPUs, not to replace them.

[Pause] Qualcomm, whose Hexagon NPU we just met, compares the choice to picking the right tool from a toolbox. The CPU takes sequential control and anything that needs an instant response. The GPU takes streaming parallel data, such as graphics. The NPU takes the core AI maths, at low power.

[On-Screen Text: CPU: control · GPU: parallel data · NPU: AI maths (Qualcomm)]

[Pause] Microsoft says an NPU handles machine learning calculations "while using far less power" than a CPU or GPU. It says AI that once needed computing worth thousands of dollars can now run on devices costing hundreds. [Pause] Small models run on the NPU, while large ones still need the cloud. The NPU is the battery-powered scanner on the teacher's desk. It handles the daily quizzes without sending them to the central office.

There's a trade-off hidden in that low power. Microsoft says many NPUs only handle lower-precision whole-number maths, such as eight-bit. So a model has to be converted first, a step called quantizing. [Pause] In plain words, each number is stored with less detail, a bit like rounding prices to the nearest dirham. The model gets smaller and faster, but less exact.

[Pause] One practical point if you buy laptops for staff. NPUs are rated in TOPS, trillions of operations per second. [Pause] Microsoft's bar for a Copilot Plus PC is an NPU of more than 40 TOPS. That's Microsoft's own threshold, and it may change.

[On-Screen Text: Copilot+ PC: NPU above 40 TOPS (Microsoft)]

Microsoft says many Windows AI features need that NPU, and that the chips in these PCs come from Qualcomm, Intel and AMD.

But AWS warns TOPS shouldn't be your only number. It depends on how detailed each calculation is, eight-bit or four-bit, for example. [Pause] And a model compiled for one vendor's NPU usually won't run on another's. [Pause] For companies here, TPUs mean renting from Google Cloud, while NPUs arrive in the laptops on your next purchase order.

[Section: One project, four chips]

Let's put all four chips into one project, to see how they fit together.

[Pause] Picture a made-up bank in Dubai building an AI assistant for its call centre.

Step one, the prototype. A small team tests whether the idea works at all. Google's rule of thumb says CPUs suit quick prototypes and simple models. So the first weeks may need nothing more than ordinary servers.

[Pause] Step two, adapting a model. Say the bank teaches an existing model about its own products and its customers' questions. That is training work: heavy, parallel matrix maths, over and over. This is where GPUs, or Google's TPUs, come in. For most companies that means renting capacity from a cloud provider, not buying chips.

[Pause] Step three, going live. Now every customer question is inference. The model answers, around the clock, and speed and cost per answer start to matter most. GPUs do this work, and Google built TPU 8i for exactly this job.

And the CPU is still there. Arm's point applies: it coordinates the pipeline. It fetches the customer's record, passes the question to the accelerator, and logs the answer.

[Pause] Step four, the staff. The branch teams get new laptops with NPUs. As we saw, small models can run on the NPU itself. So a small task can stay on the laptop, while the main assistant runs in the data centre.

[On-Screen Text: Prototype: CPU · Train and serve: GPU or TPU · Laptops: NPU]

[Pause] One project, four chips, each doing the job it was built for. And steps two and three, the accelerators in the data centre, are where one company comes in.

[Section: Why NVIDIA sits at the centre]

So why does one GPU maker sit at the centre of all this? NVIDIA's own annual filing points to three reasons.

[On-Screen Text: Explainer only. This is not investment advice.]

First, demand. NVIDIA's fiscal year runs ahead of the calendar, and fiscal 2026 ended in January 2026. [Pause] In fiscal 2024, its Data Center revenue was 47.5 billion dollars. In fiscal 2026, it reached 193.7 billion dollars.

[On-Screen Text: NVIDIA Data Center revenue: FY2024 $47.5bn · FY2025 $115.2bn · FY2026 $193.7bn (year ended 25 Jan 2026). Source: NVIDIA 10-K]

Data Center is the name NVIDIA's filing gives to its sales into data centres. That's where the training and inference work we just walked through happens, at the scale of whole buildings.

Second, software. [Pause] NVIDIA's filing says over 7.5 million developers use CUDA and its other software tools. So switching chips can also mean switching tools, skills and code.

Think of CUDA as a working language. Years of code, training courses and hiring get built around it. A rival chip may be fast, but a company also has to weigh the cost of moving.

[Pause] Third, complete systems. NVIDIA sells more than single chips. HUMAIN announced a supercomputer built on Grace Blackwell, NVIDIA's own line of AI systems.

That supercomputer also includes NVIDIA's InfiniBand networking, the links that let thousands of chips work as one machine. A complete system means the buyer gets chips, links and software from one supplier.

The same filing lists risks. [Pause] Two direct customers made up 22 and 14 per cent of fiscal 2026 revenue, and the filing doesn't name them. In plain words, a big share of sales depends on a few very large buyers. [Pause] NVIDIA doesn't make its own wafers, the silicon discs that chips are cut from. It relies on contract chip factories such as TSMC and Samsung. [Pause] And as of the filing, made in February 2026, US licensing rules covered exports of some of its chips.

[Section: What this means in our region]

Finally, what this means across the Gulf, Türkiye and Africa.

[Pause] In May 2025, HUMAIN announced a first phase of 18,000 NVIDIA GB300 chips, with AI factories of up to 500 megawatts over five years. A megawatt is a measure of electrical power.

The announcement says the full plan uses several hundred thousand NVIDIA GPUs over those five years.

In Abu Dhabi, G42 announced Stargate UAE in May 2025, with NVIDIA systems. [Pause] At announcement, the first 200 megawatts was expected to go live in 2026.

[Pause] G42 says Stargate UAE is a one-gigawatt cluster, built with partners including OpenAI, Oracle, NVIDIA, SoftBank and Cisco. A gigawatt is a thousand megawatts. [Pause] It sits inside a five-gigawatt UAE-US AI Campus in Abu Dhabi.

[On-Screen Text: Stargate UAE: 1 GW cluster in a 5 GW campus (G42, May 2025)]

In Qatar, Ooredoo launched an AI cloud on NVIDIA GPUs in July 2025. [Pause] CNBC reported in 2024 that Ooredoo's deal covered 26 data centres, from Qatar and Kuwait to Algeria and Tunisia.

Ooredoo calls it a sovereign AI cloud, hosted in its own local data centres in Qatar. Sovereign here means the computing sits inside the country. Ooredoo names energy, finance, logistics and healthcare as the sectors it serves. CNBC called the deal NVIDIA's first large-scale entry into the Middle East.

[Pause] In South Africa, Cassava Technologies says it runs an NVIDIA-powered AI factory and rents out GPU capacity to local firms. That's the realistic route for most companies: renting, not buying.

Cassava calls this GPU-as-a-service: a firm pays to use the chips, while Cassava owns and runs them. It says it plans to expand to Nigeria, Kenya, Egypt and Morocco. And its first offer starts with Swahili language models.

[Pause] And in Türkiye, the national research network TÜBİTAK ULAKBİM added 192 NVIDIA GPUs in 2025. It says its supercomputer climbed from 266th to 145th place on the TOP500 list of supercomputers.

That climb came between the June and November 2025 lists. The system already ran on NVIDIA's H100 chips in 2024. The 2025 addition was the newer H200, for AI and data-heavy research.

[On-Screen Text: HUMAIN · Stargate UAE · Ooredoo · Cassava · TÜBİTAK ULAKBİM]

NVIDIA's filing says the US licence rules it mentions cover exports of some chips to country groups that include Saudi Arabia and the UAE. [Pause] Ooredoo told CNBC in 2024 that its deal complied with all US regulations.

[Pause] Many of these are announced plans. Our series "AI in the Gulf" covers the region's build-out in depth.

[On-Screen Text: Wissam's view]

This next part is my personal view, and nothing here is investment advice. [Pause] It means a lot to me to see Saudi Arabia, Abu Dhabi and Qatar on this map. [Pause] But in enterprise software, I've learned the chip is rarely the first question. The job is. [Pause] Are you training models, running them, or putting AI on staff laptops? Then three plain questions for any vendor. Which chip actually serves my workload? Can my models move if I change provider? And where does the power come from? [Pause] Google says power, not just chip supply, is a binding constraint. [Pause] So here's my question: will our region's real advantage be the chips it buys, or the electricity behind them? Tell me in the comments.

[Section: The bottom line]

Three things to remember.

One: the CPU is the generalist, our professor. It still runs and coordinates everything.

[Pause] Two: the others are specialists. The GPU is the hall of assistants, built for parallel maths. The TPU is the mark-reading machine, rented only through Google Cloud. The NPU is the desk scanner, saving power on your laptop or phone.

[Pause] Three: NVIDIA sits at the centre because of demand, its CUDA software and complete systems. Its own filing also lists real risks: a few big customers, outside factories and export licences.

[Pause 2s]

Next in AI Explained: what is a large language model? We'll unpack parameters, tokens and model size, in plain words. Every one of these chips is busy running them.

If this helped, please like the video. Then subscribe, and tell me in the comments which chip your budget is paying for.
