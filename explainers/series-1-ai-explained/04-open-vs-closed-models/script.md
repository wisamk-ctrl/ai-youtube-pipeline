[On-Screen Text: OpenAI gpt-oss: "open-weight" models, Apache 2.0 licence]

OpenAI, the company behind ChatGPT, has released AI models anyone can download and use commercially. [Pause] So what is being given away? By the end, you'll know what "open weights" means for your data, costs and lawyers.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: What is actually being opened]

When an AI model learns, it adjusts billions of internal numbers. Each one is called a parameter. Together, they're called the weights.

[On-Screen Text: Weights = "the set of learned parameters that overlay the model architecture to produce an output from a given input" (OSI)]

[Pause] The Open Source Initiative, or OSI, publishes the Open Source AI Definition. It calls weights "the set of learned parameters" that turn an input into an output. Put simply, the weights are what the model has learned.

With a closed model, you never see the weights. You rent access. Your question travels to the vendor's servers, and the answer comes back. [Pause] With an open-weight model, you get the file itself, and you can run it on your own machines.

[Pause] Open source is a higher bar. The OSI's definition, from October 2024, asks for four freedoms: use for any purpose without asking permission, study, modify and share.

[On-Screen Text: Open source AI (OSI) = training data information + complete code + weights]

The OSI says three things must come with the model. Detailed information about the training data. The complete code to train and run it. And the weights.

[Pause] Think of it this way. Weights are like the finished blueprints of a building, which you can copy and extend. Fully open source also hands you the surveyor's soil reports and the engineer's calculations. With those, you could design the same building yourself. [Pause] And the licence is the planning permit. It says what you may build, and for whom.

[On-Screen Text: Closed API → Open weights → Fully open (data, code, weights)]

[Pause] Real releases sit at different points on that ladder. OpenAI calls its gpt-oss models, released in August 2025, "open-weight." [Pause] MBZUAI, the Mohamed bin Zayed University of Artificial Intelligence, says most "open" models "stop at releasing weights." Its K2 Think model was launched with the technology group G42 in September 2025, and MBZUAI says it includes training data, weights and deployment code.

[Section: Read the licence, not the label]

Next: the word "open" tells you little. The licence tells you much more.

[On-Screen Text: This is not legal advice]

[Pause] The same word, open, covers licences with almost no conditions, and licences that rule out commercial use entirely. I'll describe what each licence says, without interpreting it. Each company's own lawyers read the terms for themselves.

[Pause] At the permissive end is the Apache License 2.0, from 2004. In its own words, the licence is "royalty-free" and "irrevocable". Royalty-free means no fee per use. Irrevocable means it can't be taken back.

[On-Screen Text: Apache 2.0: "perpetual, worldwide, non-exclusive, no-charge, royalty-free, irrevocable" · gpt-oss · Falcon-40B · Jais 13B chat (2023)]

OpenAI's gpt-oss uses Apache 2.0. So does Falcon-40B, from the Technology Innovation Institute, or TII, in Abu Dhabi. TII says that licence allows "commercial use, without any royalties or restrictions."

[Pause] Next come custom licences with acceptable use policies, lists of things you may not do with the model.

Meta, the maker of the Llama models, published its Llama 3.1 licence in July 2024. The licence says it is royalty-free but "limited." [Pause] Use must follow Meta's policy. Products must display "Built with Llama", and any model built on it must start its name with "Llama". And the licence says Meta may end it on breach.

[Pause] TII also changed licences between generations. Falcon 3, from December 2024, uses the TII Falcon License. TII says it is based on Apache 2.0 "with a series of modifications", and that its use policy "may be updated from time to time".

Then there are size limits.

[On-Screen Text: 700M monthly users (Llama 3.1) · $20M monthly revenue (Mistral, modified MIT) · 1,000 users (N-ATLaS)]

[Pause] The Llama 3.1 licence says products with more than 700 million monthly active users must request a licence, which Meta "may grant" "in its sole discretion."

Mistral, an AI model maker, says most of its open models use Apache 2.0, as of August 2026. [Pause] But it says certain models use a modified licence, under which companies with monthly revenue above 20 million dollars need a commercial licence, or Mistral's platform.

[Pause] And Nigeria's N-ATLaS model sets a much lower cap. Its terms limit use to organisations with up to 1,000 active end-users, and commercial use needs a separate agreement.

[Pause] Even the label is contested. The OSI says Meta's Llama licences "continue to fail the Open Source Definition." That's the OSI's view.

[Section: Running it yourself]

Now, what it takes to run a model on your own servers.

Self-hosting means the model runs on hardware you control. The key part is the GPU, a chip that does huge numbers of calculations at once.

[On-Screen Text: gpt-oss-120b: 117B parameters, 5.1B active · one 80GB GPU, e.g. NVIDIA H100 or AMD MI300X (OpenAI)]

[Pause] OpenAI's larger open model is called gpt-oss one-twenty-B. Despite the name, it has 117 billion parameters. Only 5.1 billion are active at a time, and it fits on a single 80-gigabyte GPU, OpenAI says. [Pause] That GPU, and the people to run it, is your cost line. Our episode on training and inference has the numbers.

