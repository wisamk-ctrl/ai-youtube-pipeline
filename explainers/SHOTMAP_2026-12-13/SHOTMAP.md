# B-roll shot map: the 19 explainer episodes

Built 2026-12-13 from `reviewed/2026-s*e*-en/script.md` (the Arabic twins in the folders without `-en` share the same structure, so the map applies to both). `plan.json` has no sections or shots in any of the 19 folders, so beats are taken from the scripts: one beat per spoken paragraph, grouped under its `[Section: …]`. The library is the 44 clips in `broll/catalog.yaml` plus the 14 Blender scenes in `broll3d/` not yet catalogued (57 distinct clips; `chip-export-gate` has a v2 code master now and a v3 Blender master on the way).

**The fit rule.** A clip is listed only when it connects to that paragraph's own sentence (house rule, `CLAUDE.md` and `config/visual_standard.md`), and never where the clip's `avoid` says it must not go. A line that is a script analogy is marked CARD: the house rule says an analogy is not filmed literally. Where a clip fits only part of a paragraph, the reason names the sentence to cut on.

**Legend.** `CLIP` = a library clip fits (first one is the best). `GAP` = nothing in the library fits; the ideal missing visual follows. `CARD` = face at the open or sign-off, a recap heading, an opinion or disclaimer heading, or a script analogy: a title or number card, not B-roll.

Marks on clips: **†** the explainers' `paper` theme skips this clip today (it is a code clip on the violet ground, or its key contains "violet"; `library_violet` in `pipeline/post/visual_assets.py`), so it fits but would not be offered until that changes. **‡** a Blender scene rendering tonight, not yet in the catalogue. **§** `by_key_only`: the director must ask for it by its key. The pipeline uses each clip **at most once an episode**; "(already used above)" marks a beat whose listed clips were all placed on an earlier beat of the same episode.

## Coverage

B-roll beats = all beats minus CARD beats. "Fits" = beats with at least one fitting clip. "Usable today" = fits with a clip the paper theme offers now (no †/‡). "Placeable" = fits after the one-use-per-episode rule.

| Episode | Beats | CARD | B-roll beats | Fits | Coverage | Usable today | Placeable |
|---|---|---|---|---|---|---|---|
| s1e01 | 77 | 8 | 69 | 35 | 51% | 35% | 17% |
| s1e02 | 81 | 7 | 74 | 30 | 41% | 0% | 11% |
| s1e03 | 78 | 6 | 72 | 32 | 44% | 14% | 17% |
| s1e04 | 82 | 6 | 76 | 23 | 30% | 5% | 11% |
| s1e05 | 85 | 8 | 77 | 31 | 40% | 0% | 6% |
| s1e06 | 83 | 7 | 76 | 14 | 18% | 0% | 7% |
| s1e07 | 85 | 10 | 75 | 22 | 29% | 0% | 9% |
| s2e01 | 52 | 5 | 47 | 14 | 30% | 6% | 17% |
| s2e02 | 58 | 6 | 52 | 10 | 19% | 12% | 13% |
| s2e03 | 49 | 5 | 44 | 15 | 34% | 20% | 18% |
| s2e04 | 73 | 6 | 67 | 26 | 39% | 10% | 18% |
| s2e05 | 88 | 6 | 82 | 34 | 41% | 30% | 13% |
| s2e06 | 90 | 6 | 84 | 12 | 14% | 1% | 5% |
| s2e07 | 62 | 6 | 56 | 14 | 25% | 9% | 14% |
| s3e01 | 84 | 9 | 75 | 18 | 24% | 1% | 11% |
| s3e02 | 61 | 7 | 54 | 13 | 24% | 13% | 17% |
| s3e03 | 77 | 9 | 68 | 24 | 35% | 7% | 7% |
| s3e04 | 46 | 5 | 41 | 5 | 12% | 5% | 7% |
| s3e05 | 73 | 6 | 67 | 7 | 10% | 7% | 3% |
| **Series 1: AI Explained** | 571 | 52 | 519 | 187 | **36%** | 7% | 11% |
| **Series 2: AI in the Gulf** | 472 | 40 | 432 | 125 | **29%** | 13% | 13% |
| **Series 3: AI for Decision-Makers** | 341 | 36 | 305 | 67 | **22%** | 7% | 9% |
| **All 19** | 1384 | 128 | 1256 | 379 | **30%** | 9% | 11% |


## s1e01: GPU, CPU, TPU, NPU: what's the difference, and why NVIDIA is worth so much

`reviewed/2026-s1e01-gpu-cpu-tpu-npu-en/` (Arabic: `reviewed/2026-s1e01-gpu-cpu-tpu-npu/`). Series 1, AI Explained. **35 of 69 B-roll beats covered (51%)**; 24 usable today; 12 placeable once-per-episode; 34 gaps; 8 CARD.


**Cold open**

- [0] "Four chips, four sets of initials: CPU, GPU, …" · CLIP `chip-family-bench`: shows the four chip types side by side that the line compares
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**The CPU, the generalist**

- [2] "CPU stands for central processing unit. Arm, a …" · CLIP `gpu-die-traces`† + `chip-family-bench`: work sweeping across thousands of cores, as the line explains
- [3] "How does it actually work? Arm describes a …" · CLIP `gpu-die-traces`†: the fetch-decode-execute loop: signals racing along the chip wiring (already used above)
- [4] "So the CPU is a generalist. It handles …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [5] "It's also the oldest of our four. Google …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [6] "Why is the CPU so flexible? NVIDIA's programming …" · CLIP `gpu-chip-macro` + `gpu-die-traces`†: the transistor budget: die area spent on cores and memory
- [7] "A cache is a small, fast memory right …" · CLIP `gpu-chip-macro`: cache is memory right beside the processor: memory stacks around the die (already used above)
- [8] "Does AI still need it? Yes. Arm says …" · CLIP `chip-family-bench`: the CPU working alongside accelerators (already used above)
- [9] "A common misconception is that AI makes the …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [10] "Here's a picture to keep in mind. Imagine …" · CARD

**The GPU, thousands of hands**

- [11] "Next, the chip that powered the AI boom: …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [12] "Here's the key difference, in NVIDIA's own words. …" · CLIP `gpu-die-traces`† + `chip-family-bench`: thousands of threads in parallel across cores (already used above)
- [13] "Remember the transistor budget. NVIDIA says a GPU …" · CLIP `gpu-die-traces`†: work sweeping across thousands of cores, as the line explains (already used above)
- [14] "Why does AI care? Google says the models …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [15] "Where do those grids come from? Google says …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [16] "That also clears up a common mistake. A …" · CLIP `chip-family-bench`: a GPU is not a faster CPU: two different chips side by side (already used above)
- [17] "Two moments turned graphics chips into AI chips. …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [18] "NVIDIA's guide says CUDA was built so that …" · CLIP `gpu-die-traces`†: throughput: work sweeping across the whole die (already used above)
- [19] "Back to our exam papers. The GPU is …" · CARD
- [20] "In our region, three groups have announced projects …" · CLIP `heygen-gpu-server-racks-close-up`† + `heygen-data-center-server-racks-blue`: regional projects built on GPU servers
- [21] "So which chip for which job? Google's own …" · CLIP `chip-family-bench`: which chip for which job (already used above)

**TPU and NPU, the specialists**

- [22] "Now, two chips built for AI and little …" · CLIP `chip-family-bench`: introducing the TPU and NPU (already used above)
- [23] "You can't buy a TPU. TPU means tensor …" · CLIP `heygen-data-center-server-racks-blue`: TPUs sit only in data centres and are rented
- [24] "And the "tensor" in the name is those …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [25] "Why build one? Google says that in 2013, …" · CLIP `heygen-data-center-construction-blueprint-digital`: Google planned to double its data centres
- [26] "Google has also put the worry in everyday …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [27] "What did specialising buy? A chip runs to …" · CLIP `gpu-die-traces`†: clock ticks: one beat of work across the chip (already used above)
- [28] "Google also says its first TPU was 15 …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [29] "Google uses a printing picture. A CPU prints …" · CARD
- [30] "Google says frontier models, including its Gemini and …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [31] "Then in April 2026, Google announced its eighth …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [32] "Why split one generation into two chips? Training …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [33] "The catch: Google says TPUs don't suit lots …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [34] "The NPU, or neural processing unit, lives closer …" · CLIP `chip-family-bench`: the NPU lives in your phone: the phone SoC on the bench (already used above)
- [35] "AWS also gives a cloud example, its own …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [36] "Qualcomm, whose Hexagon NPU we just met, compares …" · CARD
- [37] "Microsoft says an NPU handles machine learning calculations …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [38] "There's a trade-off hidden in that low power. …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [39] "One practical point if you buy laptops for …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [40] "Microsoft says many Windows AI features need that …" · **GAP** (On-device AI: laptops and phones): Thin laptop on a desk at night: keyboard backlight, a faint heat shimmer over the vent as work runs on the device, slow push-in
- [41] "But AWS warns TOPS shouldn't be your only …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus

**One project, four chips**

- [42] "Let's put all four chips into one project, …" · CLIP `chip-family-bench`: all four chips in one project (already used above)
- [43] "Picture a made-up bank in Dubai building an …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [44] "Step one, the prototype. A small team tests …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [45] "Step two, adapting a model. Say the bank …" · CLIP `heygen-gpu-server-racks-close-up`†: adapting the model on GPU servers (already used above)
- [46] "Step three, going live. Now every customer question …" · CLIP `inference-meter`†: going live: every customer question is inference, cost per answer
- [47] "And the CPU is still there. Arm's point …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [48] "Step four, the staff. The branch teams get …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [49] "One project, four chips, each doing the job …" · CLIP `data-centre-hall`† + `heygen-data-center-server-racks-blue`: steps two and three run on accelerators in the data centre

**Why NVIDIA sits at the centre**

- [50] "So why does one GPU maker sit at …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [51] "First, demand. NVIDIA's fiscal year runs ahead of …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [52] "Data Center is the name NVIDIA's filing gives …" · CLIP `heygen-data-center-server-racks-blue`: Data Center sales: chips sold into data centres (already used above)
- [53] "Second, software. NVIDIA's filing says over 7.5 million …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [54] "Think of CUDA as a working language. Years …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [55] "Third, complete systems. NVIDIA sells more than single …" · CLIP `heygen-gpu-server-racks-close-up`†: complete systems: racks of GPU servers (already used above)
- [56] "That supercomputer also includes NVIDIA's InfiniBand networking, the …" · CLIP `heygen-chips-linked-beams-gold-light`: InfiniBand links thousands of chips into one machine
- [57] "The same filing lists risks. Two direct customers …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office

**What this means in our region**

- [58] "Finally, what this means across the Gulf, Türkiye …" · CLIP `mena-orbit-night`‡ + `gulf-network-globe`†: turning to the Gulf, Türkiye and Africa
- [59] "In May 2025, HUMAIN announced a first phase …" · CLIP `gigawatt-campus`: AI factories of up to 500 megawatts
- [60] "The announcement says the full plan uses several …" · CLIP `heygen-gpu-server-racks-close-up`†: several hundred thousand GPUs (already used above)
- [61] "In Abu Dhabi, G42 announced Stargate UAE in …" · CLIP `heygen-data-center-construction-blueprint-digital`: Stargate UAE first 200 MW expected online (announced, being built) (already used above)
- [62] "G42 says Stargate UAE is a one-gigawatt cluster, …" · CLIP `gigawatt-campus`: cut on "a gigawatt is..." definition; gigawatt-campus also tags stargate uae (already used above)
- [63] "In Qatar, Ooredoo launched an AI cloud on …" · CLIP `heygen-data-center-server-racks-blue`: an AI cloud running on GPUs in local data centres (already used above)
- [64] "Ooredoo calls it a sovereign AI cloud, hosted …" · CLIP `sovereign-data-vault`‡: cut on "sovereign means the computing sits..." (generic sentence)
- [65] "In South Africa, Cassava Technologies says it runs …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [66] "Cassava calls this GPU-as-a-service: a firm pays to …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [67] "And in Türkiye, the national research network TÜBİTAK …" · CLIP `heygen-gpu-server-racks-close-up`†: 192 GPUs added to a national supercomputer (already used above)
- [68] "That climb came between the June and November …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [69] "NVIDIA's filing says the US licence rules it …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [70] "Many of these are announced plans." · CLIP `heygen-data-center-construction-blueprint-digital`: many are announced plans (already used above)
- [71] "This next part is my personal view, and …" · CARD

**The bottom line**

- [72] "Three things to remember." · CARD
- [73] "One: the CPU is the generalist, our professor. …" · CLIP `chip-family-bench`: shows the four chip types side by side that the line compares (already used above)
- [74] "Two: the others are specialists. The GPU is …" · CLIP `chip-family-bench`: shows the four chip types side by side that the line compares (already used above)
- [75] "Three: NVIDIA sits at the centre because of …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [76] "If this helped, please like the video. Then …" · CARD

## s1e02: What is a large language model? Parameters, tokens and model size

`reviewed/2026-s1e02-what-is-an-llm-en/` (Arabic: `reviewed/2026-s1e02-what-is-an-llm/`). Series 1, AI Explained. **30 of 74 B-roll beats covered (41%)**; 0 usable today; 8 placeable once-per-episode; 44 gaps; 7 CARD.


**Cold open**

- [0] "Gemini, Claude, GPT: Google calls these systems "essentially …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**What a language model actually learns**

- [2] "Google describes a large language model, or LLM, …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [3] "Google calls these models "essentially autocomplete mechanisms" that …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [4] "How does it learn? Google says it reads …" · CLIP `language-archive`‡ + `training-descent`†: reads enormous text and adjusts itself
- [5] "Those internal settings are called parameters, and we'll …" · CLIP `training-descent`†: parameters adjusted during training
- [6] "That clears up a common misconception. An LLM …" · CLIP `token-stream`†: not a database: it predicts the next piece (already used above)
- [7] "Then comes an optional step called instruction tuning: …" · CLIP `training-descent`†: instruction tuning is extra training (already used above)
- [8] "The design behind these models is called the …" · CLIP `neural-layers`†: the Transformer architecture, layer by layer
- [9] "Attention means the model weighs every other word …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [10] "That's the whole idea of attention: each word …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [11] "Why did the Transformer take over? Its authors …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [12] "Now the catch. A predictor is built to …" · CLIP `desert-mirage`‡ + `hallucination-bridge`†: the eye confidently sees what is not there: a fluent false answer
- [13] "Trendyol, a Turkish e-commerce company, says so on …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [14] "What does this mean for a business? Picture …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office

**Tokens, the unit you pay for**

- [15] "Next: tokens, the unit every AI bill is …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [16] "A token is the small chunk of text …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [17] "Google adds two terms. The full set of …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [18] "OpenAI and Google share a rule of thumb. …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [19] "The two companies differ slightly at the edges. …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [20] "And language matters a great deal. A paper …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [21] "Model builders say much the same about their …" · CLIP `language-archive`‡: training data in many languages (already used above)
- [22] "Here's what that means in practice. Picture a …" · CLIP `arabic-letters-vectors`† + `token-stream`†: Arabic text becoming more tokens
- [23] "So is your language one of the expensive …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [24] "That is also why builders adapt tokenizers, the …" · CLIP `token-stream`†: adapting tokenizers (already used above)
- [25] "Turkcell says it then trained the model on …" · CLIP `language-archive`‡: trained on 5 billion Turkish tokens (already used above)
- [26] "Meta made a similar choice for Llama 3. …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [27] "Different models can also count the same text …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [28] "So a price per token only means something …" · CLIP `inference-meter`†: a price per token

**Parameters, and why bigger isn't better**

