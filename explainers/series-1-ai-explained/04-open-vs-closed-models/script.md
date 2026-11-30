[On-Screen Text: OpenAI gpt-oss: "open-weight" models, Apache 2.0 licence]

OpenAI, the company behind ChatGPT, has released AI models that anyone can download, under a licence that allows commercial use. So what is being given away? By the end, you'll know what "open weights" means for your data, your costs and your lawyers.

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: What is actually being opened]

Let's start with what an AI model is made of, and which part gets opened.

When an AI model learns, it adjusts billions of internal numbers. Each one is called a parameter. Together, they're called the weights.

[Pause]

[On-Screen Text: Weights = "the set of learned parameters that overlay the model architecture to produce an output from a given input" (OSI)]

The Open Source Initiative, or OSI, publishes the Open Source AI Definition. It calls weights "the set of learned parameters" that turn an input into an output. Put simply, the weights are what the model has learned.

[Pause]

With a closed model, you never see the weights. You rent access. Your question travels to the vendor's servers, and the answer comes back.

With an open-weight model, you get the file itself, and you can run it on your own machines.

[Pause]

Open source is a higher bar. The OSI's definition, from October 2024, asks for four freedoms: use for any purpose without asking permission, study, modify and share.

[On-Screen Text: Open source AI (OSI) = training data information + complete code + weights]

The OSI says three things must come with the model. First, detailed information about the training data. Second, the complete code to train and run it. Third, the weights.

[Pause]

Think of it this way. Weights are like the finished blueprints of a building, which you can copy and extend. Fully open source also hands you the surveyor's soil reports and the engineer's calculations. With those, you could design the same building yourself. And the licence is the planning permit. It says what you may build, and for whom.

[Pause]

[On-Screen Text: Closed API → Open weights → Fully open (data, code, weights)]

Real releases sit at different points on that ladder. OpenAI calls its gpt-oss models, released in August 2025, "open-weight."

[Pause]

MBZUAI, the Mohamed bin Zayed University of Artificial Intelligence, says most "open" models "stop at releasing weights." Its K2 Think model was launched with the technology group G42 in September 2025. MBZUAI says it includes training data, weights and deployment code, and calls it "fully open source."

[Section: Read the licence, not the label]

Next: the word "open" tells you little. The licence tells you much more.

[Pause]

[On-Screen Text: This is not legal advice]

Here's the pattern worth noticing. The same word, open, covers licences with almost no conditions, and licences that rule out commercial use entirely. I'll describe what each licence says, without interpreting it. Each company's legal team reviews the terms for itself.

[Pause]

At the permissive end is the Apache License 2.0, from 2004. It grants a "perpetual, worldwide, non-exclusive, no-charge, royalty-free, irrevocable" copyright licence. Royalty-free means no fee per use. Irrevocable means it can't be taken back.

[Pause]

[On-Screen Text: Apache 2.0: gpt-oss · Falcon-40B · Jais-13b-chat]

OpenAI's gpt-oss uses Apache 2.0. So does Falcon-40B, from the Technology Innovation Institute, or TII, in Abu Dhabi. TII says that licence allows "commercial use, without any royalties or restrictions."

[Pause]

Next come custom licences with acceptable use policies. Those are lists of things you may not do with the model.

Meta, the maker of the Llama models, published its Llama 3.1 licence in July 2024. It's royalty-free but "limited." Use must follow Meta's policy, products must display "Built with Llama," and Meta can end the licence on breach.

[Pause]

Google's Gemma models, its own open-weight family, come with terms last updated in April 2026. Those terms make redistributors pass on Google's use restrictions.

[Pause]

TII changed licences between generations. Falcon 3 came out in December 2024. It uses the TII Falcon License. TII says that licence is based on Apache 2.0 "with a series of modifications." Its use policy "may be updated from time to time," TII says.

Then there are size limits.

[On-Screen Text: 1,000 users (N-ATLaS) · $20M monthly revenue (Mistral, modified MIT) · 700M monthly users (Llama 3.1)]