And TII says its Falcon 3 models can run on "light infrastructures, including laptops."

[Pause] Why bother? A 2024 US government report, from the National Telecommunications and Information Administration, gave one answer. Open models, it said, "enable users to leverage models without sharing data with third parties."

[On-Screen Text: Closed model: your data → vendor's servers | Self-hosted: your data stays on your servers]

[Pause] Closed vendors answer the same worry with published data commitments. OpenAI, for example, says that by default it doesn't train its models on data from its business products or its API, the connection your software uses to send it requests. [Pause] It says it encrypts business data, offers customer-held keys, and, for qualifying organisations, zero data retention.

[On-Screen Text: OpenAI data residency: 10 regions incl. UAE · in-region model processing: US or Europe (as of late 2025)]

[Pause] It also offers data residency, meaning your content is stored inside a chosen region. As of late 2025, OpenAI listed ten regions for storage, including the United Arab Emirates. Running the model itself in-region was then offered only in the US or Europe. [Pause] Since then, Emirates NBD has announced in-country inference with OpenAI in the UAE, as our LLM episode explains.

[Section: The trade-offs for a regulated company]

For a bank, an insurer or a ministry, it comes down to a scorecard.

[On-Screen Text: Data control · Cost · Support · Security]

Data control: open weights let you keep everything in-house. Closed vendors offer contracts, encryption and residency instead.

[Pause] Cost: with open weights, you buy and run the hardware. With closed models, you pay per use, and prices change often.

[Pause] Support: the Apache licence provides the model "AS IS," without warranties. A vendor contract gives you a counterparty, someone on the other side of the agreement.

[Pause] And security surprises people. Hugging Face, a website where developers share models, warns about a common file format for weights called pickle. [Pause] It says loading one can enable "arbitrary code execution attacks." Put simply, opening the file can run someone else's program.

[On-Screen Text: Pickle files: "arbitrary code execution attacks" (Hugging Face)]

[Pause] Hugging Face scans uploads, but says this "is not 100 per cent foolproof." It suggests loading models only from people and organisations you trust, and points to a safer format called safe-tensors.

If you ran a bank here, which of those four would you check first?

[Pause] In the UAE, the central bank and Core42, a G42 company, announced a sovereign financial cloud in February 2026, on "dedicated and isolated infrastructure". Sovereign here means computing kept under national control. The announcement concerns infrastructure, and names no model.

[Section: The region's open models]

Finally, a one-minute map of the region's open models, and the licence each one carries.

[On-Screen Text: UAE: Falcon · Jais · K2 Think | Saudi Arabia: ALLaM | Qatar: Fanar | Nigeria: N-ATLaS | Türkiye: T3 AI]

[Pause] In the UAE, Falcon 3 is under TII's own licence, unlike the Apache Falcon-40B. The original Jais 13B chat model, from 2023, is under Apache 2.0. And MBZUAI says its K2 Think V2 has 70 billion parameters, and is open at every stage of training.

[Pause] In Saudi Arabia, the Saudi Data and Artificial Intelligence Authority, SDAIA, listed a 7-billion-parameter version of its Arabic model ALLaM on Hugging Face in March 2025.

[Pause] In Qatar, the Qatar Computing Research Institute built Fanar, which supports Modern Standard Arabic plus Gulf, Levantine and Egyptian dialects. The model card for Fanar-1-9B states the Apache 2.0 licence. It was built on Google's open Gemma 2.

[Pause] Nigeria's government launched N-ATLaS at the UN General Assembly in September 2025. It is built on Meta's Llama 3, under the research licence we just met. [Pause] And in Türkiye, the newspaper Daily Sabah reports that T3 AI, from the T3 Foundation, entered beta testing in July 2025.

Labels vary. The licence text is what applies. The full story of these models is in our series "AI in the Gulf."

[On-Screen Text: Wissam's view]

[DRAFT VIEW: founder to confirm]

This next part is my personal view, not my employer's, and nothing here is legal or investment advice. [Pause] Arabic and its dialects, Nigerian languages, Turkish: each now has open models of its own, and I'm genuinely glad of it. [Pause] But a shared word doesn't replace paperwork. These models share one word, open, and their licences say very different things. [Pause] In my experience, the companies that handle this well keep one simple table: every model, its exact generation, its licence, any user or revenue limit. Their own lawyers read the terms, and someone keeps the table current, because some use policies say they can change. [Pause] My question for you: could your company name the licence behind every AI model it runs today?

[Section: The bottom line]

Three things to remember.

[On-Screen Text: 1. Open weights ≠ open source · 2. Read the licence, not the label · 3. Self-hosting means more control, and more responsibility]

One: open weights means you get the file. Open source, by the OSI's definition, also means training data information and code.

[Pause] Two: read the licence, not the label. Licences range from Apache 2.0 to use policies, size limits and non-commercial terms.

[Pause] Three: running a model yourself keeps data in your building. But you take on the hardware, the support and the security. Closed vendors offer contracts and residency instead.

[Pause 2s]

Next in AI Explained: AI agents, what they are, and what they can and can't do yet. Once a model runs inside your company, the next step is letting it act. If this helped, please like the video, then subscribe and comment.