- [29] "Now the number every vendor pitch leads with: …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [30] "AGBI, a Gulf business news outlet, defines parameters …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [31] "In 2020, OpenAI's GPT-3 had 175 billion parameters. …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [32] "Google says Transformers can now contain hundreds of …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [33] "But size is only half the story. In …" · CLIP `training-descent`†: researchers trained over 400 models: many runs on one landscape (already used above)
- [34] "Their model, Chinchilla, had 70 billion parameters and …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [35] "The paper says Chinchilla also beat far bigger …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [36] "Then the thinking moved again. In April 2024, …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [37] "Why train a small model far longer than …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [38] "Our region has been building its own models …" · CLIP `arabic-letters-vectors`†: Jais, an Arabic-centric model (already used above)
- [39] "In the Gulf, the headline number came from …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [40] "Then the momentum shifted toward small models. Abu …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [41] "TII also offers quantized versions. That means the …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [42] "Small can go very small. In 2024, a …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [43] "In Africa, the AI company Lelapa AI built …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [44] "In 2025, Lelapa ran a public challenge with …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [45] "Lelapa's reason is practical. It argues small models …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [46] "One technique makes big models leaner. It's called …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [47] "So DeepSeek-V3 holds a lot of learned knowledge, …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [48] "So how should a business read a parameter …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track

**The context window, the model's radar**

- [49] "Parameters are what a model knows. The context …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [50] "Anthropic defines the context window as everything the …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [51] "That last part matters. What sits in the …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [52] "Picture a seasoned air-traffic controller. Years of training …" · CARD
- [53] "Everything you send lands on that screen. Your …" · CARD
- [54] "Anthropic's list also includes the system prompt: the …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [55] "As of late 2026, Trendyol's model holds about …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [56] "Anthropic says a larger window handles longer prompts. …" · **GAP** (Context window, prompts and model memory): A desk under one lamp: pages slid into the pool of light, older pages drifting out into shadow at its edge (nothing readable)
- [57] "For a Turkish retailer summarising product reviews, a …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [58] "Bigger is not automatically better. Put too many …" · CARD
- [59] "In practice, that means choosing what goes on …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor

**How per-token pricing works**

- [60] "Finally, how the bill is actually built." · CLIP `inference-meter`†: how the bill is built (already used above)
- [61] "Google says the cost of a call depends …" · CLIP `inference-meter`† + `token-stream`†: input and output tokens are billed (already used above)
- [62] "Let's build one bill in words. A customer …" · CLIP `inference-meter`†: every answer adds to a running bill, the inference-cost point (already used above)
- [63] "Take one vendor's published list, Anthropic's, as of …" · CLIP `inference-meter`†: price per million tokens (already used above)
- [64] "OpenAI's list, as of the same month, shows …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [65] "OpenAI describes that cheapest model as built for …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [66] "Some costs hide. Models that "reason" produce thinking …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [67] "Thinking tokens are the model's working-out: steps it …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [68] "Some costs shrink. Reusing long instructions and sending …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [69] "Anthropic calls the first one prompt caching. As …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [70] "And prices move. Vendors change them often: one …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [71] "Even location can change the price. As of …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [72] "That brings us to the region. Running a …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [73] "The bank plans to use them for customer …" · CLIP `sovereign-data-vault`‡: running the model inside the country
- [74] "So the questions a CIO asks have changed. …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [75] "This next part is my personal view, and …" · CARD

**The bottom line**

- [76] "Three things to remember." · CARD
- [77] "One: a language model predicts the next token. …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [78] "Two: tokens are the unit you pay for. …" · CLIP `token-stream`†: next-token prediction, piece by piece, as the line explains (already used above)
- [79] "Three: parameters are a specification, not a score. …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [80] "If this helped, please like the video, then …" · CARD

## s1e03: Training versus inference: why running AI costs so much

`reviewed/2026-s1e03-training-vs-inference-en/` (Arabic: `reviewed/2026-s1e03-training-vs-inference/`). Series 1, AI Explained. **32 of 72 B-roll beats covered (44%)**; 10 usable today; 12 placeable once-per-episode; 40 gaps; 6 CARD.


**Cold open**

- [0] "Building an AI model is a bill you …" · CLIP `inference-meter`†: cut on "a bill that never stops"
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**Two phases, two bills**

- [2] "The first phase is training. Training is how …" · CLIP `training-descent`†: training as error reduction, the learning step the line describes
- [3] "During training, the model sees an example and …" · CLIP `training-descent`†: training as error reduction, the learning step the line describes (already used above)
- [4] "That gap between the prediction and the right …" · CLIP `training-descent`†: the loss: rolling down to the basin (already used above)
- [5] "Once training ends, the dials are fixed. That …" · CLIP `neural-layers`†: after training the weights are fixed; the answer passes through them
- [6] "Large language models, the kind of AI that …" · CLIP `language-archive`‡: trillions of tokens of text
- [7] "For a company, post-training is the part it …" · CLIP `training-descent`†: post-training a model (already used above)
- [8] "So what does training cost? Epoch AI is …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [9] "The computing behind those runs grows even faster. …" · CLIP `heygen-gpu-server-racks-close-up`†: training compute growing
- [10] "Where does that money go? Epoch's 2024 study …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [11] "Energy is a small share of the cost, …" · CLIP `power-cost-meters`‡: the power draw of training
- [12] "One more detail from that study matters for …" · CLIP `heygen-data-center-server-racks-blue` + `data-centre-hall`†: renting hardware in the cloud
- [13] "Epoch also projected that, if the trend continues, …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage

**Every question costs something**

- [14] "Now the second phase, the one that never …" · CLIP `inference-meter`†: every answer adds to a running bill, the inference-cost point (already used above)
- [15] "Inference is the use of a trained model. …" · CLIP `neural-layers`†: inference: using the trained model to produce an answer (already used above)
- [16] "NVIDIA puts it another way. Inference is applying …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [17] "NVIDIA says the cost of inference is often …" · CLIP `inference-meter`†: every answer adds to a running bill, the inference-cost point (already used above)
- [18] "NVIDIA says the core challenge is balancing three …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [19] "Here's an illustration, a made-up bank in Dubai. …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [20] "There are hidden costs as well. Google says …" · CLIP `data-centre-hall`† + `heygen-data-center-server-racks-blue`: idle machines and data-centre overhead
- [21] "Think of a call centre that keeps extra …" · CARD
- [22] "Deloitte, the consulting firm, makes the key point. …" · CLIP `inference-meter`†: summarising one document at huge volume (already used above)
- [23] "The chip industry has noticed. Google builds its …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [24] "Deloitte predicted that the market for chips built …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage

**The flip: why inference is overtaking**

- [25] "So why is the never-ending bill becoming the …" · CLIP `inference-meter`†: every answer adds to a running bill, the inference-cost point (already used above)
- [26] "Think of medical school. Training a model is …" · CARD
- [27] "Mistral AI, which builds its own models, puts …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [28] "Deloitte predicted that in 2026, inference would be …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [29] "Google saw this pattern early, inside its own …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [30] "How many tokens do you think Google handles …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [31] "Google also says top companies now process about …" · CLIP `inference-meter`†: a trillion tokens a day, a tiny cost each (already used above)
- [32] "Then there are reasoning models. These "think" through …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [33] "NVIDIA says this "moves the compute burden from …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [34] "Here's how the flip shows up in a …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [35] "One exception. Epoch AI says only 30 per …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly

**Energy: tiny per question, huge in total**

- [36] "Next, electricity: small for each question, very large …" · CLIP `power-cost-meters`‡: electricity metered for compute, the energy-per-use point of the line (already used above)
- [37] "The International Energy Agency, or IEA, advises governments …" · CLIP `power-cost-meters`‡: electricity measured in terawatt-hours (already used above)
- [38] "Why does that matter beyond the bill? The …" · CLIP `gigawatt-campus`: large, rapid power demand
- [39] "And growth is speeding up. The IEA says …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [40] "In its report a year earlier, the IEA …" · CLIP `gigawatt-campus`: an AI data centre using as much as 100,000 homes (already used above)
- [41] "The Guardian reported in November 2026 that the …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [42] "Now a single question." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [43] "Google says its median Gemini text prompt in …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [44] "That figure counts the hidden costs from earlier: …" · CLIP `data-centre-hall`† + `heygen-data-center-server-racks-blue`: overhead counted in the data centre (already used above)
- [45] "Google also estimates that prompt used 0.26 millilitres …" · CLIP `liquid-cooling`: water per prompt
- [46] "The IEA sees the same trend across the …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [47] "The IEA puts simple questions in perspective. If …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [48] "But not every question is simple. Epoch AI …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [49] "Epoch's middle case helps. A 10,000-token input, a …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [50] "Training, by contrast, comes in big bursts. Stanford's …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [51] "Where the AI runs changes the energy too. …" · CLIP `liquid-cooling`: cooling share of data-centre energy (already used above)
- [52] "So: tiny per answer, huge in total. As …" · CLIP `gigawatt-campus`: new AI capacity across the Gulf (already used above)

**Cheaper per token, bigger bill**

- [53] "Finally, what this means for your budget." · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [54] "The price per token is falling fast. Stanford …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [55] "The fall is uneven. Stanford says that, depending …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [56] "Epoch also left reasoning models out of that …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [57] "Epoch also says costs fall fastest just after …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [58] "Epoch AI said in September 2026 that the …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [59] "Epoch gives an example. A given score on …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [60] "And cheaper tokens invite far more use. In …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [61] "So both things are true at once. Each …" · CLIP `inference-meter`†: every answer adds to a running bill, the inference-cost point (already used above)
- [62] "Running AI on your own premises has a …" · CLIP `heygen-gpu-server-racks-close-up`†: a single server with eight GPUs (already used above)
- [63] "So a company faces a choice. It can …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [64] "Another lever is which model does which job. …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage

**Inference at work in our region**

- [65] "Now, where this is happening across our region." · CLIP `mena-orbit-night`‡ + `gulf-network-globe`†: the wider region (Nile, Levant, Türkiye, Gulf) the line turns to
- [66] "Our region is buying inference capacity. In September …" · CLIP `heygen-data-center-construction-blueprint-digital`: an announced inference data centre
- [67] "HUMAIN, a Saudi AI company majority-owned by the …" · CLIP `gigawatt-campus`: a 200 MW plan (already used above)
- [68] "Buying capacity is one side. Using it is …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [69] "In Jordan, the Ministry of Digital Economy and …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [70] "And in Africa, Cassava Technologies says it sells …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [71] "That matters because the starting point is low. …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [72] "This next part is my personal view, and …" · CARD

**The bottom line**

- [73] "Three things to remember." · CARD
- [74] "One: training is the degree, paid once, mostly …" · CLIP `inference-meter`†: cut on the inference half (already used above)
- [75] "Two: across the market, inference is overtaking training. …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [76] "Three: each token keeps getting cheaper, but total …" · CLIP `inference-meter`†: every answer adds to a running bill, the inference-cost point (already used above)
- [77] "If this helped, please like the video. Then …" · CARD

## s1e04: Open versus closed models: what open weights means for a company

`reviewed/2026-s1e04-open-vs-closed-models-en/` (Arabic: `reviewed/2026-s1e04-open-vs-closed-models/`). Series 1, AI Explained. **23 of 76 B-roll beats covered (30%)**; 4 usable today; 8 placeable once-per-episode; 53 gaps; 6 CARD.


**Cold open**

- [0] "OpenAI, the company behind ChatGPT, has released AI …" · CLIP `heygen-open-model-library-glowing-data` + `open-closed-weights`†: open models offered for anyone to take, the release the line describes
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**What is actually being opened**

- [2] "When an AI model learns, it adjusts billions …" · CLIP `open-closed-weights`†: closed weights sealed vs open weights copied, as the line contrasts
- [3] "The Open Source Initiative, or OSI, publishes the …" · CLIP `open-closed-weights`†: closed weights sealed vs open weights copied, as the line contrasts (already used above)
- [4] "Why does that matter? Whoever holds the weights …" · CLIP `open-closed-vault`‡ + `open-closed-weights`†: whoever holds the weights runs the model on their own machines
- [5] "With a closed model, you never see the …" · CLIP `open-closed-vault`‡: closed: you never see the weights, the vault stays shut (already used above)
- [6] "Open source is a higher bar. The OSI's …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [7] "The OSI says three things must come with …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [8] "How detailed must that data information be? The …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [9] "Think of it this way. Weights are like …" · CARD
- [10] "A common mix-up is to think open weights …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [11] "So why would a company care about the …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [12] "Real releases sit at different points on that …" · CLIP `heygen-open-model-library-glowing-data`: real releases at different points (already used above)
- [13] "MBZUAI's own comparison chart makes the same split. …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)

**Read the licence, not the label**

- [14] "Next: the word "open" tells you little. The …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [15] "The same word, open, covers licences with almost …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [16] "At the permissive end is the Apache License …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [17] "In return, the licence asks for little. Anyone …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [18] "OpenAI's gpt-oss uses Apache 2.0. So does Falcon-40B, …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [19] "Next come custom licences with acceptable use policies, …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [20] "Meta, the maker of the Llama models, published …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [21] "The licence also names California law as the …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [22] "TII also changed licences between generations. Falcon 3, …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [23] "Notice a pattern. Several of these licences travel …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [24] "Google's terms for its open Gemma models, last …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [25] "Say a team builds on one of these …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [26] "Then there are size limits." · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [27] "The Llama 3.1 licence says products with more …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [28] "Mistral, an AI model maker, says most of …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [29] "And Nigeria's N-ATLaS model sets a much lower …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [30] "At the far end are non-commercial licences. Cohere, …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [31] "Anyone can download the weights of this 104-billion-parameter …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [32] "Even the label is contested. The OSI says …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [33] "The OSI goes further. It calls this kind …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)

**Running it yourself**

- [34] "Now, what it takes to run a model …" · CLIP `open-closed-vault`‡: running a model on your own servers (already used above)
- [35] "Self-hosting means the model runs on hardware you …" · CLIP `gpu-chip-macro`: the key part is the GPU
- [36] "OpenAI's larger open model is called gpt-oss one-twenty-B. …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [37] "What does "active" mean here? It's an idea …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [38] "Its smaller sibling, gpt-oss-20b, has 21 billion parameters, …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [39] "TII's Falcon 3 comes in four sizes, from …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [40] "Why bother? A 2024 US government report, from …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [41] "The same report gave a second reason. Open …" · CLIP `heygen-open-model-library-glowing-data`: open models decentralise control (already used above)
- [42] "The report also listed risks: misuse, failures of …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [43] "Closed vendors answer the same worry with published …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [44] "Those terms deserve a plain translation. Zero data …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [45] "It also offers data residency, meaning your content …" · CLIP `data-residency-gates`†: content stored inside a chosen region
- [46] "So storage and processing are two separate questions. …" · CLIP `data-residency-gates`†: storage and processing are two questions (already used above)
- [47] "Plenty of companies accept the closed route. In …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office

**The trade-offs for a regulated company**

- [48] "For a bank, an insurer or a ministry, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [49] "Data control: open weights let you keep everything …" · CLIP `open-closed-vault`‡: locked-away weights vs a model you can open and run yourself (already used above)
- [50] "Cost: with open weights, you buy and run …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [51] "Support: the Apache licence provides the model "AS …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [52] "And security surprises people. Hugging Face, a website …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [53] "Hugging Face scans uploads, but says this "is …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [54] "Hugging Face is also clear about who carries …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [55] "If you ran a bank here, which of …" · CARD
- [56] "The Central Bank of the UAE and Core42, …" · CLIP `sovereign-data-vault`‡: a sovereign financial cloud kept in-country
- [57] "That same week, the newspaper The National reports, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [58] "Rules elsewhere also treat open and closed differently. …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)

**One bank, two routes**