Under Llama 3.1, [Pause] products with more than 700 million monthly active users must request a licence. Meta "may grant" it "in its sole discretion."

Mistral, an AI model maker, says most of its open models use Apache 2.0, as of August 2026. But certain models use a modified MIT licence. MIT is a short, permissive licence, much like Apache. [Pause] Companies with monthly revenue above 20 million dollars must get a commercial licence, or use Mistral's platform.

Nigeria's N-ATLaS model sets a much lower cap. [Pause] Its terms limit use to organisations with up to 1,000 active end-users. Commercial use needs a separate agreement.

Furthest from commercial use, Cohere, an AI company, releases its Command R+ weights under CC-BY-NC. That's a Creative Commons licence for non-commercial use. Cohere calls it "an open weights research release."

[Pause]

Even the label is contested. The OSI says Meta's Llama licences "continue to fail the Open Source Definition," and calls this "open washing." That's the OSI's opinion.

[Pause]

[Section: Running it yourself]

Now, what it takes to run a model on your own servers.

Self-hosting means the model runs on hardware you control. The key part is the GPU, a chip that does huge numbers of calculations at once.

[On-Screen Text: gpt-oss-120b: 117B parameters · one 80GB GPU (OpenAI)]

OpenAI says gpt-oss-120b has 117 billion parameters. [Pause] Only 5.1 billion of them are active, or doing work, at a time. It fits on a single 80-gigabyte GPU, OpenAI says. Examples are the NVIDIA H100 and the AMD MI300X.

The smaller gpt-oss-20b aims at "lower latency," meaning shorter waits, and "local or specialized use cases." [Pause] And TII says its Falcon 3 models can run on "light infrastructures, including laptops."

[Pause]

Why bother? A 2024 US government report gave one answer. It came from the National Telecommunications and Information Administration, or NTIA. Open models, it said, "enable users to leverage models without sharing data with third parties." It also said they "decentralize AI market control from a few large AI developers."

[Pause]

