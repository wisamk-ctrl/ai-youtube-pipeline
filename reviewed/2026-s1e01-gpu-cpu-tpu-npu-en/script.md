[On-Screen Text: CPU · GPU · TPU · NPU]

[Face]
Four chips, four sets of initials: CPU, GPU, TPU and NPU. [Pause]
[Visual: stock glowing microchips on a circuit board, animation]
By the end, you'll know which chip does what, why NVIDIA sits at the centre, and which one your budget really pays for.

[Pause]

[Face]
Hi everyone, welcome to AI This Week. I'm Wissam Kishek.
[Visual: stock Middle East at night seen from orbit, dawn limb]
I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Visual: title The series: AI Explained]
This episode opens the series AI Explained: episodes on the ideas behind AI, in plain language.
[Visual: list In this series, after the chips | What an LLM is | Training vs inference | Open vs closed models | AI agents | Hallucinations | RAG and fine-tuning]
Today: the chips. Still to come: what an LLM is, training versus inference, open and closed models, AI agents, hallucinations, and RAG and fine-tuning.
[Visual: stock trainees at laptops from behind, glowing agent graph above desks]
Links to the other episodes in the series will be in the description below, one by one, along with a link to our weekly AI news episodes.

[Pause]

[Section: The CPU, the generalist]

[Visual: title Part 1 of 7: The CPU, the generalist]
Part one: the CPU, the generalist.

[Visual: stock processor chip on motherboard close-up]
CPU stands for central processing unit. Arm, a company that designs processors, calls it "the core engine of a computing system".
[Visual: stock circuit board macro]
It's often called the brain of a device. It does the calculations, follows the instructions and manages the flow of data.

[Visual: stock digital data flow]
How does it actually work? Arm describes a loop the CPU repeats without stopping.
[Visual: list The CPU loop | Fetch | Decode | Execute | Store]
It fetches an instruction. It decodes it, meaning it works out what is being asked.
[Visual: stock binary code scrolling on screen]
It executes it. Then it stores the result, and fetches the next one.

[On-Screen Text: Fetch · Decode · Execute · Store (Arm)]

[Visual: stock microprocessor die macro, gold light]
So the CPU is a generalist. It handles almost any task, one step after another, very quickly.

[Pause]
[Visual: source d5bb9e31ee]
It's also the oldest of our four. Google says CPUs were invented in the late 1950s, and GPUs came along in the late 1990s.
[Visual: stock circuit traces animation, gold light]
Google calls these chips "progressively more specialized". Each newer one gives up some flexibility to go faster at fewer kinds of work.

[Pause]
[Visual: source 605c77ab4e]
Why is the CPU so flexible? NVIDIA's programming guide explains where it spends its effort.
[Visual: stock transistor microchip macro]
Every chip has a fixed budget of transistors, the tiny electronic switches that do the work.
[Visual: title CPU: caching and flow control]
A CPU spends more of that budget on caching and flow control.

[Visual: stock computer memory modules close-up]
A cache is a small, fast memory right beside the processor, so the data it needs is close at hand.
[Visual: stock network nodes branching animation]
Flow control means deciding what to do next, often based on the last result.
[Visual: stock hands typing on a laptop keyboard]
That makes the CPU good at if-this-then-that work: checking a login, applying a business rule, choosing the next step.

[Visual: stock artificial intelligence digital brain animation]
Does AI still need it? Yes. Arm says that in AI work, the CPU coordinates inference and data pipelines.
[Visual: title Training: teaching a model from data]
Training means teaching a model from data.
[Visual: title Inference: using the trained model]
Inference means using the trained model to produce an answer. [Pause]
[Visual: stock macro of AI accelerator die, memory stacks, gold capacitors]
The CPU works alongside accelerators, chips built to do one kind of work faster.
The accelerators get the headlines, but a CPU is still coordinating the work.