- [59] "Let's put the scorecard to work. The example …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [60] "Picture a bank in Dubai. It wants an …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [61] "Route one is a closed model, reached through …" · CLIP `open-closed-vault`‡: route one: closed model via API (already used above)
- [62] "Route two is an open-weight model on the …" · CLIP `open-closed-vault`‡: route two: open weights on the bank's own servers (already used above)
- [63] "Then comes the paperwork. Which model, which generation, …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [64] "Neither route is free of work. The closed …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus

**The region's open models**

- [65] "Finally, a one-minute map of the region's open …" · CLIP `mena-orbit-night`‡: the wider region (Nile, Levant, Türkiye, Gulf) the line turns to
- [66] "In the UAE, Falcon 3 is under TII's …" · CLIP `arabic-letters-vectors`†: Jais and Falcon, Arabic models
- [67] "Look inside Jais and you see the balance …" · CLIP `arabic-letters-vectors`†: Arabic tokens in Jais (already used above)
- [68] "In Saudi Arabia, the Saudi Data and Artificial …" · CLIP `arabic-letters-vectors`†: ALLaM, an Arabic model (already used above)
- [69] "ALLaM also shows that one model can take …" · CLIP `open-closed-weights`†: one model offered both closed and open (already used above)
- [70] "In Qatar, the Qatar Computing Research Institute built …" · CLIP `arabic-letters-vectors`†: Fanar and Arabic dialects (already used above)
- [71] "Fanar's card also carries a warning worth repeating. …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [72] "Nigeria's government launched N-ATLaS at the UN General …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [73] "Nigeria's digital economy ministry says the country has …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [74] "And in Türkiye, the newspaper Daily Sabah reports …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [75] "Labels vary. The licence text is what applies." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [76] "This next part is my personal view, and …" · CARD

**The bottom line**

- [77] "Three things to remember." · CARD
- [78] "One: open weights means you get the file. …" · CLIP `open-closed-weights`†: closed weights sealed vs open weights copied, as the line contrasts (already used above)
- [79] "Two: read the licence, not the label. Licences …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [80] "Three: running a model yourself keeps data in …" · CLIP `open-closed-vault`‡: locked-away weights vs a model you can open and run yourself (already used above)
- [81] "If this helped, please like the video, then …" · CARD

## s1e05: AI agents: what they are, and what they can and can't do yet

`reviewed/2026-s1e05-ai-agents-en/` (Arabic: `reviewed/2026-s1e05-ai-agents/`). Series 1, AI Explained. **31 of 77 B-roll beats covered (40%)**; 0 usable today; 5 placeable once-per-episode; 46 gaps; 8 CARD.


**Cold open**

- [0] "A chatbot answers. An agent acts. But on …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**From chatbot to agent**

- [2] "First, what turns a chatbot into an agent. …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [3] "Anthropic, the AI company behind the Claude models, …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [4] "Then comes the loop. Anthropic says agents "are …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [5] "Here's the difference in practice. A workflow is …" · CARD
- [6] "Here's a real example. In November 2026, the …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [7] "The UAE government's own guide gives a clear …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [8] "Anthropic adds a caution: look for "the simplest …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [9] "It also recommends "extensive testing in sandboxed environments". …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor

**Inside the loop: one errand, step by step**

- [10] "Let's slow the loop down, and follow one …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [11] "Picture a made-up trading company in Dubai. Its …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [12] "Step one is the goal. The agent turns …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [13] "Step two is retrieval. It looks up the …" · CLIP `rag-retrieval-shuttle`‡: retrieval: fetching the right record
- [14] "Step three uses a tool. The agent opens …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [15] "If there's an error, the loop goes round …" · CLIP `agent-loop`†: errors send the loop round again (already used above)
- [16] "Step four is the fee. Paying is a …" · CLIP `agent-loop`†: paying is a high-impact action: the human gate (already used above)
- [17] "Step five is the check, and the stop. …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [18] "Where can this go wrong? In three places. …" · **GAP** (Hallucination and AI errors): Proof-reader's desk: a magnifier glides over a stack of printed pages and sets a few aside under an amber lamp (nothing readable)
- [19] "Second, length. Each extra step is one more …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [20] "Third, the documents themselves. If an uploaded file …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always
- [21] "Notice what the person still does: sets the …" · CLIP `agent-loop`†: the person sets the goal and approves the payment (already used above)

**How good are they really?**

- [22] "So how well do agents perform when researchers …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [23] "Researchers use benchmarks: standard test sets for comparing …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [24] "Humans completed more than 72 per cent. The …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [25] "OSWorld 2.0 followed in June 2026. Each of …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [26] "Why is it so much harder? Length. The …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [27] "They also found that OpenAI's GPT-5.5 plateaus near …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [28] "A second yardstick comes from METR, a research …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [29] "In March 2025, METR found models almost always …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [30] "A common misreading needs clearing up here, and …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [31] "And METR notes that some reliability-critical tasks need …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [32] "METR also says its estimates have historically carried …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [33] "In November 2026, METR said models usually match …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [34] "The same update puts the pace on record. …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [35] "One more finding matters to anyone planning to …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [36] "Think of Mira, submitting residents' documents. Long, on-screen …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns

**The new security hole**

- [37] "Now for the risk security teams worry about …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [38] "OWASP, the open security standards community, ranks prompt …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [39] "OWASP adds that these instructions "do not need …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [40] "Picture a new office runner with the company …" · CARD
- [41] "OpenAI, the company behind ChatGPT, compares prompt injection …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [42] "OpenAI says "these risks increase as AIs have …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [43] "NIST, the US government's standards agency, calls this …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [44] "In January 2025, NIST tested an agent built …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [45] "NIST ran those tests in simulated settings, including …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [46] "NIST then analysed a public competition, published in …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [47] "OWASP says "it is unclear if there are …" · CLIP `prompt-injection`†: no fool-proof prevention: one tendril slips past (already used above)
- [48] "The AI labs agree the problem is open. …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [49] "In Dubai, the Dubai Electronic Security Center is …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus

**Where agents work, and the bill**

- [50] "Next, where companies use agents, and what that …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [51] "McKinsey, the consulting firm, published a survey in …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [52] "Where are those trials? McKinsey found agents most …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [53] "Anthropic points to customer support and coding, where …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [54] "So what might a sensible first project look …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [55] "Now the bill. In June 2025, Gartner, the …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [56] "The cost part follows from the loop. Every …" · CLIP `inference-meter`†: every round of the loop is another paid model call
- [57] "But Gartner's view cuts both ways. It also …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [58] "Gartner also warned of "agent washing": existing assistants, …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [59] "McKinsey's definition makes a useful filter. Agents are …" · CLIP `agent-robot-cell`‡: acting in the real world, executing multiple steps

**Keeping a human hand on the wheel**

- [60] "Finally, how to keep control, and what governments …" · CLIP `agent-loop`†: keeping a human in the loop (already used above)
- [61] "The fixes match our runner. OWASP says to …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [62] "Europe has written this into law for high-risk …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [63] "Article 14 also names a quieter risk: "automation …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [64] "Emirates NBD, a UAE bank, says the hard …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [65] "In spring 2026, the UAE Cabinet announced a …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [66] "The Cabinet says the rollout is phased across …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [67] "Abu Dhabi says its TAMM AutoGov service renews …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [68] "In July 2026, according to WAM, the UAE's …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [69] "In October 2026, WAM reported that the Dubai …" · **GAP** (Heat, cooling and water): Rooftop evaporative cooling towers of a desert data centre at noon: vapour plumes, heat shimmer, slow crane up
- [70] "WAM is also clear about the limits. It …" · CLIP `agent-loop`†: human oversight where required (already used above)
- [71] "And Dubai's roads authority says its assistant, Mahboub, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [72] "Dubai is also testing widely before it builds. …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [73] "In Saudi Arabia, His Excellency Abdullah Alswaha, Minister …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [74] "The Saudi Press Agency quotes Alswaha: an initial …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [75] "This next part is my personal view." · CARD
- [76] "It moves me to see governments in our …" · CARD
- [77] "But the evidence here is clear about where …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [78] "So the projects I'd trust most start small: …" · CLIP `agent-loop`†: big actions marked for approval (already used above)
- [79] "My question for you: in your organisation, which …" · CARD

**The bottom line**

- [80] "Three things to remember." · CARD
- [81] "One: a chatbot answers, an agent acts. An …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [82] "Two: agents are improving fast. But on long, …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [83] "Three: prompt injection has no proven fool-proof fix. …" · CLIP `prompt-injection`†: a hidden instruction in what the AI reads, caught but not always (already used above)
- [84] "If this helped, please like the video, then …" · CARD

## s1e06: Hallucinations: why AI makes things up, and how companies guard against it

`reviewed/2026-s1e06-hallucinations-en/` (Arabic: `reviewed/2026-s1e06-hallucinations/`). Series 1, AI Explained. **14 of 76 B-roll beats covered (18%)**; 0 usable today; 5 placeable once-per-episode; 62 gaps; 7 CARD.


**Cold open**

- [0] "In one claim before London's High Court, 45 …" · CLIP `hallucination-bridge`† + `desert-mirage`‡: invented legal citations
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**What a hallucination actually is**

- [2] "OpenAI, the company behind ChatGPT, defines hallucinations as …" · CLIP `desert-mirage`‡ + `hallucination-bridge`†: the eye confidently sees what is not there: a fluent false answer
- [3] "NIST, the US standards body, prefers the word …" · CLIP `desert-mirage`‡: confidently stated but false (already used above)
- [4] "Anthropic's documentation points to two kinds. A model …" · **GAP** (Hallucination and AI errors): Proof-reader's desk: a magnifier glides over a stack of printed pages and sets a few aside under an amber lamp (nothing readable)
- [5] "The difference matters in practice. Ask a chatbot …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [6] "OpenAI gives an example. A widely used chatbot …" · CLIP `hallucination-bridge`†: a confidently invented dissertation title (already used above)
- [7] "No vendor claims immunity. OpenAI writes: "ChatGPT also …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [8] "NIST adds two warnings. AI output may include …" · CLIP `hallucination-bridge`†: invented citations that seem to justify the answer (already used above)
- [9] "NIST gives a health example. A confabulated summary …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle

**Why it happens: the exam that rewards guessing**

- [10] "So why does a system this capable still …" · CLIP `desert-mirage`‡: the eye confidently sees what is not there: a fluent false answer (already used above)
- [11] "NIST says confabulations are "a natural result of …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [12] "That clears up a common misconception. On its …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [13] "OpenAI explains the catch. In pre-training, the first …" · CLIP `language-archive`‡: pre-training on fluent text
- [14] "It also explains why size alone is not …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [15] "Then there is the scoreboard. A September 2025 …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [16] "The paper also puts it in technical terms. …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [17] "Here's an everyday picture. Imagine a new sales …" · CARD
- [18] "His colleague says, "I'll confirm." She earns nothing …" · CARD
- [19] "A guessed birthday has one chance in 365 …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [20] "OpenAI shows the effect on SimpleQA, a test …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [21] "OpenAI draws the lesson itself: "Strategically guessing when …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [22] "Can hallucinations be stopped completely? OpenAI's answer has …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [23] "The paper's fix goes back to the scoreboard. …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [24] "So what are the rare facts in your …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor

**How often? Reading the numbers honestly**

- [25] "Now, how often does this happen? The honest …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [26] "Vectara, a company that runs a public hallucination …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [27] "Vectara had already made its own test harder. …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [28] "For a business, that's the uncomfortable part. Long …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [29] "A second ruler is legal research. In May …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [30] "A third ruler is real use. OpenAI's GPT-5 …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [31] "OpenAI says gpt-5-thinking's rate of factual claims with …" · **GAP** (Hallucination and AI errors): Proof-reader's desk: a magnifier glides over a stack of printed pages and sets a few aside under an amber lamp (nothing readable)
- [32] "And who did the checking? Another AI model: …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [33] "Every rate needs answers to four questions. Which …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [34] "So when a vendor quotes an accuracy figure, …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in

**When it went wrong: courts and companies**

- [35] "June 2023, a federal court in New York. …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [36] "Avianca's lawyers, on the other side, had listed …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [37] "February 2024, Canada. Air Canada's website chatbot wrongly …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [38] "The tribunal found negligent misrepresentation: giving wrong information …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [39] "June 2025, England's High Court said tools like …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [40] "The claimant's solicitor accepted that he had relied …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [41] "Consultants are not immune. In October 2025, the …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [42] "The report ran to 237 pages. Its revised …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [43] "How common is this? A researcher-run database tracks …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [44] "The Gulf has seen it too. In April …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [45] "The judge added that, if AI had written …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [46] "Look across these cases, and one pattern repeats. …" · **GAP** (Hallucination and AI errors): Proof-reader's desk: a magnifier glides over a stack of printed pages and sets a few aside under an amber lamp (nothing readable)

**The guard-rails, and what Gulf guidance asks**

- [47] "Finally, what companies and regulators do about it." · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [48] "First, grounding. Google defines it as "the ability …" · CLIP `rag-retrieval`† + `rag-retrieval-shuttle`‡: grounding in verifiable sources
- [49] "Google adds that grounding "provides auditability." The answer …" · CLIP `rag-retrieval`†: answers link back to sources (already used above)
- [50] "Second, automatic checks. Amazon's AI service, Bedrock, offers …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [51] "Amazon's documentation gives a simple test. If the …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [52] "Set it at 0.7, Amazon says, and answers …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [53] "Third, citations that point to the exact sentences …" · **GAP** (Hallucination and AI errors): Proof-reader's desk: a magnifier glides over a stack of printed pages and sets a few aside under an amber lamp (nothing readable)
- [54] "Remember OpenAI's example: three different birthdays for one …" · **GAP** (Hallucination and AI errors): Proof-reader's desk: a magnifier glides over a stack of printed pages and sets a few aside under an amber lamp (nothing readable)
- [55] "For long documents, Anthropic suggests one more step. …" · CLIP `rag-retrieval`†: quote first, answer only from them (already used above)
- [56] "Anthropic says its Citations feature points to "the …" · CLIP `rag-retrieval`†: pointing to exact passages (already used above)
- [57] "Then comes the human, and here the region's …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [58] "The Central Bank of the UAE issued a …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [59] "The same note goes further. Customers "should be …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [60] "In Qatar, the Qatar Central Bank's AI guideline, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [61] "In Saudi Arabia, the Saudi Data and AI …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [62] "It also asks parties to declare AI use …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)

**Putting it together: a bank's fee assistant**

- [63] "Let's put the pieces together, with the example …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [64] "Picture a made-up bank in Dubai launching one. …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [65] "Step one: grounding. The assistant answers only from …" · CLIP `rag-retrieval-shuttle`‡: fetching the current fee schedule for each question
- [66] "Grounding is only as good as the document. …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [67] "Step two: the automatic check. Every answer is …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [68] "Step three: permission to say "I don't know." …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [69] "Step four: the human. Under the UAE central …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [70] "Step five: the off switch, and the paperwork. …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [71] "Notice what this design gives up. Some questions …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [72] "And remember the Air Canada ruling: the company …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [73] "None of these steps is exotic. Each comes …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [74] "This next part is my personal view, and …" · CARD
- [75] "What strikes me is that the technology isn't …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [76] "If I were running a team today, I'd …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [77] "My question: would your customers accept fewer answers …" · CARD

**The bottom line**

- [78] "Three things to remember." · CARD
- [79] "One: a hallucination is a confident, plausible statement …" · CLIP `desert-mirage`‡: the eye confidently sees what is not there: a fluent false answer (already used above)
- [80] "Two: it happens because models predict patterns, rare …" · **GAP** (Hallucination and AI errors): Proof-reader's desk: a magnifier glides over a stack of printed pages and sets a few aside under an amber lamp (nothing readable)
- [81] "Three: the guard-rails are known. Ground the model …" · CLIP `rag-retrieval`†: the model looks up documents before answering (open book) (already used above)
- [82] "If this helped, please like the video, then …" · CARD