[On-Screen Text: Closed model: your data → vendor's servers | Self-hosted: your data stays on your servers]

Closed vendors answer the same worry differently. OpenAI says that by default, it doesn't train its models on data from its business products or its API. An API is the connection your software uses to send requests to the vendor.

[Pause]

OpenAI says it encrypts business data. That means it scrambles it so only key-holders can read it. [Pause] It offers customer-held keys. And for qualifying organisations, zero data retention on the API.

[Pause]

It also offers data residency, meaning your content is stored at rest inside a chosen region.

[On-Screen Text: OpenAI data residency: 10 regions incl. UAE (as of Nov 2025)]

As of late 2025, [Pause] OpenAI listed ten regions, including the United Arab Emirates. But OpenAI says the model itself can run in-region in the US or Europe.

[Section: The trade-offs for a regulated company]

For a bank, an insurer or a ministry, it comes down to a scorecard.

[On-Screen Text: Data control · Cost · Support · Security]

Data control: open weights let you keep everything in-house. Closed vendors offer contracts, encryption and residency instead.

[Pause]

Cost: with open weights, you buy and run the hardware. With closed models, you pay per use. Prices change too often to quote here.

[Pause]

Support: Apache 2.0 provides the model "AS IS," without warranties. A vendor contract gives you a counterparty, someone on the other side of the agreement.

[Pause]

Security surprises people. Hugging Face, a website where developers share models, warns about pickle. That's the default file format for weights in PyTorch, a popular toolkit for building models.

[On-Screen Text: Pickle files: "arbitrary code execution attacks" (Hugging Face)]

Loading a pickle file can enable "arbitrary code execution attacks." Put simply, opening the file can run someone else's program.

[Pause]

Hugging Face scans uploads, but says this "is not 100 per cent foolproof." It says checking safety is the user's responsibility. It suggests loading models only from users and organisations you trust, and points to a safer format called safetensors.

The NTIA saw risks too: misuse, failures of oversight and unclear accountability. [Pause] After 332 public comments, it recommended monitoring the risks rather than restricting open weights.

[Pause]

Then there's regulation. Under the EU AI Act, some providers of open-source models may be exempt from certain documentation duties. The licence must be free and open source, "without monetisation," with public weights.

[Pause]

Providers still need a copyright policy and a training-data summary. And the exemption never covers models with systemic risk, the EU's term for the most powerful general-purpose models.

[Pause]

In the UAE, the newspaper The National reported on a February 2026 announcement. The Central Bank of the UAE and Core42, a G42 company, will build a sovereign financial cloud.

[Pause]

Sovereign here means computing kept under national control. It will run on "dedicated and isolated infrastructure." The central bank says this will ensure data sovereignty and protect against cyber threats.

[Pause]

The same week, the central bank issued guidelines to licensed financial institutions on responsible use of AI. The announcement concerns infrastructure, and names no model.

[Section: The region's open models]

Finally, a one-minute map of the region's open models.

[On-Screen Text: UAE: Falcon · Jais · K2 Think | Saudi Arabia: ALLaM | Qatar: Fanar | Nigeria: N-ATLAS | Türkiye: T3 AI]

In the UAE, [Pause] TII's Falcon 3 was trained on 14 trillion tokens. A token is a word or a piece of a word.

Jais, from MBZUAI and partners, is an Arabic-English model under Apache 2.0. [Pause] Its base model was trained on 116 billion Arabic tokens and 279 billion English tokens.

MBZUAI says its K2 Think V2 has 70 billion parameters. It calls the model "100 per cent sovereign," and open at every stage of training.

[Pause]

In Saudi Arabia, the Saudi Data and Artificial Intelligence Authority, SDAIA, listed its Arabic model ALLaM on Hugging Face in March 2025. [Pause] It has 7 billion parameters.

[Pause]

In Qatar, the Qatar Computing Research Institute built Fanar. It supports Modern Standard Arabic plus Gulf, Levantine and Egyptian dialects. Its model page lists the Apache 2.0 licence.

Nigeria's government launched N-ATLAS at the UN General Assembly in September 2025. The ministry calls it open-source, and says Nigeria has over 500 languages.

[Pause]

And in Türkiye, the newspaper Daily Sabah reports that T3 AI entered beta testing in July 2025. The paper describes T3 AI as an open-source Turkish model from the T3 Foundation.

[Pause]

Several of these organisations use the word "open-source." The OSI's definition asks for use for any purpose. Each licence can be read beside that definition.

[Pause]

The full story of these models is in our series "AI in the Gulf."

[Pause]

[On-Screen Text: Wissam's view]

[DRAFT VIEW: founder to confirm]

This next part is my personal view, not my employer's, and nothing here is investment advice. I feel real pride seeing Arabic, its dialects, Nigerian languages and Turkish get their own open models.

[Pause]

But pride doesn't replace paperwork. These models share one word, open, while their licences say different things.

[Pause]

In my experience, the companies that handle this well keep one simple table. It lists every model, its exact generation, its licence, and any user or revenue limit. Their legal teams review the terms themselves. They also keep that table current, because some acceptable use policies say they can change.

[Pause]

My question for you: could your company name the licence behind every AI model it runs?

[Section: The bottom line]

Three things to remember.

[On-Screen Text: 1. Open weights ≠ open source · 2. Read the licence, not the label · 3. Self-hosting means more control, and more responsibility]

One: open weights means you get the file. Open source, by the OSI's definition, also means training data information and code.

[Pause]

Two: read the licence, not the label. Licences range from Apache 2.0 to use policies, size limits and non-commercial terms.

[Pause]

Three: running a model yourself keeps data in your building. But you take on the hardware, the support and the security. Closed vendors offer contracts and residency instead.

[Pause 2s]

Next in AI Explained: AI agents, what they are, and what they can and can't do yet. If this helped, please like the video, then subscribe and comment.