[Pause]
[Visual: title Myth: AI makes the CPU obsolete]
A common misconception is that AI makes the CPU obsolete. It doesn't.
[Visual: title Google's own CPU: Axion]
Even Google, which builds its own AI chips, has also announced its own CPU, called Axion.

[Pause]
[Visual: title Our running picture: marking exams]
Here's a picture to keep in mind.
[Visual: number 10,000 | exam papers to mark]
Imagine a mountain of 10,000 exam papers to mark.
[Visual: stock single chip on a green circuit board]
The CPU is one brilliant professor, marking them one at a time. Fast, and able to judge any question. But still one person.

[On-Screen Text: CPU = one brilliant professor]

[Section: The GPU, thousands of hands]

[Visual: title Part 2 of 7: The GPU, thousands of hands]
Part two: the GPU, thousands of hands.

[Visual: stock graphics card close-up]
This is the chip that powered the AI boom: the GPU, or graphics processing unit. [Pause]
[Visual: stock 3D rendering computer graphics animation]
NVIDIA, the chip company at the centre of this story, says the GPU was born as a special-purpose processor for 3D graphics, and that it invented the GPU in 1999.

[Pause]
[Visual: stock single line of data flowing on a circuit, animation]
Here's the key difference, in NVIDIA's own words. A CPU runs a sequence of steps, called a thread, as fast as possible.
[Visual: title CPU: a few tens of threads]
It can run a few tens of these threads side by side. [Pause]
[Visual: number Thousands | of threads a GPU runs in parallel]
A GPU is built to run thousands of threads in parallel.
[Visual: stock thousands of glowing data streams animation]
It gives up speed on any single task to get far more work done in total.

[On-Screen Text: CPU: a few tens of threads · GPU: thousands (NVIDIA)]

[Pause]
[Visual: stock integrated circuit under bright light, macro]
Remember the transistor budget. NVIDIA says a GPU spends it the other way round.
[Visual: title GPU: arithmetic over cache and control]
More goes on data processing, the parts that actually do the arithmetic. Less goes on cache and flow control.
[Visual: stock rows of glowing processor cores animation]
So a GPU is weaker at decisions, and far stronger at volume.

[On-Screen Text: CPU: cache and control · GPU: arithmetic (NVIDIA)]

[Pause]
[Visual: stock glowing grid lattice animation]
Why does AI care? Google says the models that suit its own AI chips are "dominated by matrix computations".
[Visual: title Matrix = a grid of numbers]
A matrix is just a big grid of numbers, multiplied by other grids, over and over.
[Visual: stock digital data blocks repeating animation]
It's the same simple step, repeated enormous numbers of times. Many hands beat one genius.

[Visual: stock neural network animation]
Where do those grids come from? Google says machine learning keeps its data in structures called tensors, which are grids of numbers.
[Visual: stock holographic data cube animation]
The words a model reads, and what it has learned, are all held that way.
[Visual: stock digital computation animation, blue]
So producing an answer is mostly multiplying grids together.

[Pause]
[Visual: title Myth: a GPU is just a faster CPU]
That also clears up a common mistake. A GPU is not simply a faster CPU.
[Visual: stock chain of linked nodes animation]
Give it one long chain of decisions, each depending on the last, and the professor still wins.
[Visual: stock many small processors working in parallel animation]
The GPU only shines when the same step can be split across thousands of hands.

[Pause]
[Visual: title Two turning points for the GPU]
Two moments turned graphics chips into AI chips.
[Visual: stock programmer typing code on a laptop]
In 2006, NVIDIA launched CUDA, software that lets programmers use the GPU for almost any computing, not just graphics. [Pause]
[Visual: stock computer vision object detection animation]
Then in 2012, a model called AlexNet won ImageNet, an image recognition contest. NVIDIA says AlexNet was trained on NVIDIA GPUs.

[Visual: stock code on screen close-up]
NVIDIA's guide says CUDA was built so that any computing workload could use the GPU's throughput.
[Visual: title Throughput = total work done]
Throughput means how much work gets done in total, not how fast one task finishes. That one idea is the whole GPU story.

[On-Screen Text: GPU 1999 · CUDA 2006 · AlexNet 2012 (NVIDIA)]

[Pause]
[Visual: number 5,000 | teaching assistants in our exam-hall picture]
Back to our exam papers. The GPU is a hall of 5,000 teaching assistants.
[Visual: stock rows of identical processing cores animation]
Each takes two papers and marks the same simple question. None is as clever as the professor. But the pile is done in minutes.

[Pause]
[Visual: list Gulf groups on NVIDIA chips | HUMAIN | G42 | Ooredoo]
In our region, three groups have announced projects built on these chips: HUMAIN, majority-owned by Saudi Arabia's Public Investment Fund; the Abu Dhabi technology group G42; and Qatar's Ooredoo Group.
[Visual: title Which chip for which job?]
We'll come back to them in the last chapter. [Pause] So which chip for which job?
[Visual: list Google's rule of thumb | CPU: quick prototypes | GPU: custom models | TPU: long training]
Google's own rule of thumb: CPUs for quick prototypes and simple models. GPUs for models with many custom steps. [Pause]
[Visual: stock AI accelerator chip in a server, close-up]
And its own TPUs, which we meet next, for big, matrix-heavy models that train for weeks or months.

[On-Screen Text: CPU: prototypes · GPU: custom models · TPU: weeks-long training (Google)]

[Section: TPU and NPU, the specialists]

[Visual: title Part 3 of 7: TPU and NPU, the specialists]
Part three: TPU and NPU, the specialists.

[Visual: stock specialized AI chip animation, circuit glow]
Two chips built for AI and little else.

[Pause]
[Visual: title TPU: rented, not sold]
You can't buy a TPU. TPU means tensor processing unit, and Google says they sit only in its data centres.
[Visual: stock cloud computing network animation]
Customers rent them through Google Cloud. [Pause]
[Visual: title ASIC: a chip built for one job]
Google calls the TPU an application-specific integrated circuit. In plain words, a chip designed for one kind of job.

[Visual: stock abstract three-dimensional grid animation]
And the "tensor" in the name is those grids of numbers again. So a tensor processing unit is, quite literally, a processor for grids of numbers.

[Pause]
[Visual: stock rows of servers in a data centre hall]
Why build one? Google says that in 2013, it realised growing AI demand "could require us to double the number of data centers we operate". [Pause]
[Visual: number 15 months | to design, build and deploy the first TPU]
So it designed, built and deployed the TPU in 15 months.

[Visual: stock person talking to a smartphone]
Google has also put the worry in everyday terms. If every user talked to Google for three minutes a day, it would need to double the computers in its data centres.

[Pause]
[Visual: stock chip clock signal pulses animation]
What did specialising buy? A chip runs to an internal clock, and each tick is one beat of work.
[Visual: title Operations per clock tick]
In Google's 2017 description, a CPU managed a few operations per tick. A GPU managed tens of thousands. [Pause] The first TPU managed hundreds of thousands.

[On-Screen Text: Per clock tick: CPU a few · GPU 10,000s · TPU 100,000s (Google, 2017)]

[Pause]
[Visual: number 15 to 30 times | faster than the CPUs and GPUs of its day]
Google also says its first TPU was 15 to 30 times faster than the CPUs and GPUs of its day. [Pause]
[Visual: number 30 to 80 times | more work for each watt of power]
On energy, it claimed 30 to 80 times more work for each watt of power.
[Visual: stock vintage computer hardware close-up]
Those are Google's own figures from 2017, against chips of that time. Treat them as history, not a current comparison.

[On-Screen Text: First TPU: 15-30x faster, 30-80x per watt (Google's 2017 figures)]

[Visual: list Printing picture | CPU: a letter | GPU: a line | TPU: the whole page]
Google uses a printing picture. A CPU prints a letter at a time. A GPU, a line. A TPU, the whole page.

[On-Screen Text: CPU: a letter · GPU: a line · TPU: a page (Google's comparison)]

[Pause]
[Visual: stock AI language model visualisation, glowing nodes]
Google says frontier models, including its Gemini and Claude from the AI company Anthropic, train and run on TPUs. [Pause]
[Visual: number one million | TPUs Anthropic plans to access]
In November 2025, Google said Anthropic plans to access up to one million TPUs. So GPUs are not the only route, even for the biggest AI builders.

[On-Screen Text: Anthropic: up to 1 million TPUs (Google, Nov 2025)]

[Pause]
[Visual: source e24c3b97e9]
Then in April 2026, Google announced its eighth generation as two chips: TPU 8t for training, and TPU 8i for inference.

[Visual: stock giant amber training pod beside cyan request-lit inference cabinets]
Why split one generation into two chips? Training is a long effort of learning from data. Inference is answering a steady stream of questions, quickly and cheaply. [Pause]
[Visual: number up to twice | the performance per watt of Ironwood]
Google says both new chips deliver up to twice the performance per watt of the previous generation, called Ironwood.

[Pause]
[Visual: title TPU limits: decisions and precision]
The catch: Google says TPUs don't suit lots of if-this-then-that decisions, or high-precision arithmetic.
[Visual: stock high-speed data processing animation]
In our exam hall, the TPU is an optical mark-reading machine, built only for multiple-choice sheets. Very fast at that. No help with essays.

[Pause]
[Visual: source e3cf5bde4c]
The NPU, or neural processing unit, lives closer to you. AWS, Amazon's cloud business, calls it "a specialized processor for machine learning inference". [Pause]
[Visual: list NPU examples | Apple Neural Engine | Qualcomm Hexagon NPU | Intel AI Boost]
AWS lists Apple's Neural Engine, Qualcomm's Hexagon NPU and Intel's AI Boost as examples in phones and laptops.

[Visual: stock cloud servers rack lights close-up]
AWS also gives a cloud example, its own Inferentia chip. So the word NPU describes the job, inference, more than the place it sits.
[Visual: title NPUs augment, not replace]
And AWS says NPUs are meant "to augment" CPUs and GPUs, not to replace them.

[Pause]
[Visual: stock mobile chip close-up on a circuit board]
Qualcomm, whose Hexagon NPU we just met, compares the choice to picking the right tool from a toolbox.
[Visual: stock streaming data lines animation, parallel lanes]
The CPU takes sequential control and anything that needs an instant response. The GPU takes streaming parallel data, such as graphics.
[Visual: stock smartphone chip animation]
The NPU takes the core AI maths, at low power.

[On-Screen Text: CPU: control · GPU: parallel data · NPU: AI maths (Qualcomm)]

[Pause]
[Visual: source 1f7c14b773]
Microsoft says an NPU handles machine learning calculations "while using far less power" than a CPU or GPU.
[Visual: stock thin laptop open on a desk, screen glow]
It says AI that once needed computing worth thousands of dollars can now run on devices costing hundreds. [Pause]
[Visual: stock small edge box, 2U server and big GPU chassis on bench]
Small models run on the NPU, while large ones still need the cloud.
[Visual: stock office worker using a laptop]
The NPU is the battery-powered scanner on the teacher's desk. It handles the daily quizzes without sending them to the central office.

[Visual: source 5d5e10a1da]
There's a trade-off hidden in that low power. Microsoft says many NPUs only handle lower-precision whole-number maths, such as eight-bit.
[Visual: title Quantizing: convert the model first]
So a model has to be converted first, a step called quantizing. [Pause]
[Visual: stock data compression animation, blocks shrinking]
In plain words, each number is stored with less detail, a bit like rounding prices to the nearest dirham. The model gets smaller and faster, but less exact.

[Pause]
[Visual: stock laptops on a meeting table, office]
One practical point if you buy laptops for staff. NPUs are rated in TOPS, trillions of operations per second. [Pause]
[Visual: number 40 TOPS | Microsoft's NPU bar for a Copilot+ PC]
Microsoft's bar for a Copilot Plus PC is an NPU of more than 40 TOPS. That's Microsoft's own threshold, and it may change.

[On-Screen Text: Copilot+ PC: NPU above 40 TOPS (Microsoft)]

[Visual: list Copilot+ PC chips | Qualcomm | Intel | AMD]
Microsoft says many Windows AI features need that NPU, and that the chips in these PCs come from Qualcomm, Intel and AMD.

[Visual: title TOPS isn't the only number]
But AWS warns TOPS shouldn't be your only number. It depends on how detailed each calculation is, eight-bit or four-bit, for example. [Pause]
[Visual: stock two different microchips side by side, macro]
And a model compiled for one vendor's NPU usually won't run on another's. [Pause]
[Visual: stock stack of new laptops on a table]
For companies here, TPUs mean renting from Google Cloud, while NPUs arrive in the laptops on your next purchase order.

[Section: One project, four chips]

[Visual: title Part 4 of 7: One project, four chips]
Part four: one project, four chips.

[Visual: stock CPU, GPU, TPU and phone NPU chips on lab bench]
Let's see how they fit together.

[Pause]
[Visual: stock Drone over a Gulf corniche at blue hour]
Picture a made-up bank in Dubai building an AI assistant for its call centre.

[Visual: stock engineers and sales team at a long table, laptops, wall screen of node diagrams, dusk]
Step one, the prototype. A small team tests whether the idea works at all.
[Visual: stock single rack server with blinking lights]
Google's rule of thumb says CPUs suit quick prototypes and simple models. So the first weeks may need nothing more than ordinary servers.

[Pause]
[Visual: title Step two: adapting a model]
Step two, adapting a model. Say the bank teaches an existing model about its own products and its customers' questions.
[Visual: stock macro of liquid-cooled server blade, glass coolant tubes, amber and cyan]
That is training work: heavy, parallel matrix maths, over and over.
[Visual: stock remote servers connected over the internet, animation]
This is where GPUs, or Google's TPUs, come in. For most companies that means renting capacity from a cloud provider, not buying chips.

[Pause]
[Visual: stock empty marble bank hall at night, one terminal glowing]
Step three, going live. Now every customer question is inference.
[Visual: stock receipt printer beside server rack feeding blank paper onto a floor pile]
The model answers, around the clock, and speed and cost per answer start to matter most.
[Visual: stock server blade being installed in a rack]
GPUs do this work, and Google built TPU 8i for exactly this job.

[Visual: stock data pipeline animation, glowing connected nodes]
And the CPU is still there. Arm's point applies: it coordinates the pipeline. It fetches the customer's record, passes the question to the accelerator, and logs the answer.

[Pause]
[Visual: stock open laptop on a desk in a bright office]
Step four, the staff. The branch teams get new laptops with NPUs. As we saw, small models can run on the NPU itself.
[Visual: title Small task: the laptop · Main assistant: the data centre]
So a small task can stay on the laptop, while the main assistant runs in the data centre.

[On-Screen Text: Prototype: CPU · Train and serve: GPU or TPU · Laptops: NPU]

[Pause]
[Visual: stock four microchips arranged on a board, glowing]
One project, four chips, each doing the job it was built for.
[Visual: stock rows of accelerator cards inside a server]
And steps two and three, the accelerators in the data centre, are where one company comes in.

[Section: Why NVIDIA sits at the centre]

[Visual: title Part 5 of 7: Why NVIDIA sits at the centre]
Part five: NVIDIA, at the centre.

[Visual: source ad29d763f4]
So why does one GPU maker sit at the centre of all this? NVIDIA's own annual filing points to three reasons.

[On-Screen Text: Explainer only. This is not investment advice.]

[Visual: stock cold aisle between server racks, cyan and magenta LED strips, haze]
First, demand. NVIDIA's fiscal year runs ahead of the calendar, and fiscal 2026 ended in January 2026. [Pause]
[Visual: number 47.5 billion dollars | Data Center revenue, fiscal 2024]
In fiscal 2024, its Data Center revenue was 47.5 billion dollars.
[Visual: number 193.7 billion dollars | Data Center revenue, fiscal 2026]
In fiscal 2026, it reached 193.7 billion dollars.

[On-Screen Text: NVIDIA Data Center revenue: FY2024 $47.5bn · FY2025 $115.2bn · FY2026 $193.7bn (year ended 25 Jan 2026). Source: NVIDIA 10-K]

[Visual: title Data Center = sales into data centres]
Data Center is the name NVIDIA's filing gives to its sales into data centres.
[Visual: stock wide aerial of a data centre building]
That's where the training and inference work we just walked through happens, at the scale of whole buildings.

Second, software. [Pause]
[Visual: number 7.5 million | developers use CUDA and NVIDIA's software tools]
NVIDIA's filing says over 7.5 million developers use CUDA and its other software tools.
[Visual: stock code editor on a bright monitor, close-up]
So switching chips can also mean switching tools, skills and code.

[Visual: title CUDA: a working language]
Think of CUDA as a working language. Years of code, training courses and hiring get built around it.
[Visual: stock chip on circuit board, golden light, slow pan]
A rival chip may be fast, but a company also has to weigh the cost of moving.

[Pause]
[Visual: stock supercomputer cluster, rows of cabinets, bright lights]
Third, complete systems. NVIDIA sells more than single chips.
[Visual: source f7e66de6d9]
HUMAIN announced a supercomputer built on Grace Blackwell, NVIDIA's own line of AI systems.

[Visual: stock fiber optic cables glowing]
That supercomputer also includes NVIDIA's InfiniBand networking, the links that let thousands of chips work as one machine.
[Visual: list One supplier | Chips | Links | Software]
A complete system means the buyer gets chips, links and software from one supplier.

[Visual: title Risks listed in the filing]
The same filing lists risks. [Pause]
[Visual: number 22 and 14 per cent | of fiscal 2026 revenue, from two direct customers]
Two direct customers made up 22 and 14 per cent of fiscal 2026 revenue, and the filing doesn't name them.
[Visual: title A few buyers, a big share of sales]
In plain words, a big share of sales depends on a few very large buyers. [Pause]
[Visual: stock silicon wafer in a cleanroom, manufacturing]
NVIDIA doesn't make its own wafers, the silicon discs that chips are cut from. It relies on contract chip factories such as TSMC and Samsung. [Pause]
[Visual: stock cased gold chips at control gate, cyan lanes open, orange lane shuttered]
And as of the filing, made in February 2026, US licensing rules covered exports of some of its chips.

[Section: What this means in our region]

[Visual: title Part 6 of 7: What this means in our region]
Part six: our region.

[Visual: stock museum relief model of Arabian Peninsula, Gulf capitals linked by light]
What does all this mean across the Gulf, Türkiye and Africa?

[Pause]
[Visual: number 18,000 | NVIDIA GB300 chips in HUMAIN's first phase]
In May 2025, HUMAIN announced a first phase of 18,000 NVIDIA GB300 chips, with AI factories of up to 500 megawatts over five years.
[Visual: stock high-voltage transmission towers at sunset]
A megawatt is a measure of electrical power.

The announcement says the full plan uses several hundred thousand NVIDIA GPUs over those five years.

[Visual: source f2a13ffab4]
In Abu Dhabi, G42 announced Stargate UAE in May 2025, with NVIDIA systems. [Pause]
[Visual: number 200 megawatts | first Stargate UAE capacity, expected live in 2026]
At announcement, the first 200 megawatts was expected to go live in 2026.

[Pause]
[Visual: list Stargate UAE partners | OpenAI | Oracle | NVIDIA | SoftBank | Cisco]
G42 says Stargate UAE is a one-gigawatt cluster, built with partners including OpenAI, Oracle, NVIDIA, SoftBank and Cisco.
[Visual: title One gigawatt = a thousand megawatts]
A gigawatt is a thousand megawatts. [Pause]
[Visual: stock large campus under construction, aerial]
It sits inside a five-gigawatt UAE-US AI Campus in Abu Dhabi.

[On-Screen Text: Stargate UAE: 1 GW cluster in a 5 GW campus (G42, May 2025)]

[Visual: stock AI cloud servers with blue LEDs]
In Qatar, Ooredoo launched an AI cloud on NVIDIA GPUs in July 2025. [Pause]
[Visual: source 2d031bee6f]
CNBC reported in 2024 that Ooredoo's deal covered 26 data centres, from Qatar and Kuwait to Algeria and Tunisia.

[Visual: stock server hall interior, wide shot]
Ooredoo calls it a sovereign AI cloud, hosted in its own local data centres in Qatar.
[Visual: stock concrete vault blast door opens onto caged server racks]
Sovereign here means the computing sits inside the country.
[Visual: list Ooredoo's sectors | Energy | Finance | Logistics | Healthcare]
Ooredoo names energy, finance, logistics and healthcare as the sectors it serves.
[Visual: stock digital world network map animation]
CNBC called the deal NVIDIA's first large-scale entry into the Middle East.

[Pause]
[Visual: stock AI factory server hall interior]
In South Africa, Cassava Technologies says it runs an NVIDIA-powered AI factory and rents out GPU capacity to local firms.
[Visual: stock network switch with cables, close-up]
That's the realistic route for most companies: renting, not buying.

[Visual: stock server rack with network cables, shallow focus]
Cassava calls this GPU-as-a-service: a firm pays to use the chips, while Cassava owns and runs them.
[Visual: list Cassava expansion | Nigeria | Kenya | Egypt | Morocco]
It says it plans to expand to Nigeria, Kenya, Egypt and Morocco. And its first offer starts with Swahili language models.

[Pause]
[Visual: number 192 | NVIDIA GPUs added in 2025]
And in Türkiye, the national research network TÜBİTAK ULAKBİM added 192 NVIDIA GPUs in 2025.
[Visual: stock research lab supercomputer racks]
It says its supercomputer climbed from 266th to 145th place on the TOP500 list of supercomputers.

[Visual: title TOP500 climb in 2025]
That climb came between the June and November 2025 lists.
[Visual: stock research computing hardware close-up, blue light]
The system already ran on NVIDIA's H100 chips in 2024. The 2025 addition was the newer H200, for AI and data-heavy research.

[On-Screen Text: HUMAIN · Stargate UAE · Ooredoo · Cassava · TÜBİTAK ULAKBİM]

[Visual: gulfmap Export licence rules | Saudi Arabia | UAE]
NVIDIA's filing says the US licence rules it mentions cover exports of some chips to country groups that include Saudi Arabia and the UAE. [Pause]
[Visual: title Ooredoo: deal complied with US rules]
Ooredoo told CNBC in 2024 that its deal complied with all US regulations.

[Pause]
[Visual: title Many are announced plans]
Many of these are announced plans.

[On-Screen Text: Wissam's view]

[Visual: title My view, not investment advice]
This next part is my personal view, and nothing here is investment advice. [Pause]
[Visual: gulfmap NVIDIA projects | Saudi Arabia | Abu Dhabi | Qatar]
It means a lot to me to see Saudi Arabia, Abu Dhabi and Qatar on this map. [Pause]
[Visual: stock team meeting in an office]
But in enterprise software, I've learned the chip is rarely the first question. The job is. [Pause]
[Visual: list Three jobs | Training models | Running them | AI on laptops]
Are you training models, running them, or putting AI on staff laptops?
[Visual: title Three questions for any vendor]
Then three plain questions for any vendor.
[Visual: list Vendor questions | Which chip fits? | Can models move? | Where's the power from?]
Which chip actually serves my workload? Can my models move if I change provider? And where does the power come from? [Pause]
[Visual: stock aerial desert AI data-centre campus at golden hour, pylons, solar]
Google says power, not just chip supply, is a binding constraint. [Pause]
[Visual: stock low drone pass over desert solar trackers, power line, data-centre horizon]
So here's my question: will our region's real advantage be the chips it buys, or the electricity behind them? Tell me in the comments.

[Section: The bottom line]

[Visual: title Part 7 of 7: The bottom line]
And the last part: the bottom line.

[Visual: list Three takeaways | CPU: the generalist | Others: specialists | NVIDIA: the centre]
Three things to remember.

One: the CPU is the generalist, our professor. It still runs and coordinates everything.

[Pause]
[Visual: stock GPU chip close-up, gold light]
Two: the others are specialists. The GPU is the hall of assistants, built for parallel maths.
[Visual: stock cloud server hall, cool light]
The TPU is the mark-reading machine, rented only through Google Cloud.
[Visual: stock smartphone and laptop together on a desk]
The NPU is the desk scanner, saving power on your laptop or phone.

[Pause]
[Visual: list Why NVIDIA | Demand | CUDA software | Complete systems]
Three: NVIDIA sits at the centre because of demand, its CUDA software and complete systems.
[Visual: list Filing risks | A few big customers | Outside factories | Export licences]
Its own filing also lists real risks: a few big customers, outside factories and export licences.

[Pause 2s]

[Visual: title AI Explained: the series]
This episode is part of our series, AI Explained. You'll find the whole series on the channel.
[Face]
If this helped, please like the video. Then subscribe, and tell me in the comments which chip your budget is paying for.