## s1e07: RAG and fine-tuning: how companies make AI use their own data

`reviewed/2026-s1e07-rag-and-fine-tuning-en/` (Arabic: `reviewed/2026-s1e07-rag-and-fine-tuning/`). Series 1, AI Explained. **22 of 75 B-roll beats covered (29%)**; 0 usable today; 7 placeable once-per-episode; 53 gaps; 10 CARD.


**Cold open**

- [0] "The AI behind your company's chatbot never read …" · CLIP `rag-retrieval`†: the model looks up documents before answering (open book)
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**A new hire who never read your files**

- [2] "Tools like ChatGPT run on a large language …" · CLIP `language-archive`‡: a model learning from a vast body of text, the training-data point
- [3] "Amazon Web Services, Amazon's cloud computing business, compares …" · CARD
- [4] "The best-known fix comes from a 2020 research …" · CLIP `rag-retrieval`† + `rag-retrieval-shuttle`‡: the model looks up documents before answering (open book)
- [5] "The paper named the problem plainly. Large models …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [6] "So the authors gave the model two memories. …" · CLIP `rag-retrieval-shuttle`‡: an external, searchable memory (already used above)
- [7] "That clears up a common misunderstanding. A RAG …" · CLIP `rag-retrieval`†: RAG does not change the model (already used above)
- [8] "Why not simply paste all your documents into …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [9] "Most companies have far more. Microsoft's example is …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [10] "And even when everything fits, more is not …" · **GAP** (Context window, prompts and model memory): A desk under one lamp: pages slid into the pool of light, older pages drifting out into shadow at its edge (nothing readable)
- [11] "Models did best when the useful passage sat …" · **GAP** (Context window, prompts and model memory): A desk under one lamp: pages slid into the pool of light, older pages drifting out into shadow at its edge (nothing readable)

**RAG: the right pages first**

- [12] "So how does RAG find the right pages …" · CLIP `rag-retrieval-shuttle`‡: retrieval fetches the one relevant item, as the line describes (already used above)
- [13] "Anthropic describes three preparation steps. Documents are cut …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [14] "An embedding sounds technical, but the idea is …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [15] "How long is that list? As of late …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [16] "No single number means anything to a person. …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [17] "Think of a supermarket. Every product sits where …" · CARD
- [18] "When someone asks a question, AWS says, the …" · CLIP `rag-retrieval-shuttle`‡: the system walks to the right shelf (already used above)
- [19] "In the AWS example, an employee asks how …" · CLIP `rag-retrieval`†: the model looks up documents before answering (open book) (already used above)
- [20] "Microsoft lists what makes this harder inside a …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [21] "For harder questions, Microsoft describes agentic retrieval. A …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [22] "RAG also helps with the paper's other open …" · CLIP `rag-retrieval`†: the model looks up documents before answering (open book) (already used above)
- [23] "There is a catch. Meaning-based search can miss …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [24] "So Microsoft recommends hybrid search, combining keyword and …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office

**Fine-tuning: training habits**

- [25] "The second method changes the model itself." · CLIP `training-descent`†: training as error reduction, the learning step the line describes
- [26] "Fine-tuning means continuing to train a model on …" · CLIP `training-descent`†: training as error reduction, the learning step the line describes (already used above)
- [27] "What does that training data look like? OpenAI …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [28] "OpenAI offers a neat comparison. RAG is like …" · CARD
- [29] "The technique has clear benefits. You can teach …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [30] "Here is a common misunderstanding. Many people think …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [31] "OpenAI names another common mistake: training examples that …" · **GAP** (Hallucination and AI errors): Proof-reader's desk: a magnifier glides over a stack of printed pages and sets a few aside under an amber lamp (nothing readable)
- [32] "Retraining a whole model is expensive. A 2021 …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [33] "Compared with fully fine-tuning a very large model, …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [34] "Google draws the same line in its own …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [35] "There is a third route, called distillation. AWS …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [36] "The student learns one job well, and costs …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [37] "Platforms change, though. As of late 2026, OpenAI …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus

**Which one, what cost, who sees**

- [38] "Now the practical questions: which method, at what …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [39] "OpenAI calls prompting, RAG and fine-tuning "levers that …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [40] "The test is simple. Is the problem missing …" · CLIP `rag-retrieval`†: the model looks up documents before answering (open book) (already used above)
- [41] "Sometimes more is worse. In one OpenAI example, …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [42] "The costs take different shapes. AWS calls RAG …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [43] "RAG has a running cost of its own. …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [44] "Then there is privacy. AWS says RAG can …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [45] "The big vendors also publish data commitments. OpenAI's …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [46] "Location matters too. In a Microsoft case study, …" · CLIP `sovereign-data-vault`‡: documents indexed and kept in-country
- [47] "What would that give back to your team …" · CARD

**A worked example: a bank in Dubai**

- [48] "Let's put it all together, step by step, …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [49] "Picture a made-up, mid-sized bank in Dubai. Its …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [50] "Step one: name the problem. Staff need facts …" · CLIP `rag-retrieval`†: the model looks up documents before answering (open book) (already used above)
- [51] "Step two: gather the sources. Product sheets, policy …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [52] "Step three: search both ways. A customer says …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [53] "Step four: decide who sees what. A branch …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [54] "OWASP adds a warning. When several groups share …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [55] "Step five: know the rules. The Dubai International …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [56] "I'm describing that regulation, not interpreting it. Whether …" · CARD
- [57] "Step six: fine-tune later, if ever. Suppose the …" · CLIP `training-descent`†: fine-tune later, for format (already used above)
- [58] "Step seven: measure. A Turkish bank shows what …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [59] "Akbank says staff report that it answers 9 …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office

**Where it breaks, and the region**

- [60] "Finally, where these systems fail, and how organisations …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [61] "OpenAI says retrieval can bring back the wrong …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [62] "Or retrieval works, OpenAI adds, and the model …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [63] "Chunks can lose their context. Anthropic's example chunk …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [64] "Documents can also be poisoned. OWASP, a security …" · CLIP `prompt-injection`†: a poisoned document with hidden instructions
- [65] "OWASP lists a quieter risk too. What it …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [66] "Now to the region. Saudi Aramco took the …" · CLIP `training-descent`†: Aramco took the training route (already used above)
- [67] "How big is that training effort? Gulf News …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [68] "The Dubai Electricity and Water Authority, DEWA, says …" · **GAP** (Heat, cooling and water): Rooftop evaporative cooling towers of a desert data centre at noon: vapour plumes, heat shimmer, slow crane up
- [69] "Abu Dhabi's government services app, TAMM, launched an …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [70] "In South Africa, Capitec Bank grounded a staff …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [71] "Arabic adds its own challenge. The team behind …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point
- [72] "Fanar's builders also describe what they call a …" · CLIP `rag-retrieval`†: recent events retrieved (already used above)
- [73] "Even the search step needs care in Arabic. …" · CLIP `arabic-letters-vectors`†: RAG on Arabic text (already used above)
- [74] "Embeddings of whole sentences clearly beat embeddings of …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [75] "This next part is my personal view, and …" · CARD
- [76] "It makes me proud to see banks, utilities, …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [77] "If I were starting tomorrow, I'd keep it …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [78] "Most of all, I'd write down who may …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [79] "So my question: if your assistant can read …" · CARD

**The bottom line**

- [80] "Three things to remember." · CARD
- [81] "One: RAG lets a model look up your …" · CLIP `rag-retrieval`†: the model looks up documents before answering (open book) (already used above)
- [82] "Two: fine-tuning changes the model's weights to fix …" · CLIP `training-descent`†: training as error reduction, the learning step the line describes (already used above)
- [83] "Three: most failures come from what is retrieved …" · **GAP** (Context window, prompts and model memory): A desk under one lamp: pages slid into the pool of light, older pages drifting out into shadow at its edge (nothing readable)
- [84] "If this helped, please like the video, then …" · CARD

## s2e01: The Arabic AI models: who built them and how they compare

`reviewed/2026-s2e01-arabic-ai-models-en/` (Arabic: `reviewed/2026-s2e01-arabic-ai-models/`). Series 2, AI in the Gulf. **14 of 47 B-roll beats covered (30%)**; 3 usable today; 8 placeable once-per-episode; 33 gaps; 5 CARD.


**Cold open**

- [0] "Arabic is a whole region's language. Yet Qatar's …" · CLIP `arabic-letters-vectors`† + `language-archive`‡: Arabic text turned into model coordinates, the Arabic-AI point
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**Why Arabic breaks AI**

- [2] "Every model in this episode tries to solve …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [3] "The first problem is data. Large language models, …" · CLIP `language-archive`‡: a model learning from a vast body of text, the training-data point
- [4] "The second problem is that there is no …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point (already used above)
- [5] "Third, people mix languages. That's called code-switching. MBZUAI's …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [6] "Put those two problems together: picture a made-up …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [7] "Fourth, and hardest, is tokenisation. A token is …" · CLIP `token-stream`† + `arabic-letters-vectors`†: next-token prediction, piece by piece, as the line explains
- [8] "An illustration, not a measurement. Picture a cashier …" · CARD
- [9] "Spelling and diacritics, the small marks that show …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [10] "The same clean-up also covered Arabic-Indic numerals, the …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [11] "A 2026 study found models cope with the …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [12] "Last, measurement. A benchmark is a standard test …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light

**The UAE's two tracks: Jais and Falcon**

- [13] "Now to Abu Dhabi, where two teams took …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [14] "Jais came first. Inception, part of the Abu …" · CLIP `heygen-open-model-library-glowing-data`: open models offered for anyone to take, the release the line describes
- [15] "In November 2023 came Jais 30B, a bigger …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [16] "Then, in the second half of 2024, Inception …" · CLIP `heygen-open-model-library-glowing-data`: open models offered for anyone to take, the release the line describes (already used above)
- [17] "Jais 2 arrived in December 2025. It came …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [18] "On AraGen, an Arabic benchmark, the large Jais …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [19] "Jais 3 arrived in October 2026, as a …" · CLIP `heygen-open-model-library-glowing-data`: open models offered for anyone to take, the release the line describes (already used above)
- [20] "Falcon took a different road. TII launched Falcon …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [21] "Falcon-H1 Arabic followed in January 2026, with up …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [22] "Then in October 2026 came Falcon-Emirati, a seven-billion-parameter …" · CLIP `arabic-letters-vectors`†: a model for the Emirati dialect (already used above)
- [23] "It came with two helpers. Falcon-ASR turns speech …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [24] "So, broadly, Jais's flagships have been large, while …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track

**Saudi Arabia: ALLaM and HUMAIN Chat**

- [25] "Next, Riyadh: from a research lab to a …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [26] "ALLaM is developed by the National Center for …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [27] "The 7B model shows the order. It first …" · CLIP `language-archive`‡: learned from English then Arabic text (already used above)
- [28] "According to the Saudi Press Agency, ALLaM reached …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [29] "Then, in August 2025, HUMAIN, Saudi Arabia's national …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [30] "And for a bank or a ministry, this …" · CLIP `sovereign-data-vault`‡: the service runs inside the kingdom
- [31] "What does that mean for a ministry in …" · CLIP `open-closed-vault`‡: with open weights the ministry runs it itself

**Qatar's Fanar and the rest of the field**

- [32] "Now to Doha, and then the rest of …" · CLIP `qatar-bay-night`‡: establishing Doha
- [33] "Fanar is built by QCRI, Qatar Computing Research …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [34] "This is the trade-off behind every model in …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [35] "Fanar is a platform, not just a model. …" · CLIP `rag-retrieval-shuttle`‡: a retrieval system for religious questions
- [36] "QCRI unveiled Fanar 2.0 at the World Summit …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [37] "Fanar's context window grew eightfold, from 4,096 to …" · **GAP** (Context window, prompts and model memory): A desk under one lamp: pages slid into the pool of light, older pages drifting out into shadow at its edge (nothing readable)
- [38] "Back in Abu Dhabi, MBZUAI and G42 released …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [39] "Global companies compete too. In February 2025, Cohere, …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [40] "And for Egypt, MBZUAI Paris built Nile-Chat, which …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track

**Who is best? Reading the leaderboards**

- [41] "Now the question from the start. If almost …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [42] "Leaderboards rank models on shared tests. The Open …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [43] "Ask the makers, and several of them are …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [44] "Dates matter too, because rankings age fast. TII's …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [45] "This next part is my personal view, and …" · CARD
- [46] "I'll say this once, as an Arabic speaker: …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage

**The bottom line**

- [47] "Three things to remember." · CARD
- [48] "First, Arabic is hard for AI. There's little …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point (already used above)
- [49] "Second, the region's builders take different roads. Jais's …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [50] "Third, read every "number one" claim carefully. The …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [51] "Jais, Falcon and K2 all come from Abu …" · CARD

## s2e02: Who's who of AI in the UAE

`reviewed/2026-s2e02-uae-ai-whos-who-en/` (Arabic: `reviewed/2026-s2e02-uae-ai-whos-who/`). Series 2, AI in the Gulf. **10 of 52 B-roll beats covered (19%)**; 6 usable today; 7 placeable once-per-episode; 42 gaps; 6 CARD.


**Cold open**

- [0] "Three institutions sit at the centre of the …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**Two layers of government**

- [2] "To see how the three came together, start …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [3] "Go back to October 2017, years before ChatGPT. …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [4] "That same month, the UAE announced its National …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [5] "The strategy has eight objectives, from AI across …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [6] "The minister is also Deputy Managing Director of …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [7] "Now the second layer: the emirate of Abu …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [8] "On 22 January 2024, an Abu Dhabi law …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [9] "At its founding, the members included Their Excellencies …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [10] "The council has changed since then. It was …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [11] "Remember those names. You'll see them again, because …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)

**G42, a family of companies**

- [12] "Next, the builder. Picture an airline group: a …" · CARD
- [13] "Fortune reports that G42 was founded in 2018, …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [14] "G42 lists four investors. One is from home: …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [15] "G42 calls itself a "neocloud", a new kind …" · CLIP `heygen-data-center-server-racks-blue`: a neocloud renting AI computing
- [16] "Start with Core42. In October 2023, G42 merged …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [17] "Inception didn't stay merged. In August 2024, G42 …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [18] "Presight is G42's big-data analytics company. It listed …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [19] "Khazna builds data centres, the warehouses of servers …" · CLIP `heygen-data-center-construction-blueprint-digital`: Khazna builds data centres
- [20] "G42 is also building abroad. Core42, its cloud …" · CLIP `heygen-three-data-centers-linked-bridges`: operational sites in several places
- [21] "So step back. One group has had a …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle

**The money and the brains**

- [22] "Now the money, including a deal worth about …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [23] "On 11 March 2024, the AIATC announced MGX, …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [24] "MGX's vice-chair is Khaldoon Al Mubarak, a name …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [25] "And how big is Mubadala itself? It reports …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [26] "Mubadala says MGX has invested in the AI …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [27] "AIP aims to mobilise 30 billion dollars of …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [28] "Its first deal closed in July 2026. With …" · CLIP `heygen-data-center-corridor-blue-light`: buying a data-centre operator
- [29] "And MGX keeps investing. Its board said in …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [30] "Mubadala isn't the only Abu Dhabi state investor …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [31] "Now the research. The Advanced Technology Research Council, …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [32] "Its applied research arm, the Technology Innovation Institute, …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [33] "Then there's MBZUAI, set up in 2019 in …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [34] "These labs keep releasing models. In January 2026, …" · CLIP `arabic-letters-vectors`†: Falcon-H1 Arabic
- [35] "How does this all fit? Back to the …" · CARD

**Dubai's lane**

- [36] "So far, that's mostly Abu Dhabi. Dubai plays …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [37] "In June 2023, Dubai launched the Dubai Centre …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [38] "In spring 2024, Dubai unveiled the Dubai Universal …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [39] "Phase one has practical steps. Every Dubai government …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [40] "Put those together and you can see a …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall

**The US partnership**

- [41] "Finally, the chips. They come from America, and …" · CLIP `chip-export-gate`†: advanced chips as controlled goods released lane by lane
- [42] "Advanced AI chips are subject to US export …" · CLIP `chip-export-gate`†: export controls on advanced chips (already used above)
- [43] "In April 2024, Microsoft announced an investment of …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [44] "The deal sits under an Intergovernmental Assurance Agreement …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [45] "Microsoft says it will invest 15.2 billion dollars …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [46] "The chips are GPUs, the processors that do …" · CLIP `gpu-chip-macro`: the chips are GPUs
- [47] "According to Bloomberg, the US Commerce Department then …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [48] "In May 2025, the UAE-US AI Campus, a …" · CLIP `heygen-data-center-construction-blueprint-digital`: a 5 GW campus unveiled, being built (already used above)
- [49] "Inside the campus sits Stargate UAE, a 1-gigawatt …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [50] "Two newer steps. In July 2026, the US …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [51] "This next part is my personal view, and …" · CARD
- [52] "I've spent 25 years in enterprise software across …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track

**The bottom line**

- [53] "Three things to remember." · CARD
- [54] "One: there are two layers. A federal minister …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [55] "Two: each player has a role. G42 builds …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [56] "Three: American chips and partnerships arrive with security …" · CLIP `chip-export-gate`†: advanced chips as controlled goods released lane by lane (already used above)
- [57] "If this helped, give the video a like, …" · CARD

## s2e03: Saudi Arabia's AI build-out, explained

`reviewed/2026-s2e03-saudi-ai-buildout-en/` (Arabic: `reviewed/2026-s2e03-saudi-ai-buildout/`). Series 2, AI in the Gulf. **15 of 44 B-roll beats covered (34%)**; 9 usable today; 8 placeable once-per-episode; 29 gaps; 5 CARD.


**Cold open**

- [0] "In late 2025, HUMAIN, Saudi Arabia's national AI …" · CLIP `heygen-gpu-server-racks-close-up`†: GPU servers, the hardware the line counts or names
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**From strategy to champion**

- [2] "Start with how the kingdom got here: five …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [3] "The first building block is SDAIA, the Saudi …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [4] "Its research arm, the National Center for AI, …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point
- [5] "In July 2020, the National Strategy for Data …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [6] "According to SDAIA, its 2030 targets include a …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [7] "Then came Arabic AI. NCAI developed ALLaM, a …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point (already used above)
- [8] "Then, on 12 May 2025, Saudi Arabia announced …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [9] "Amin's ambition, as he told CNBC: "We want …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)

**The deal sheet**

- [10] "Next, the partners, and the gap between chips …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [11] "First, two terms. A GPU is a graphics …" · CLIP `gpu-chip-macro`: shows the accelerator die and memory the line describes
- [12] "In May 2025, NVIDIA and HUMAIN announced AI …" · CLIP `gigawatt-campus`: AI factories of up to 500 MW
- [13] "By November 2025, that had become the 600,000 …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [14] "AMD and HUMAIN said they would invest up …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [15] "AWS announced a planned investment of "$5 billion-plus" …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [16] "Qualcomm's deal is about inference. Inference means running …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [17] "xAI plans a 500 megawatt data centre with …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [18] "ALLaM was already on Microsoft's Azure. In August …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [19] "HUMAIN also has a joint venture with Center3, …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [20] "So how many of those chips can actually …" · CLIP `chip-export-gate`†: advanced chips as controlled goods released lane by lane
- [21] "The next concrete step came in October 2026. …" · CLIP `heygen-gpu-server-racks-close-up`†: GPU servers, the hardware the line counts or names (already used above)

**Power, land and money**

- [22] "Chips need somewhere to live. So how big …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line (already used above)
- [23] "Start with the base. Official Saudi data cited …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [24] "CNBC, Fortune and S&P have reported HUMAIN's 2030 …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line (already used above)
- [25] "On the ground, HUMAIN broke ground in Riyadh …" · CLIP `heygen-data-center-construction-blueprint-digital`: ground broken on two sites
- [26] "On the Red Sea coast, DataVolt, a Saudi …" · CLIP `heygen-data-center-construction-blueprint-digital`: a data centre being planned and built, matching an announced or under-construction site (already used above)
- [27] "Here's the easiest way to read all these …" · CARD
- [28] "Now the money. As of August 2025, CNBC …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [29] "Debt is arriving too. HUMAIN signed 2.5 billion …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [30] "This next part is my personal view, and …" · CARD
- [31] "I've watched this region sign big partnerships for …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage

**Arabic AI and the people problem**

- [32] "Chips are only half the story. The other …" · **GAP** (Chips, GPUs and accelerators): Bare chip die on a wafer probe station: a needle card lowers onto the pads under cool light, slow orbit (vendor-specific lines take a source card)
- [33] "Here, the question is who builds and runs …" · CLIP `open-closed-weights`† + `heygen-open-model-library-glowing-data`: ALLaM 7B released with open weights
- [34] "In August 2025, HUMAIN launched HUMAIN Chat on …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [35] "Aramco has its own industrial model, METABRAIN. It …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [36] "Then people. SDAIA's "One Million Saudis in AI" …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [37] "Money for new companies is part of the …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [38] "Put it together from a founder's side. Picture …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns

**Saudi and the UAE: two playbooks**

- [39] "Finally, how Saudi Arabia and the UAE compare, …" · CLIP `gulf-relief-map`‡: several Gulf states at once, as the line covers
- [40] "The consultancy Alvarez and Marsal estimates about 12 …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [41] "By 2030, S&P expects the two countries together …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line (already used above)
- [42] "The two also organise differently. In the UAE, …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [43] "The UAE's 5 gigawatt AI campus is anchored …" · CLIP `heygen-data-center-construction-blueprint-digital`: a data centre being planned and built, matching an announced or under-construction site (already used above)

**The bottom line**

- [44] "Three things to remember." · CARD
- [45] "One: in five years, Saudi Arabia went from …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [46] "Two: the targets are large, up to 3 …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [47] "Three: models like ALLaM and a million trained …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [48] "If this helped, give the video a like, …" · CARD

## s2e04: Sovereign AI: why Gulf states want their own

`reviewed/2026-s2e04-sovereign-ai-en/` (Arabic: `reviewed/2026-s2e04-sovereign-ai/`). Series 2, AI in the Gulf. **26 of 67 B-roll beats covered (39%)**; 7 usable today; 12 placeable once-per-episode; 41 gaps; 6 CARD.


**Cold open**

- [0] "The US and China control more than 90 …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**What sovereign AI means**

- [2] "First, what the phrase actually means." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [3] "NVIDIA, the chipmaker, defines sovereign AI as "a …" · CLIP `sovereign-ai-layers`†: sovereign AI as layers, some owned and some still tethered
- [4] "NVIDIA says the goal is to protect local …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point
- [5] "NVIDIA also lists five ingredients of a national …" · CLIP `sovereign-ai-layers`†: sovereign AI as layers, some owned and some still tethered (already used above)
- [6] "The Carnegie Endowment, a Washington think tank, puts …" · CLIP `sovereign-ai-layers`†: sovereign AI as layers, some owned and some still tethered (already used above)
- [7] "To see what "your own AI" involves, picture …" · CLIP `sovereign-ai-layers`† + `heygen-layered-technology-stack-animation-chips`: the stack of layers (clip shows four slabs; the line lists six)
- [8] "Then comes the cloud, the service that rents …" · CLIP `heygen-layered-technology-stack-animation-chips`: the AI stack in layers, as the line lists them (already used above)
- [9] "Or think of a house you own. The …" · CARD
- [10] "But the power comes from one supplier, who …" · CARD
- [11] "That is why the think tanks treat sovereignty …" · CLIP `sovereign-ai-layers`†: sovereignty as a spectrum: some tethers stay (already used above)
- [12] "The Tony Blair Institute, another think tank, says …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [13] "Tony Blair, the former British prime minister, put …" · CLIP `sovereign-ai-layers`†: sovereign AI as layers, some owned and some still tethered (already used above)

**Why every country wants it**

- [14] "If no country can own every layer, why …" · CLIP `gulf-network-globe`†: the Gulf connected to the wider region
- [15] "Brookings lists four motives: national security, economic competitiveness, …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [16] "Each motive has a plain meaning. National security …" · CLIP `sovereign-data-vault`‡: keeping sensitive data in the country
- [17] "The numbers show why." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [18] "Remember the figure from the start: the Tony …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [19] "Carnegie cites a report by CNAS, a Washington …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [20] "Language matters too. NVIDIA argues that local models …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point (already used above)
- [21] "The Gulf also has a natural edge. The …" · CLIP `gigawatt-campus`: the Gulf's natural edge: energy and land

**Three Gulf playbooks**

- [22] "Now, how three Gulf states are actually doing …" · CLIP `gulf-relief-map`‡: several Gulf states at once, as the line covers
- [23] "The UAE started early. In 2017, the UAE …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [24] "The strategy sets eight objectives. The first is …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [25] "In April 2024, Microsoft invested 1.5 billion dollars …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [26] "Microsoft's Brad Smith joined G42's board. G42 said, …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [27] "In May 2025, a five-gigawatt UAE-US AI Campus …" · CLIP `heygen-data-center-construction-blueprint-digital`: a data centre being planned and built, matching an announced or under-construction site
- [28] "Inside it sits Stargate UAE, a one-gigawatt cluster …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [29] "The UAE has also released open-weight models: the …" · CLIP `heygen-open-model-library-glowing-data`: open models offered for anyone to take, the release the line describes
- [30] "Saudi Arabia took a different route. Its National …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [31] "In May 2025, Saudi Arabia launched HUMAIN under …" · CLIP `heygen-layered-technology-stack-animation-chips`: HUMAIN builds the entire stack (already used above)
- [32] "Its partners include NVIDIA, which plans large AI …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [33] "Qatar's national AI company, Qai, launched in December …" · CLIP `qatar-bay-night`‡: an establishing shot for Qatar without naming a landmark
- [34] "Its mandate is to "develop, manage and invest …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [35] "That same month, Qai and Brookfield, a global …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [36] "Qatar's own Arabic model, Fanar, launched in December …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point (already used above)
- [37] "It comes from QCRI, a research institute at …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [38] "So put the three side by side. The …" · CLIP `gulf-relief-map`‡: several Gulf states at once, as the line covers (already used above)

**How US export rules work**

- [39] "Next, the rulebook that decides who gets the …" · CLIP `chip-export-gate`†: advanced chips as controlled goods released lane by lane
- [40] "Export controls are rules on which countries may …" · CLIP `chip-export-gate`†: advanced chips as controlled goods released lane by lane (already used above)
- [41] "TechCrunch gave examples. Japan and South Korea were …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [42] "It was never enforced. In May 2025, the …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [43] "In November 2025, the data-centre trade publication DCD …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [44] "The same report set the approvals beside the …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [45] "In July 2026, under a US Commerce Department …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [46] "In the US export rulebook, countries sit in …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [47] "UAE government agencies and approved companies can receive …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [48] "The law firm Morgan Lewis notes that the …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [49] "In July 2026, Under Secretary Jeffrey Kessler, head …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [50] "Then, in November 2026, a new US rule …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [51] "New licence requirements apply to Brazil, Indonesia, Malaysia, …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [52] "According to the consultancy EY, the UAE still …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [53] "The Tony Blair Institute sums up the bargain. …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [54] "And the bargain runs both ways. Brookings, in …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage

**Owned and rented layers**

- [55] "Finally, the hard question: which layers can a …" · CLIP `sovereign-ai-layers`†: sovereign AI as layers, some owned and some still tethered (already used above)
- [56] "Brookings warns that sovereign AI can become "a …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [57] "Carnegie is specific about the UAE. It says …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [58] "Seloom puts it in two short lines. "The …" · CLIP `sovereign-ai-layers`†: chips and cloud rented, other layers owned (already used above)
- [59] "Then there is physical risk. In March 2026, …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [60] "And people. The Atlantic Council and Seloom both …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [61] "The Atlantic Council names "continued reliance on expatriate …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [62] "The Gulf now sits on the other side …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [63] "So what does a working plan look like? …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [64] "Here is a made-up example of how that …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [65] "This next part is my personal view, and …" · CARD
- [66] "From my years selling software across this region, …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [67] "For chips, most countries everywhere rely on a …" · CLIP `heygen-silicon-wafer-under-gold-light`: chips come from a few suppliers

**The bottom line**

- [68] "Three things to remember." · CARD
- [69] "First, sovereign AI is a spectrum, not total …" · CLIP `sovereign-ai-layers`†: sovereign AI as layers, some owned and some still tethered (already used above)
- [70] "Second, the UAE, Saudi Arabia and Qatar all …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [71] "Third, advanced chips come with conditions, and for …" · CLIP `chip-export-gate`†: advanced chips as controlled goods released lane by lane (already used above)
- [72] "If this helped, give the video a like, …" · CARD

## s2e05: The Gulf's AI data centre boom

`reviewed/2026-s2e05-gulf-data-centres-en/` (Arabic: `reviewed/2026-s2e05-gulf-data-centres/`). Series 2, AI in the Gulf. **34 of 82 B-roll beats covered (41%)**; 25 usable today; 11 placeable once-per-episode; 48 gaps; 6 CARD.


**Cold open**

- [0] "A single AI data centre can use as …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**What a gigawatt of AI means**

- [2] "First, the basics. A data centre is a …" · CLIP `data-centre-hall`† + `heygen-data-center-corridor-blue-light`: a realistic hall of servers, where the line says the work runs
- [3] "A hyperscale AI centre, meaning a giant site …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line (already used above)
- [4] "So what is a megawatt here? The consultancy …" · CLIP `power-cost-meters`‡: a megawatt: power for the hall
- [5] "Here is a simple way to picture it. …" · CARD
- [6] "Across the world, this adds up. The IEA …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [7] "In energy terms, the IEA puts that at …" · CLIP `power-cost-meters`‡: electricity metered for compute, the energy-per-use point of the line (already used above)
- [8] "One more idea: distance. Latency is the delay …" · CLIP `subsea-cable`‡: latency: data travelling a physical distance
- [9] "That second kind of work has a name: …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [10] "That is why a Gulf site can serve …" · CLIP `subsea-cable`‡ + `gulf-network-globe`†: serving users far away

**The UAE bet: Stargate, Khazna, Microsoft**

- [11] "Now to the biggest single plan in the …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [12] "Stargate UAE was announced on 22 May 2025. …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [13] "That cluster sits inside a much bigger plan, …" · CLIP `heygen-data-center-construction-blueprint-digital`: a data centre being planned and built, matching an announced or under-construction site
- [14] "Who does what? According to G42, it builds …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [15] "The split between building and operating is worth …" · CLIP `gigawatt-campus`: the builder delivers land, power and shell (already used above)
- [16] "The first stage is 200 megawatts. When it …" · CLIP `heygen-data-center-construction-blueprint-digital`: a data centre being planned and built, matching an announced or under-construction site (already used above)
- [17] "In October 2025, G42 said construction was "well …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [18] "Mubadala, the Abu Dhabi investor, said first-phase construction …" · CLIP `heygen-data-center-construction-blueprint-digital`: a data centre being planned and built, matching an announced or under-construction site (already used above)
- [19] "The price has grown. In January 2026, His …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [20] "In January 2026, G42's chief executive, Peng Xiao, …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [21] "He said the chips would be mostly NVIDIA's, …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [22] "The goal is the full 5 gigawatts." · CLIP `heygen-data-center-construction-blueprint-digital`: a data centre being planned and built, matching an announced or under-construction site (already used above)
- [23] "Beyond Stargate, Khazna plans more than 1 gigawatt …" · CLIP `heygen-data-center-construction-blueprint-digital`: a data centre being planned and built, matching an announced or under-construction site (already used above)
- [24] "At home, Khazna is developing large sites in …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [25] "Microsoft and G42 also announced 200 megawatts in …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [26] "Microsoft said in November 2025 that this capacity …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [27] "Buildings also need people. Microsoft says it has …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [28] "In Dubai, Knight Frank notes a hyperscale facility …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [29] "How tight is the market? Knight Frank said …" · CLIP `data-centre-hall`† + `heygen-data-center-server-racks-blue`: a tight market: full server halls
- [30] "Part of the reason is supply. Knight Frank …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall

**Saudi Arabia's HUMAIN and the rest of the Gulf**

- [31] "Next, Saudi Arabia, and then a quick tour …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [32] "HUMAIN was launched in May 2025 as a …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [33] "HUMAIN has secured 211 plots of land across …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [34] "HUMAIN has also said its land in the …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line (already used above)
- [35] "The partner list is long. A few matter …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [36] "In August 2026, AWS said it would make …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [37] "It has a 1-gigawatt joint venture with stc, …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [38] "A joint venture is a company that two …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [39] "And xAI, the company behind the chatbot Grok, …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [40] "The global clouds are arriving too. A cloud …" · CLIP `heygen-three-data-centers-linked-bridges`: separate data centres linked: cloud regions, zones and redundancy
- [41] "AWS puts its planned investment in that region …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [42] "Microsoft said in August 2026 that its Saudi …" · CLIP `heygen-three-data-centers-linked-bridges`: separate data centres linked: cloud regions, zones and redundancy (already used above)
- [43] "Around the Gulf: in Oman, a consortium led …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [44] "In Qatar, the national AI company Qai formed …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [45] "In Kuwait, power is the planning question. According …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [46] "Its UAE region followed in 2022." · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place

**Where the power comes from**

- [47] "So where does all this electricity come from, …" · CLIP `gigawatt-campus` + `solar-power-ai`‡: AI capacity measured in power, the megawatt/gigawatt point of the line
- [48] "In Saudi Arabia, DCD reports that Riyadh will …" · CLIP `power-cost-meters`‡: electricity price for data centres (already used above)
- [49] "In Oman, the Salalah project plans power of …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [50] "Kuwait shows the other side: a grid under …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [51] "The substations follow a 2023 agreement with Google …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [52] "AGBI puts the cost at more than 71.5 …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [53] "So power shapes the map: subsidised prices in …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line (already used above)

**Heat, water and resilience**

- [54] "Now the hard part: what can go wrong." · **GAP** (Hallucination and AI errors): Proof-reader's desk: a magnifier glides over a stack of printed pages and sets a few aside under an amber lamp (nothing readable)
- [55] "Computers like it cool. ASHRAE, the engineering body, …" · CLIP `liquid-cooling`: coolant carrying heat away, matching the cooling/water line
- [56] "Above that range, operators have to work harder, …" · CLIP `liquid-cooling`: coolant carrying heat away, matching the cooling/water line (already used above)
- [57] "Two groups looked at the heat: Rest of …" · **GAP** (Heat, cooling and water): Rooftop evaporative cooling towers of a desert data centre at noon: vapour plumes, heat shimmer, slow crane up
- [58] "They also found that nearly all Saudi data …" · **GAP** (Heat, cooling and water): Rooftop evaporative cooling towers of a desert data centre at noon: vapour plumes, heat shimmer, slow crane up
- [59] "Cooling needs water. Citing the market research firm …" · CLIP `liquid-cooling`: coolant carrying heat away, matching the cooling/water line (already used above)
- [60] "The UAE alone is expected to use 61 …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [61] "Gulf summers push operators toward evaporative cooling, which …" · **GAP** (Heat, cooling and water): Rooftop evaporative cooling towers of a desert data centre at noon: vapour plumes, heat shimmer, slow crane up
- [62] "It works like sweat on skin. Water evaporates …" · CARD
- [63] "Khazna says it is exploring reuse of treated …" · **GAP** (Heat, cooling and water): Rooftop evaporative cooling towers of a desert data centre at noon: vapour plumes, heat shimmer, slow crane up
- [64] "Khazna also says its modular building method reduces …" · **GAP** (Heat, cooling and water): Rooftop evaporative cooling towers of a desert data centre at noon: vapour plumes, heat shimmer, slow crane up
- [65] "Then came the strikes. In March 2026, AWS …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [66] "To understand the damage, you need one term. …" · CLIP `heygen-three-data-centers-linked-bridges`: an availability zone: separate groups of data centres (already used above)
- [67] "According to AWS updates reported by The Register, …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [68] "In September 2026, AWS said it could not …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [69] "AWS says it is replacing the affected infrastructure, …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [70] "Here is a made-up example of what that …" · CLIP `heygen-three-data-centers-linked-bridges`: records kept in only one zone vs several (already used above)

**What it means for a business in the region**

- [71] "So what does all this mean if you …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [72] "Local cloud regions bring two promises. Microsoft describes …" · CLIP `sovereign-data-vault`‡ + `data-residency-gates`†: data physically kept and guarded in-country
- [73] "Picture a made-up ministry in Riyadh that must …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country (already used above)
- [74] "And Knight Frank says Abu Dhabi's Digital Strategy …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country (already used above)
- [75] "Abu Dhabi's government says the strategy is backed …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [76] "The growth story continues. In its mid-2026 report, …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line (already used above)
- [77] "Quadrupling means four times the live capacity." · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [78] "When you read these figures, three words matter. …" · CLIP `heygen-data-center-construction-blueprint-digital`: planned vs in development (already used above)
- [79] "There is a tension here. Residency rules ask …" · CLIP `heygen-three-data-centers-linked-bridges`: separate data centres linked: cloud regions, zones and redundancy (already used above)
- [80] "This next part is my personal view, and …" · CARD
- [81] "I've worked in this region's technology business for …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus

**The bottom line**

- [82] "Three things to remember." · CARD
- [83] "One: AI data centres are measured in power. …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line (already used above)
- [84] "So where the power comes from, and what …" · CLIP `solar-power-ai`‡: energy for AI built at scale, the power-source point of the line (already used above)
- [85] "Two: the Gulf's plans are enormous. They include …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [86] "Three: heat, water and resilience are part of …" · CLIP `heygen-three-data-centers-linked-bridges`: separate data centres linked: cloud regions, zones and redundancy (already used above)
- [87] "If this helped, give the video a like, …" · CARD

## s2e06: AI rules in the Gulf: what businesses need to know

`reviewed/2026-s2e06-ai-rules-in-the-gulf-en/` (Arabic: `reviewed/2026-s2e06-ai-rules-in-the-gulf/`). Series 2, AI in the Gulf. **12 of 84 B-roll beats covered (14%)**; 1 usable today; 4 placeable once-per-episode; 72 gaps; 6 CARD.


**Cold open**

- [0] "In the UAE, one AI tool can fall …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [1] "By the end, you'll have a clear map …" · CLIP `gulf-relief-map`‡: several Gulf states at once, as the line covers
- [2] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**One region, many rulebooks**

- [3] "Quick note: this is information, not legal advice. …" · CARD
- [4] "First, why there is no single "Gulf AI …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [5] "The law firm Stephenson Harwood counts four data …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [6] "One covers the mainland, what lawyers call onshore. …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall
- [7] "Here's what that means in practice. Move personal …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line
- [8] "Saudi Arabia is the fourth. Each regime has …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [9] "The law firm HFW warns that a "one …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [10] "Here's how different they are. Ask a basic …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [11] "DIFC and ADGM allow "legitimate interests." That means …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [12] "Four regimes, three answers." · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [13] "Now the most important split for AI. Data …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [14] "According to Stephenson Harwood, of those four regimes, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [15] "And not every state has a general law. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in

**The UAE, three systems in one country**

- [16] "Next, the UAE's three systems, starting with the …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [17] "It is the federal Personal Data Protection Law, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [18] "The official portal says it was issued in …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [19] "But a law like this needs Executive Regulations. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [20] "As of 26 November 2026, they had not …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [21] "Penalty amounts come separately. The law leaves them …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [22] "The law's text already lists duties. You need …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [23] "It also asks for a Data Protection Officer, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [24] "It doesn't cover everything. Government data is out. …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [25] "Then there's the regulator." · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [26] "In June 2026, the UAE approved a new …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [27] "It takes over functions from three bodies, including …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [28] "Its mandate includes proposing policies and laws, and …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [29] "Finally, the principles documents. The UAE AI Charter …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [30] "The UAE AI Office's 2022 ethics guidelines set …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in

**DIFC and ADGM, where AI rules get specific**

- [31] "So where do the rules actually name AI? …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [32] "The DIFC's Regulation 10 was enacted in September …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [33] "According to Stephenson Harwood, it moved to full …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [34] "It assigns three roles. The Provider builds or …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [35] "Deployers or Operators must give users clear notice …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [36] "Firms must also keep a register of AI …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [37] "High-risk systems can't be sold commercially unless they …" · CLIP `governance-checks`†: audit and certification before sale
- [38] "High-risk processing also needs an "autonomous systems officer," …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [39] "And the regulator is checking. Stephenson Harwood describes …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [40] "That review is one part of a bigger …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [41] "Next door in Abu Dhabi, ADGM has a …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [42] "The same firm counts one published fine so …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [43] "On AI, ADGM's guidance names it as a …" · CLIP `governance-checks`†: impact assessment for new technology (already used above)
- [44] "Now the rule behind that opening example: moving …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [45] "In January 2026, the Qatar Financial Centre, ADGM …" · CLIP `data-residency-gates`†: adequacy lists between zones (already used above)
- [46] "But neither the DIFC nor ADGM list includes …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [47] "Onshore UAE has written visa rules into law. …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus

**Saudi Arabia and the rest of the Gulf**

- [48] "Now Saudi Arabia, where enforcement is already under …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [49] "The Saudi PDPL took effect in September 2023. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [50] "Breaches must reach SDAIA within 72 hours. Fines …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [51] "And it is being enforced. SDAIA says it …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [52] "Notice how differently the regulators show their enforcement. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [53] "Back to our passport. Saudi Arabia also asks …" · CLIP `data-residency-gates`†: data leaving only for listed purposes (already used above)
- [54] "On AI, SDAIA published ethics principles in 2023. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [55] "The top level, unacceptable risk, includes social profiling …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [56] "The rules keep moving. In October 2026, SDAIA …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [57] "SDAIA has also published guidelines on generative AI, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [58] "In May 2026, SDAIA issued Deepfakes Guidelines. A …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [59] "Then there's an idea that sounds like diplomacy. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [60] "Let's finish the map with the rest of …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [61] "Oman's law, Royal Decree 6 of 2022, took …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [62] "Bahrain's data law is Law No. 30 of …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [63] "In Kuwait, with no general data law, the …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [64] "Now put the breach clocks side by side, …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus

**Banks first, the sector rules**

- [65] "Now the most detailed AI guidance we found. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [66] "The Central Bank of the UAE published an …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [67] "The note says boards and senior management are …" · CLIP `heygen-empty-boardroom-table-dark-blue`§: boards and senior management accountable
- [68] "Models should be bias-tested, meaning checked for unfair …" · CLIP `governance-checks`†: bias testing each year (already used above)
- [69] "The note says banks stay responsible for outsourced …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [70] "So if you sell AI to a bank …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [71] "This next part is my personal view, and …" · CARD
- [72] "I sold software to banks in this region …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [73] "A list of every model. A human who …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [74] "The law's text is already published, so the …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in

**Two cases: a bank and a hospital**

- [75] "Let's put the map to work with two …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [76] "First, a bank in Dubai puts an AI …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [77] "Say it is licensed by the UAE central …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [78] "Which data law covers the conversation? The federal …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [79] "Now move the same chatbot to a firm …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [80] "Second case: a hospital in Riyadh uses AI …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [81] "Now say the AI vendor processes the records …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [82] "Put the same hospital in the UAE, and …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [83] "Two cases, one pattern. The same AI tool …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in

**The bottom line**

- [84] "Three things to remember." · CARD
- [85] "One: there is no single Gulf AI law. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [86] "Two: of the rules we covered, the most …" · CLIP `governance-checks`†: an AI system tested and formally approved before use (already used above)
- [87] "Three: moving data is the hard part. Think …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [88] "And again, this is information, not legal advice." · CARD
- [89] "If this helped, give the video a like, …" · CARD

## s2e07: AI beyond the UAE and Saudi Arabia

`reviewed/2026-s2e07-beyond-uae-and-saudi-en/` (Arabic: `reviewed/2026-s2e07-beyond-uae-and-saudi/`). Series 2, AI in the Gulf. **14 of 56 B-roll beats covered (25%)**; 5 usable today; 8 placeable once-per-episode; 42 gaps; 6 CARD.


**Cold open**

- [0] "Jordan has 68 AI projects, and it publishes …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**Qatar: capital and an Arabic voice**

- [2] "First stop: Qatar, which writes big cheques and …" · CLIP `qatar-bay-night`‡: an establishing shot for Qatar without naming a landmark
- [3] "Qatar's national AI strategy started in a research …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [4] "In May 2024, His Excellency Mohammed bin Ali …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [5] "Then the money got bigger. In December 2025, …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [6] "It covers Qatar and some international markets. Brookfield's …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [7] "The wealth fund also buys into AI companies. …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [8] "Now the Arabic voice. Fanar is Qatar's Arabic …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point
- [9] "According to QCRI's paper, the first Fanar release …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [10] "The 9-billion model is openly published under the …" · CLIP `heygen-open-model-library-glowing-data`: open models offered for anyone to take, the release the line describes
- [11] "QCRI announced Fanar 2.0 in December 2025, with …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [12] "Qatar also rents global capacity. PwC cites Microsoft's …" · CLIP `heygen-three-data-centers-linked-bridges`: renting a global cloud region
- [13] "So Qatar does two things at once. Think …" · CARD
- [14] "Building your own house takes longer. But it …" · CARD

**Kuwait, Bahrain, Oman: three playbooks**

- [15] "Next, three smaller Gulf states, each with a …" · CLIP `gulf-relief-map`‡: several Gulf states at once, as the line covers
- [16] "Kuwait chose partnership. In March 2025, Microsoft signed …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [17] "Under the deal, government employees are to get …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [18] "Kuwait's wealth fund also looks abroad. In June …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [19] "On rules, the AI Regulation Map tracker says …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [20] "Bahrain went rules first. In July 2025, its …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [21] "The policy has four pillars: legal compliance, adoption, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [22] "Oman is building national pieces. In September 2024, …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [23] "In September 2025, Oman announced MueenAI, an Omani …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [24] "In 2026, a Royal Decree created an AI …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [25] "So what changes for a company working across …" · CLIP `gulf-relief-map`‡: several Gulf states at once, as the line covers (already used above)

**Egypt and Jordan: talent and delivery**

- [26] "Now to Egypt and Jordan, where the story …" · CLIP `mena-orbit-night`‡: the wider region (Nile, Levant, Türkiye, Gulf) the line turns to
- [27] "Egypt's National Council for AI launched the second …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [28] "The 2030 targets include more than 30,000 trained …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [29] "Alongside the strategy, Microsoft pledged to train and …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [30] "Then came the model. In February 2026, Egypt …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [31] "Officials said Karnak tops Arabic models in the …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [32] "In August 2026, the ministry launched a pilot …" · CLIP `heygen-open-model-library-glowing-data`: open models offered for anyone to take, the release the line describes (already used above)
- [33] "It can run inside local data centres. And …" · CLIP `heygen-open-model-library-glowing-data`: open models offered for anyone to take, the release the line describes (already used above)
- [34] "Jordan's lesson is tracking. Jordan's AI plan started …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [35] "In October 2026, His Excellency Sami Smeirat, Minister …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [36] "The projects are practical: the Siraj education platform, …" · **GAP** (Heat, cooling and water): Rooftop evaporative cooling towers of a desert data centre at noon: vapour plumes, heat shimmer, slow crane up
- [37] "Jordan also has a private-sector example: Mawdoo3, a …" · CLIP `arabic-letters-vectors`†: Arabic text turned into model coordinates, the Arabic-AI point (already used above)
- [38] "What do Egypt and Jordan have in common? …" · **GAP** (Power, grids and data-centre build-out): Night substation at a desert data-centre campus: transformers humming in heat shimmer, a high-voltage bus leading into a lit hall

**Türkiye: the industrial-scale plan**

- [39] "Next, Türkiye, with an industrial-scale plan." · CLIP `mena-orbit-night`‡: the wider region (Nile, Levant, Türkiye, Gulf) the line turns to (already used above)
- [40] "Türkiye published its AI Action Plan in August …" · **GAP** (Government services and public-sector AI): Quiet government service centre after hours: empty waiting seats, one self-service kiosk glowing, a gold light travelling into the back office
- [41] "It targets at least one gigawatt of AI …" · CLIP `gigawatt-campus`: AI capacity measured in power, the megawatt/gigawatt point of the line
- [42] "On skills, it aims for 10,000 advanced AI …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [43] "A National AI Board, chaired by the President, …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [44] "Kacır said around 9,000 researchers have used the …" · CLIP `heygen-gpu-server-racks-close-up`†: GPU servers, the hardware the line counts or names
- [45] "Türkiye also builds its own models, some with …" · **GAP** (Open-source and model licences): A sealed storage drive handed across a library loan desk beside a closed, bound terms booklet (hands only, nothing readable)
- [46] "Kumru, from the startup VNGRS, has 7.4 billion …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [47] "HAVELSAN, a Turkish defence-technology company, has a platform …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [48] "Why does this matter for the region? Türkiye …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly

**Morocco and the scorecard**

- [49] "Finally, Morocco, and then the scorecard." · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [50] "Morocco wants AI to add 100 billion dirhams …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [51] "The work runs through a network of AI …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [52] "Morocco plans close to a gigawatt of data-centre …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [53] "So, the scorecard. Capital: Qatar and Kuwait use …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [54] "This next part is my personal view." · CARD
- [55] "On models, I don't think it's either-or. Renting …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [56] "And I'm proud to see so many countries …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly

**The bottom line**

- [57] "Three things to remember." · CARD
- [58] "One: beyond the UAE and Saudi Arabia, countries …" · CLIP `mena-orbit-night`‡: the wider region (Nile, Levant, Türkiye, Gulf) the line turns to (already used above)
- [59] "Two: several mix both. They rent global compute, …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [60] "Three: the plans are big, but many pieces …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [61] "If this helped, give the video a like, …" · CARD

## s3e01: 10 questions to ask any AI vendor before you buy

`reviewed/2026-s3e01-questions-for-ai-vendors-en/` (Arabic: `reviewed/2026-s3e01-questions-for-ai-vendors/`). Series 3, AI for Decision-Makers. **18 of 75 B-roll beats covered (24%)**; 1 usable today; 8 placeable once-per-episode; 57 gaps; 9 CARD.


**Cold open**

- [0] "Even with UAE data residency, your logins and …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**Why buying AI is different**

- [2] "First, why buying AI needs its own checklist." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [3] "This episode is informational only. It is not …" · CARD
- [4] "A demo shows you the best case. A …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [5] "NIST, the US government standards agency, released its …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [6] "ISO, the international standards body, published a standard …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [7] "So what counts as an AI system? The …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [8] "The OECD's AI Principles were adopted in May …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [9] "The UK government's 2020 procurement guidelines list ten …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [10] "The US Office of Management and Budget issued …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [11] "It sets out how federal agencies buy AI." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [12] "In the Gulf, the Central Bank of the …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [13] "Dubai adds its own layer. In September 2024, …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [14] "There is one more reason buying AI is …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [15] "Now, the scorecard." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)

**Your data**

- [16] "Questions one and two are about your data." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [17] "Question one: will you train on our data?" · CLIP `training-descent`†: training as error reduction, the learning step the line describes
- [18] "Training is how a model learns from examples. …" · CLIP `training-descent`†: training as error reduction, the learning step the line describes (already used above)
- [19] "The US memo tells agencies to make contracts …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [20] "SDAIA, Saudi Arabia's data and AI authority, says …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [21] "Here is how one vendor words it. OpenAI's …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [22] "An OpenAI post from November 2025 adds, "unless …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [23] "Question two: where is our data stored, and …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [24] "Those are two separate questions. Here is the …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [25] "Think of leasing a car. It is registered …" · CARD
- [26] "If the engine work happens in another country, …" · CARD
- [27] "OpenAI makes this split itself. Its help page …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [28] "The vendor's own wording matters here. Asked whether …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [29] "In November 2025, the tech news site Computerworld …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [30] "Microsoft announced in October 2025 that Microsoft 365 …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country
- [31] "The UAE central bank's guidance also refers to …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country (already used above)

**Proof, not promises**

- [32] "Questions three and four turn claims into evidence." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [33] "Question three: what certificates can you show, and …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [34] "SOC 2 is an independent auditor's report on …" · CLIP `governance-checks`†: an AI system tested and formally approved before use
- [35] "Then there are the two types. The AICPA, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [36] "Vendors often list several reports and certificates at …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [37] "The AICPA also says it is looking into …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [38] "Back to the car. The dealer's "certified" badge …" · CARD
- [39] "Certificates have a defined scope too. SGS, a …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [40] "SGS says the scope covers specific AI uses, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [41] "In the Dubai International Financial Centre, or DIFC, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [42] "The DIFC's guidance also names the parties in …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [43] "The DIFC's FAQ, which says it is guidance …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [44] "Question four: how did you test accuracy, and …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [45] "NIST lists "confabulation" as a generative AI risk. …" · CLIP `desert-mirage`‡: the eye confidently sees what is not there: a fluent false answer
- [46] "The US memo goes further. Agencies test with …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [47] "The UK guidance asks buyers to define acceptable …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [48] "The Open Contracting guidance suggests scoring bids on …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [49] "The UAE central bank expects bias testing once …" · CLIP `governance-checks`†: an AI system tested and formally approved before use (already used above)

**When things go wrong**

- [50] "Questions five to seven assume something will break." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [51] "Question five: where is the human, and can …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes
- [52] "The UAE central bank defines three oversight models. …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes (already used above)
- [53] "The bank says firms should "at all times …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [54] "A summary of Qatar's guideline by law firm …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [55] "Question six: what happens when it fails, or …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [56] "NIST suggests asking for notice of serious incidents. …" · CLIP `heygen-server-hall-one-dark-row`§: serious incidents and service levels
- [57] "Models also change underneath you. SDAIA warns that …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [58] "Question seven: can we, and our regulator, audit …" · CLIP `governance-checks`†: an AI system tested and formally approved before use (already used above)
- [59] "The UAE central bank expects audit rights in …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [60] "These AI rules sit on top of older …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [61] "This next part is my personal view, and …" · CARD
- [62] "The off switch and the update notice are …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [63] "And how will they tell you before the …" · **GAP** (Models, releases and how LLMs work): A dark lab wall of identical server blades; one blade's status lights ripple as it answers, slow dolly
- [64] "So my question to you: in your last …" · CARD

**The exit, the bill and the risk**

- [65] "Finally, questions eight to ten: leaving, paying and …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [66] "Question eight: how do we leave?" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [67] "The US memo lists protections against lock-in. These …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [68] "The UAE central bank asks firms to try …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [69] "Question nine: what will we really pay?" · CLIP `inference-meter`†: every answer adds to a running bill, the inference-cost point
- [70] "The US memo favours no minimum spend and …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [71] "Pricing can also hide in features. As of …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [72] "Question ten: who carries the risk if something …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [73] "The UK guidance says, "Allocate risk to the …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [74] "An indemnity is a vendor's promise to cover …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [75] "Google Cloud described two indemnities that year, one …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [76] "The frameworks also say who carries what. Under …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [77] "The UAE central bank says firms should remain …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus

**The bottom line**

- [78] "Three things to remember." · CARD
- [79] "One: stored is not processed. The frameworks ask …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [80] "Two: proof, not promises. The standards point to …" · CLIP `governance-checks`†: an AI system tested and formally approved before use (already used above)
- [81] "Three: the bad day is planned before signing. …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [82] "Ten questions, one scorecard, and a much better …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [83] "If this helped, please like the video, then …" · CARD

## s3e02: What AI really costs: licences, cloud, people and hidden costs

`reviewed/2026-s3e02-what-ai-really-costs-en/` (Arabic: `reviewed/2026-s3e02-what-ai-really-costs/`). Series 3, AI for Decision-Makers. **13 of 54 B-roll beats covered (24%)**; 7 usable today; 9 placeable once-per-episode; 41 gaps; 7 CARD.


**Cold open**

- [0] "What does AI really cost? Gartner, a research …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**The sticker price**

- [2] "First, the price you see in the showroom." · CARD
- [3] "Think of buying AI like buying cars for …" · CARD
- [4] "The sticker price is usually a seat licence. …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [5] "As of late 2026, Microsoft's US page lists …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [6] "For firms with up to 300 users, Microsoft …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [7] "OpenAI, the maker of ChatGPT, announced Premium seats …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [8] "Google went the other way. In January 2025, …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [9] "Microsoft's enterprise page also cites a study it …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [10] "For us in the Gulf, remember these are …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [11] "But the seat is not always the whole …" · CLIP `inference-meter`†: every answer adds to a running bill, the inference-cost point
- [12] "That usage is often measured in tokens, the …" · CLIP `inference-meter`† + `token-stream`†: every answer adds to a running bill, the inference-cost point

**The fuel: rented computing**

- [13] "Next, the fuel: the computing power underneath." · CLIP `heygen-gpu-server-racks-close-up`†: GPU servers, the hardware the line counts or names
- [14] "Most AI runs on GPUs. These are graphics …" · CLIP `gpu-chip-macro`: shows the accelerator die and memory the line describes
- [15] "Here is why that fuel budget is hard …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [16] "AWS, Amazon's cloud business, cut its pay-as-you-go GPU …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [17] "Then, in January 2026, Techstrong, a technology news …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [18] "To make that concrete: one such server holds …" · CLIP `heygen-gpu-server-racks-close-up`†: GPU servers, the hardware the line counts or names (already used above)
- [19] "So cloud GPU prices move in both directions. …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [20] "For us in the Gulf, the question is …" · CLIP `heygen-data-center-server-racks-blue` + `data-centre-hall`†: rows of servers in a data centre, where the line says the work runs
- [21] "Computing infrastructure is also where most of the …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [22] "Gartner adds a twist. It says generative AI …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [23] "Budgets slip here too. IDC surveyed almost 1,600 …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor

**The iceberg**

- [24] "Now the part of the bill that sits …" · CARD
- [25] "Start with data. In a 2024 Gartner survey …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [26] "Then integration: connecting AI to the systems you …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [27] "Integration also changes the old choice between building …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [28] "Then insurance: security and compliance." · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [29] "IBM, the technology company, publishes a yearly study …" · CLIP `heygen-card-glass-vault-gold-tokens`§: the cost of a data breach
- [30] "IBM also found that 97 per cent of …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [31] "In the Middle East, IBM says the average …" · CLIP `heygen-card-glass-vault-gold-tokens`§: value or data draining away in a breach (already used above)
- [32] "Security is now becoming its own AI budget …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [33] "Gartner predicts that by 2029, over half of …" · CLIP `prompt-injection`†: attacks on AI agents
- [34] "And there are inspections: who checks the AI …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am

**People take 70 per cent of the effort**

- [35] "Now the line that takes the most effort: …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [36] "BCG studies what top AI performers do differently. …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [37] "Yet BCG found less than one-third of companies …" · CLIP `office-ai-work`: the mix of tasks inside a job changing, not the people leaving
- [38] "Redesigning work matters too. McKinsey calls about 6 …" · CLIP `office-ai-work` + `work-tasks-shift`†: the mix of tasks inside a job changing, not the people leaving
- [39] "Focus is a people cost too. BCG found …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [40] "And the drivers are not only in IT. …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [41] "Our region offers some public examples. Abu Dhabi's …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [42] "In Saudi Arabia, the Saudi Data and Artificial …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [43] "This next part is my personal view, and …" · CARD

**Where the money is lost, and found**

- [44] "Finally, what the surveys say about money lost …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [45] "In 2024, Gartner made a prediction about generative …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [46] "In 2025, Gartner made a second prediction. Over …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [47] "Why are costs so hard to predict? In …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [48] "In January 2026, Gartner also looked ahead to …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [49] "And the returns? McKinsey's 2026 survey found 37 …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [50] "IDC found only 15 per cent had more …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [51] "Part of the problem is visibility." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [52] "Deloitte found 71 per cent of companies track …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [53] "Finance chiefs are noticing. IDC says chief financial …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [54] "In our region, the spending keeps growing. IDC …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [55] "So what do these findings mean for a …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor

**The bottom line**

- [56] "Three things to remember." · CARD
- [57] "One: the licence is the sticker price. Usage …" · CLIP `inference-meter`†: every answer adds to a running bill, the inference-cost point (already used above)
- [58] "Two: much of the cost sits below the …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [59] "Three: people take the most effort. BCG's top …" · CLIP `office-ai-work`: the mix of tasks inside a job changing, not the people leaving (already used above)
- [60] "If this helped, please like the video, then …" · CARD

## s3e03: Data residency: why where your data lives decides which AI you can use

`reviewed/2026-s3e03-data-residency-en/` (Arabic: `reviewed/2026-s3e03-data-residency/`). Series 3, AI for Decision-Makers. **24 of 68 B-roll beats covered (35%)**; 5 usable today; 5 placeable once-per-episode; 44 gaps; 9 CARD.


**Cold open**

- [0] "Your AI vendor says your data stays in …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD
- [2] "One note first. This episode describes what published …" · CARD

**Three words that get mixed up**

- [3] "First, three words people use as if they …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [4] "Start with localisation. The OECD, an international organisation …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [5] "For a 2022 study, it used this one: …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [6] "The OECD sorts these rules into three types." · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [7] "One: keep a copy at home, but copies …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [8] "Two: store at home, and send or process …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [9] "Three: store and process at home, with transfers …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country
- [10] "The OECD counted 92 such measures by 2021. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [11] "Now the other two words. IBM, the US …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [12] "Data sovereignty, IBM says, is the principle that …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country (already used above)
- [13] "IBM adds that residency often comes from a …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [14] "Residency alone does not settle whose law applies. …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [15] "The Gulf has its own version of that …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [16] "For a Gulf buyer, this matters. Several rules …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [17] "So here is a working shorthand. Residency is …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns

**What must stay home in the Gulf**

- [18] "Next, what kinds of data some Gulf rules …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [19] "These are examples, not a full list." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [20] "Health data in the UAE comes first. The …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [21] "Its Article 13 covers health data linked to …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [22] "Breaking that rule carries a penalty of between …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [23] "Latham and Watkins, an international law firm, reports …" · **GAP** (Health data and hospitals): Hospital records room at night: locked steel cabinets, one server cabinet glowing behind glass, dolly along the aisle
- [24] "Now banks. The Central Bank of the UAE …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [25] "It says banks must keep the Master System …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country (already used above)
- [26] "Customer confidential data may not be shared outside …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country (already used above)
- [27] "In Qatar, the newspaper Gulf Times reports on …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [28] "Saudi Arabia works differently, and its rules are …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [29] "A transfer needs a permitted purpose, and must …" · **GAP** (Courts and legal filings): Empty wood-panelled courtroom at dusk, a tall stack of bound filings on the bench, slow push-in
- [30] "The detailed rules came in a transfer regulation …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [31] "Where the rule lives has also moved. The …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [32] "Then there is a proposal. In October 2026, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [33] "Draft Article 23 would add an express requirement …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country (already used above)
- [34] "Reed Smith, another law firm, says the wording …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in

**Storage is not processing**

- [35] "Now the core idea. Where data sits, and …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [36] "Inference is the moment an AI model reads …" · CLIP `neural-layers`†: a trained network passing a signal layer by layer to an answer
- [37] "OpenAI separates the two. Data residency, in its …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [38] "Think of a bank safe-deposit box. Your documents …" · CARD
- [39] "Even then, the courier's address label may be …" · CARD
- [40] "That label is the small print. OpenAI says …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [41] "They also include outside connections, such as apps …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [42] "As of November 2026, OpenAI lists three inference-residency …" · CLIP `heygen-three-data-centers-linked-bridges`: separate data centres linked: cloud regions, zones and redundancy
- [43] "OpenAI's developer documentation puts it in one sentence: …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [44] "Residency also has a price. As of late …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [45] "A dated example. On 19 October 2026, Emirates …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [46] "Microsoft, in October 2025, announced in-country processing for …" · CLIP `sovereign-data-vault`‡: data physically kept and guarded in-country (already used above)
- [47] "Other vendors use different switches. Anthropic, the company …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [48] "Global can run in any available geography. As …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [49] "Google Cloud says a request to a global …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns

**What is actually in the region**

- [50] "Next, a short timeline, so you know what …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [51] "A cloud region is a cluster of data …" · CLIP `heygen-three-data-centers-linked-bridges`: separate data centres linked: cloud regions, zones and redundancy (already used above)
- [52] "Microsoft's UAE regions in Dubai and Abu Dhabi …" · CLIP `heygen-three-data-centers-linked-bridges`: separate data centres linked: cloud regions, zones and redundancy (already used above)
- [53] "In August 2022, AWS added a UAE region …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [54] "DatacenterDynamics, a trade publication, reported in November 2023 …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [55] "Oracle lists four Gulf regions: Riyadh, Jeddah, Abu …" · CLIP `gulf-relief-map`‡: several Gulf states at once, as the line covers
- [56] "Microsoft said its Saudi region would open in …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [57] "Regional companies offer in-country AI too." · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [58] "HUMAIN is a Saudi AI company, backed by …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [59] "Core42 is G42's cloud and AI company, based …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [60] "So the same two questions apply as with …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)

**Five questions and the resilience catch**

- [61] "Finally, what to ask a vendor, and why …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [62] "One: where is my data stored at rest, …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [63] "Here is why the fifth matters. On 1 …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [64] "The reason is in the design. AWS says …" · CLIP `heygen-three-data-centers-linked-bridges`: separate data centres linked: cloud regions, zones and redundancy (already used above)
- [65] "In September 2026, AWS said it could not …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [66] "Now set that beside the bank rule: store …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [67] "This next part is my personal view." · CARD
- [68] "I feel proud seeing in-country AI arrive in …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [69] "Here is something practical. A useful habit is …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [70] "So my question to you is this. If …" · CARD

**The bottom line**

- [71] "Three things to remember." · CARD
- [72] "First, residency, localisation and sovereignty are different. Where …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [73] "Second, storage is not processing. Two questions follow …" · CLIP `data-residency-gates`†: where data may sit or cross, the residency point of the line (already used above)
- [74] "Third, in-country is not the same as resilient. …" · CLIP `heygen-three-data-centers-linked-bridges`: separate data centres linked: cloud regions, zones and redundancy (already used above)
- [75] "And again, this is not legal advice. The …" · CARD
- [76] "If this helped, please like the video, then …" · CARD

## s3e04: How to write a company AI policy

`reviewed/2026-s3e04-company-ai-policy-en/` (Arabic: `reviewed/2026-s3e04-company-ai-policy/`). Series 3, AI for Decision-Makers. **5 of 41 B-roll beats covered (12%)**; 2 usable today; 3 placeable once-per-episode; 36 gaps; 5 CARD.


**Cold open**

- [0] "Two in three office workers at big companies …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**The policy you already need**

- [2] "First, the problem an AI policy solves: AI …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [3] "People call it "shadow AI". It means staff …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [4] "How common is it? Several surveys have looked, …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [5] "Microsoft and LinkedIn ran their 2024 Work Trend …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [6] "KPMG and the University of Melbourne surveyed more …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [7] "Then come two surveys commissioned by vendors. CIO.com, …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [8] "There is regional evidence too. The Mohammed Bin …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [9] "So people use AI either way. The real …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)

**Where the building blocks come from**

- [10] "Next, where the ten building blocks come from: …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [11] "The first is the AI Risk Management Framework …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [12] "The second is ISO forty-two thousand and one, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [13] "So what separates the two? NIST's framework is …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [14] "The third is the AI Principles of the …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in

**The ten building blocks**

- [15] "Now the core of the episode: the ten …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [16] "One: scope and principles. The UK's AI Playbook, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [17] "Two: approved tools. In 2023, Singapore was testing …" · CLIP `governance-checks`†: an AI system tested and formally approved before use
- [18] "Three: data rules. Singapore told public officers in …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [19] "Four: human review. UAE government design guidance says …" · CLIP `agent-loop`†: the agent loop with a human gate, as the line describes
- [20] "Five: transparency. The UAE guidance says to tell …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [21] "Six: risk tiers. This is the hardest idea, …" · CARD
- [22] "An AI policy can sort uses the same …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [23] "In November 2026, Josephine Teo, Singapore's Minister for …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [24] "Seven: roles. The UK playbook recommends an AI …" · CLIP `heygen-empty-boardroom-table-dark-blue`§: a board or senior leadership being accountable
- [25] "Eight: training. NIST says staff and partners should …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [26] "Nine: incident reporting. NIST says incidents and errors …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [27] "Ten: a review cycle, which we'll come back …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in

**The Gulf lens**

- [28] "Now, what Gulf governments and regulators already ask …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [29] "The UAE Charter for the Development and Use …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [30] "In July 2023, the UAE's telecoms and digital …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [31] "In May 2026, the UAE Cabinet approved a …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [32] "In Saudi Arabia, SDAIA, the Saudi Data and …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [33] "Then there is the finance layer." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [34] "Take the UAE central bank's February 2026 AI …" · **GAP** (Model size, parameters and efficiency): Three server chassis of graded size on a lab bench, the smallest one's status lights warming first; slow lateral track
- [35] "Qatar Central Bank has its own AI Guideline …" · **GAP** (Contracts, vendors and liability): Meeting table: a closed contract folder slid across polished wood between two pairs of hands, a fountain pen resting on it; shallow focus
- [36] "This next part is my personal view. I'm …" · CARD

**Keeping it alive**

- [37] "Finally, why a policy is never finished." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [38] "NIST's Govern function asks for an inventory of …" · CLIP `governance-checks`†: an AI system tested and formally approved before use (already used above)
- [39] "For the Gulf, this is the same idea …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [40] "Here's the gap. In that 2026 PagerDuty survey, …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns

**The bottom line**

- [41] "Three things to remember." · CARD
- [42] "First, AI use at work is widespread, and …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [43] "Second, the ten building blocks are drawn from …" · **GAP** (US export rules and chip approvals): Bonded air-cargo hold: sealed crates of server modules on pallets, one pallet held behind a barrier under amber light
- [44] "Third, the UAE central bank already asks for …" · CLIP `heygen-empty-boardroom-table-dark-blue`§: a board or senior leadership being accountable (already used above)
- [45] "If this helped, please like the video, then …" · CARD

## s3e05: AI and jobs in the Gulf: what changes first

`reviewed/2026-s3e05-ai-and-jobs-in-the-gulf-en/` (Arabic: `reviewed/2026-s3e05-ai-and-jobs-in-the-gulf/`). Series 3, AI for Decision-Makers. **7 of 67 B-roll beats covered (10%)**; 5 usable today; 2 placeable once-per-episode; 60 gaps; 6 CARD.


**Cold open**

- [0] "The first jobs AI changes aren't the ones …" · CLIP `office-ai-work` + `work-tasks-shift`†: the mix of tasks inside a job changing, not the people leaving
- [1] "Hi everyone, welcome to AI This Week. I'm …" · CARD

**Exposure is not unemployment**

- [2] "First, what the word "exposed" really means." · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [3] "When researchers say a job is exposed to …" · CLIP `work-tasks-shift`† + `office-ai-work`: tasks inside a job shift, people stay
- [4] "Three international bodies have measured this, each in …" · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [5] "The first is the ILO, the International Labour …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [6] "It looked at generative AI, meaning systems that …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [7] "The finding: 25 per cent of global employment …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [8] "Clerical jobs face the highest exposure of all. …" · CLIP `office-ai-work`: the mix of tasks inside a job changing, not the people leaving (already used above)
- [9] "The ILO also found a gap between women …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [10] "The International Monetary Fund, or IMF, looked at …" · **GAP** (Investment, funds and deal sizes): Blue-hour drone pass over an invented Gulf financial district: glass towers, office floors lighting in sequence, no signage
- [11] "In advanced economies, the figure is about 60 …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [12] "The IMF adds something new. Unlike earlier automation, …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [13] "The third view comes from the OECD, an …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [14] "One warning. These numbers use different methods, so …" · **GAP** (Benchmarks, tests and measuring AI): Metrology lab: a probe arm checks a row of identical machined parts on a granite table; most pass, one stops under amber light
- [15] "For Gulf employers, that makes the first question …" · CLIP `work-tasks-shift`† + `office-ai-work`: tasks inside a job shift, people stay (already used above)

**What changes first**

- [16] "So if jobs aren't vanishing wholesale, what actually …" · CLIP `work-tasks-shift`†: tasks inside a job shift, people stay (already used above)
- [17] "Here's an everyday way to see it. Think …" · CARD
- [18] "It changed navigation for every driver. That's exposure. …" · CARD
- [19] "Now the evidence." · **GAP** (Framing line (question, signpost or summary)): Title card with the section phrase (house rule: a card, never filler)
- [20] "A study of 5,172 customer-support agents was published …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [21] "On average, issues resolved per hour rose by …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [22] "Anthropic, the company behind the Claude AI assistant, …" · **GAP** (Customer assistants, chatbots and banks): Bank branch after hours: a single service terminal glowing in an empty hall, light pulses running from it into the back office
- [23] "Its January 2026 report used data from November …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [24] "Businesses also connect to Claude through its API, …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [25] "So on Anthropic's data, when companies build AI …" · **GAP** (Agents and automation): Inspection conveyor: identical work trays pass a checking arm, most go through, one is set aside under amber light (rates go on a number card)
- [26] "Anthropic also tracks how far AI reaches into …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [27] "Now the first rung of the career ladder." · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [28] "Stanford researchers studied US payroll data up to …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [29] "But look at the youngest workers, aged 22 …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [30] "Experienced workers show no comparable gap. The authors …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [31] "The OECD published a brief on 1 December …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [32] "Finally, a forecast, labelled as one. The World …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [33] "For the Gulf, the first rung is the …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly

**How leaders and workers see it**

- [34] "Before the Gulf numbers, one more lens: leaders …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [35] "Microsoft's 2025 Work Trend Index, run with LinkedIn, …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [36] "Leaders and staff differ. Sixty-seven per cent of …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [37] "The OECD brief asked workers directly. Sixteen per …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in

**The Gulf starts from high adoption**

- [38] "Now to our region, which starts from very …" · **GAP** (A country or city introduced): Licensed real photo of the named city (house rule); a generated scene must not stand in for a real place
- [39] "Microsoft's AI Economy Institute, a Microsoft research unit, …" · **GAP** (Embeddings, search and retrieval quality): Returned books glide on ceiling rails through a dark sorting hall and drop into the shelf bay nearest their subject
- [40] "Microsoft's September 2026 report covers the second quarter …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [41] "PwC, the professional services firm, surveyed 1,286 employees …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am
- [42] "75 per cent had used AI tools at …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [43] "LinkedIn's UAE report uses data to August 2026. …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [44] "So what does this add up to? Use …" · **GAP** (Security, attacks and breaches): Locked network cage: one patch cable pulses amber and the pulse stops dead at an inline filter module; slow rack-focus
- [45] "And in government, Qatar's communications and IT ministry, …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in

**Who is most exposed**

- [46] "Here's the Gulf twist: who is most exposed." · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [47] "An IMF staff paper on Qatar, published in …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [48] "The good news: more than 75 per cent …" · CLIP `office-ai-work`: the mix of tasks inside a job changing, not the people leaving (already used above)
- [49] "But the split is striking. Most Qatari nationals …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [50] "The IMF notes that over 80 per cent …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [51] "IMF staff suggest upskilling, help moving from public …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [52] "In Saudi Arabia, His Excellency Ahmad Al-Rajhi, Minister …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [53] "And in Oman, the transport, communications and IT …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [54] "This is analysis, not a verdict. But it …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly

**The skilling race and what to ask**

- [55] "Which brings us to the region's answer: skilling …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [56] "Saudi Arabia's SAMAI programme, the "One Million Saudis …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [57] "His Excellency Dr Abdullah Alghamdi, President of SDAIA, …" · **GAP** (Where data is stored and processed): Two server rooms in different buildings joined by one fibre: a light pulse leaves one, is worked on in the other, and returns
- [58] "The Saudi HR ministry runs a programme called …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [59] "Dubai's One Million Prompters launched in May 2024. …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [60] "According to The National, a UAE newspaper, from …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [61] "Qatar's MCIT and Google Cloud, Google's cloud computing …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [62] "And Oman's Makeen training initiative trained more than …" · **GAP** (Laws, regulations and guidance documents): A thick bound statute volume on a walnut lectern, pages turning in a draught under mashrabiya light (pages unreadable), slow push-in
- [63] "This next part is my personal view. I'll …" · CARD
- [64] "So if I were running a workforce plan, …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [65] "Then I'd ask two questions about its training. …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [66] "One large study found AI helps beginners most. …" · **GAP** (Survey findings and percentages): Number card first (house rule), then an overhead time-lapse of an open-plan office floor filling up at 8 am

**The bottom line**

- [67] "Three things to remember." · CARD
- [68] "One: exposed does not mean replaced. The ILO …" · CLIP `work-tasks-shift`†: tasks inside a job shift, people stay (already used above)
- [69] "Two: the early signal is at the first …" · **GAP** (Jobs, exposure and early careers): Morning open-plan office: a new-starter kit (laptop, badge) on an empty desk in focus, experienced staff blurred behind; slow rack-focus
- [70] "Three: the Gulf starts from very high adoption, …" · **GAP** (Skills, training people and talent): Training classroom seen from behind: rows of glowing laptops, an instructor's hand at an unreadable whiteboard diagram, slow dolly
- [71] "And here's what isn't known yet. When Gulf …" · **GAP** (Prices, bills and budgets): Thermal printer beside a server rack: a blank receipt strip lengthens a few centimetres with every pulse of light on the rack, curling onto the floor
- [72] "If this helped, please like the video, then …" · CARD
