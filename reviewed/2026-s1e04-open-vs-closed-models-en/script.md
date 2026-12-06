[On-Screen Text: OpenAI gpt-oss: "open-weight" models, Apache 2.0 licence]

OpenAI, the company behind ChatGPT, has released AI models anyone can download and use commercially. [Pause] So what is being given away? By the end, you'll know what "open weights" means for your data, costs and lawyers.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: What is actually being opened]

When an AI model learns, it adjusts billions of internal numbers. Each one is called a parameter, as our second episode explained. Together, they're called the weights.

[On-Screen Text: Weights = "the set of learned parameters that overlay the model architecture to produce an output from a given input" (OSI)]

[Pause] The Open Source Initiative, or OSI, publishes the Open Source AI Definition. It calls weights "the set of learned parameters" that turn an input into an output. Put simply, the weights are what the model has learned.

Why does that matter? Whoever holds the weights can run the model on their own machines, within the licence terms. That's the difference between renting access and holding a copy.

With a closed model, you never see the weights. You rent access. Your question travels to the vendor's servers, and the answer comes back. [Pause] With an open-weight model, you get the file itself, and you can run it on your own machines.

[Pause] Open source is a higher bar. The OSI's definition, from October 2024, asks for four freedoms: use for any purpose without asking permission, study, modify and share.

[On-Screen Text: Open source AI (OSI) = training data information + complete code + weights]

The OSI says three things must come with the model. Detailed information about the training data. The complete code to train and run it. And the weights.

[Pause] How detailed must that data information be? The OSI says detailed enough that a skilled person could build a substantially equivalent system. In other words, an expert could rebuild something close to the model.

[Pause] Think of it this way. Weights are like the finished blueprints of a building, which you can copy and extend. Fully open source also hands you the surveyor's soil reports and the engineer's calculations. With those, you could design the same building yourself. [Pause] And the licence is the planning permit. It says what you may build, and for whom.

[Pause] A common mix-up is to think open weights show you what a model was trained on. They don't. The file holds the learned numbers, not the documents behind them.

So why would a company care about the rest? Training data information tells you what went into the model. Training code lets engineers repeat and audit the work. [Pause] Both help when a regulator, or your own board, asks how a model was made.

[On-Screen Text: Closed API → Open weights → Fully open (data, code, weights)]

[Pause] Real releases sit at different points on that ladder. OpenAI calls its gpt-oss models, released in August 2025, "open-weight." [Pause] MBZUAI, the Mohamed bin Zayed University of Artificial Intelligence, says most "open" models "stop at releasing weights." Its K2 Think model was launched with the technology group G42 in September 2025, and MBZUAI says it includes training data, weights and deployment code.

[On-Screen Text: MBZUAI: "only open weight" vs "fully open source"]

[Pause] MBZUAI's own comparison chart makes the same split. It sorts models into "only open weight" and "fully open source." [Pause] It also says an earlier model, K2-65B, from 2024, was "the world's first fully reproducible open-source foundation model." [Pause] Reproducible means outsiders can rerun the training and check the result. That's MBZUAI's claim.

[Section: Read the licence, not the label]

Next: the word "open" tells you little. The licence tells you much more.

[On-Screen Text: This is not legal advice]

[Pause] The same word, open, covers licences with almost no conditions, and licences that rule out commercial use entirely. I'll describe what each licence says, without interpreting it. Each company's own lawyers read the terms for themselves.

[Pause] At the permissive end is the Apache License 2.0, from 2004. In its own words, the licence is "royalty-free" and "irrevocable". Royalty-free means no fee per use. Irrevocable means it can't be taken back.

[Pause] In return, the licence asks for little. Anyone who redistributes the work must include a copy of the licence and mark the files they changed. [Pause] Two more details are worth knowing. The patent licence ends for anyone who sues, claiming the work infringes a patent. And the licence grants no rights to the maker's trademarks. It covers the work, not the maker's name.

[On-Screen Text: Apache 2.0: "perpetual, worldwide, non-exclusive, no-charge, royalty-free, irrevocable" · gpt-oss · Falcon-40B · Jais 13B chat (2023)]

OpenAI's gpt-oss uses Apache 2.0. So does Falcon-40B, from the Technology Innovation Institute, or TII, in Abu Dhabi. TII says that licence allows "commercial use, without any royalties or restrictions."

[Pause] Next come custom licences with acceptable use policies, lists of things you may not do with the model.

Meta, the maker of the Llama models, published its Llama 3.1 licence in July 2024. The licence says it is royalty-free but "limited." [Pause] Use must follow Meta's policy. Products must display "Built with Llama", and any model built on it must start its name with "Llama". And the licence says Meta may end it on breach.

[Pause] The licence also names California law as the law that governs it. For a company in Riyadh or Cairo, that's one more line its own lawyers will read.

[Pause] TII also changed licences between generations. Falcon 3, from December 2024, uses the TII Falcon License. TII says it is based on Apache 2.0 "with a series of modifications", and that its use policy "may be updated from time to time".

[Pause] Notice a pattern. Several of these licences travel with the model. [Pause] The TII Falcon License says anyone who passes the model on must include its use restrictions as enforceable terms.

[On-Screen Text: Gemma Terms of Use (last modified April 2026): restrictions pass to "Model Derivatives"]

Google's terms for its open Gemma models, last updated in April 2026, say the same for Gemma and for models built from it. [Pause] They count even models trained on Gemma's outputs. That technique is called distillation: a smaller model learns by copying a bigger model's answers. [Pause] Google says it "claims no rights in Outputs", meaning the text the model produces. But it reserves the right to restrict usage "remotely or otherwise" if it believes the terms are broken.

[Pause] Say a team builds on one of these models and shares the result with a sister company or a client. The licence text says the use conditions go with it.

Then there are size limits.

[On-Screen Text: 700M monthly users (Llama 3.1) · $20M monthly revenue (Mistral, modified MIT) · 1,000 users (N-ATLaS)]

[Pause] The Llama 3.1 licence says products with more than 700 million monthly active users must request a licence, which Meta "may grant" "in its sole discretion."

Mistral, an AI model maker, says most of its open models use Apache 2.0, as of August 2026. [Pause] But it says certain models use a modified licence, under which companies with monthly revenue above 20 million dollars need a commercial licence, or Mistral's platform.

[Pause] And Nigeria's N-ATLaS model sets a much lower cap. Its terms limit use to organisations with up to 1,000 active end-users, and commercial use needs a separate agreement.

[Pause] At the far end are non-commercial licences. Cohere, an AI model maker, calls its Command R+ model "an open weights research release."

[On-Screen Text: Cohere Command R+ 08-2024: 104B parameters · CC-BY-NC (non-commercial)]

[Pause] Anyone can download the weights of this 104-billion-parameter model. But the licence is CC-BY-NC, a Creative Commons licence for non-commercial use, plus Cohere's use policy. [Pause] Its card says it was trained on 23 languages, including Arabic and Turkish. So a model can speak your customers' language, carry the word open, and still not be licensed for business use.

[Pause] Even the label is contested. The OSI says Meta's Llama licences "continue to fail the Open Source Definition." That's the OSI's view.

[Pause] The OSI goes further. It calls this kind of labelling "open washing". And it says newer Llama licences exclude "any persons in the European Union" from using the model. Again, that's the OSI's description.

[Section: Running it yourself]

Now, what it takes to run a model on your own servers.

Self-hosting means the model runs on hardware you control. The key part is the GPU, the chip from our first episode that does huge numbers of calculations at once.

[On-Screen Text: gpt-oss-120b: 117B parameters, 5.1B active · one 80GB GPU, e.g. NVIDIA H100 or AMD MI300X (OpenAI)]

[Pause] OpenAI's larger open model is called gpt-oss one-twenty-B. Despite the name, it has 117 billion parameters. Only 5.1 billion are active at a time, and it fits on a single 80-gigabyte GPU, OpenAI says. [Pause] That GPU, and the people to run it, is your cost line. Our episode on training and inference has the numbers.

What does "active" mean here? It's the Mixture-of-Experts idea from our second episode. For each piece of text it handles, the model uses only 5.1 billion of its parameters. Fewer active parameters means less calculation for every word.

[On-Screen Text: gpt-oss-20b: 21B parameters, 3.6B active · "lower latency, and local or specialized use cases" (OpenAI)]

[Pause] Its smaller sibling, gpt-oss-20b, has 21 billion parameters, with 3.6 billion active. OpenAI aims it at "lower latency, and local or specialized use cases." Latency is the wait before an answer arrives. [Pause] OpenAI also says both models can be fine-tuned, meaning trained further on a company's own examples. Our episode on RAG and fine-tuning explains how that works.

TII's Falcon 3 comes in four sizes, from 1 billion to 10 billion parameters. And TII says these models can run on "light infrastructures, including laptops."

[Pause] Why bother? A 2024 US government report, from the National Telecommunications and Information Administration, gave one answer. Open models, it said, "enable users to leverage models without sharing data with third parties."

[Pause] The same report gave a second reason. Open models, it said, "decentralize AI market control from a few large AI developers." For a buyer, that means less dependence on one vendor's prices and decisions.

[On-Screen Text: NTIA, July 2024: 332 public comments · recommended monitoring risks, not restricting open weights]

[Pause] The report also listed risks: misuse, failures of oversight, and unclear accountability. [Pause] After 332 public comments, it recommended monitoring those risks rather than restricting open models. That was US policy advice in 2024, and US policy may have changed since.

[On-Screen Text: Closed model: your data → vendor's servers | Self-hosted: your data stays on your servers]

[Pause] Closed vendors answer the same worry with published data commitments. OpenAI, for example, says that by default it doesn't train its models on data from its business products or its API, the connection your software uses to send it requests. [Pause] It says it encrypts business data, offers customer-held keys, and, for qualifying organisations, zero data retention.

[Pause] Those terms deserve a plain translation. Zero data retention means the vendor doesn't keep your requests once it has answered them. Customer-held keys mean your company controls the key that unlocks its stored data. [Pause] OpenAI says it encrypts data at rest, meaning while stored, and in transit, meaning while it travels over the network. And customers can choose to opt in to training if they wish.

[On-Screen Text: OpenAI data residency: 10 regions incl. UAE · in-region model processing: US or Europe (as of late 2025)]

[Pause] It also offers data residency, meaning your content is stored inside a chosen region. As of late 2025, OpenAI listed 10 regions for storage, including the United Arab Emirates. Running the model itself in-region was then offered only in the US or Europe. [Pause] Since then, the bank Emirates NBD has announced in-country inference with OpenAI in the UAE, as our second episode explains.

[Pause] So storage and processing are two separate questions. A regulated company asks both, of any vendor, open or closed.

[Pause] Plenty of companies accept the closed route. In November 2025, OpenAI said more than 1 million business customers were using it directly.

[Section: The trade-offs for a regulated company]

For a bank, an insurer or a ministry, it comes down to a scorecard.

[On-Screen Text: Data control · Cost · Support · Security]

Data control: open weights let you keep everything in-house. Closed vendors offer contracts, encryption and residency instead.

[Pause] Cost: with open weights, you buy and run the hardware. With closed models, you pay per use, and prices change often.

[Pause] Support: the Apache licence provides the model "AS IS," without warranties. A vendor contract gives you a counterparty, someone on the other side of the agreement.

[Pause] And security surprises people. Hugging Face, a website where developers share models, warns about a common file format for weights called pickle. [Pause] It says loading one can enable "arbitrary code execution attacks." Put simply, opening the file can run someone else's program.

[On-Screen Text: Pickle files: "arbitrary code execution attacks" (Hugging Face)]

[Pause] Hugging Face scans uploads, but says this "is not 100 per cent foolproof." It suggests loading models only from people and organisations you trust, and points to a safer format called safe-tensors.

[Pause] Hugging Face is also clear about who carries the risk. It says checking a file's safety is the user's responsibility. And it suggests relying on signed commits, a digital signature showing who uploaded a file. [Pause] In practice, a downloaded model belongs in the same category as any software from the internet.

If you ran a bank here, which of those four would you check first?

[Pause] The Central Bank of the UAE and Core42, a G42 company, announced a sovereign financial cloud in February 2026, on "dedicated and isolated infrastructure". Sovereign here means computing kept under national control. The announcement concerns infrastructure, and names no model.

[Pause] That same week, the newspaper The National reports, the UAE central bank issued guidelines to licensed financial institutions on the responsible use of AI and machine learning. [Pause] Core42's interim chief executive said the cloud lets regulated institutions scale AI "without compromising national control."

[On-Screen Text: EU AI Act: open-source exemption needs a free licence "without monetisation" and public weights]

[Pause] Rules elsewhere also treat open and closed differently. Under the EU AI Act, the European Commission says providers of open-source general-purpose models may be exempt from some documentation duties. [Pause] The conditions are strict. The licence must allow use, change and sharing "without monetisation", and the weights must be public. [Pause] Even then, providers must keep a copyright policy and publish a summary of their training data. And the exemption never applies to models the Act classes as carrying systemic risk.

[Section: One bank, two routes]

Let's put the scorecard to work. The example is made up, but every rule in it comes from the sources we've quoted.

[On-Screen Text: Illustration: a bank in Dubai drafts customer replies in Arabic and English]

[Pause] Picture a bank in Dubai. It wants an assistant that drafts replies to customer emails, in Arabic and English. Those emails contain account details.

[On-Screen Text: Route 1: closed model via a vendor's API]

Route one is a closed model, reached through a vendor's API. [Pause] The bank checks the vendor's data commitments: no training on its data by default, encryption, and how long requests are kept. [Pause] Then it asks where the data sits. As of late 2025, OpenAI could store content in the UAE, while in-region processing was offered in the US or Europe. [Pause] So the bank's risk team asks where this data would be processed, and whether that is acceptable. That's for the bank and its regulator to answer, not the vendor.

[On-Screen Text: Route 2: open-weight model on the bank's own servers]

Route two is an open-weight model on the bank's own servers. [Pause] The data stays inside. But the bank takes on new jobs. [Pause] It needs the hardware, such as an 80-gigabyte GPU for a model the size of gpt-oss-120b. It needs people to run and update it. [Pause] And under Apache 2.0, it gets the model "AS IS", with no warranty.

[Pause] Then comes the paperwork. Which model, which generation, which licence? [Pause] If it's Falcon 3, the TII Falcon License and its use policy apply, and that policy can change. If it's Llama 3.1, there's a size limit and a naming rule. [Pause] And the file itself gets a security check before it's loaded, from a trusted source, in a safer format.

[On-Screen Text: Closed: effort in contracts and vendor checks | Open: effort in hardware, people and licences]

[Pause] Neither route is free of work. The closed route puts the effort into contracts and vendor checks. The open route puts it into hardware, people and licence tracking. [Pause] And the UAE central bank's AI guidelines were issued to licensed institutions like this bank, whichever model it picks.

[Section: The region's open models]

Finally, a one-minute map of the region's open models, and the licence each one carries.

[On-Screen Text: UAE: Falcon · Jais · K2 Think | Saudi Arabia: ALLaM | Qatar: Fanar | Nigeria: N-ATLaS | Türkiye: T3 AI]

[Pause] In the UAE, Falcon 3 is under TII's own licence, unlike the Apache Falcon-40B. The original Jais 13B chat model, from 2023, is under Apache 2.0. And MBZUAI says its K2 Think V2 has 70 billion parameters, and is open at every stage of training.

[On-Screen Text: Jais base model: 116B Arabic tokens · 279B English tokens]

[Pause] Look inside Jais and you see the balance of languages. Its base model was trained on 116 billion Arabic tokens and 279 billion English ones. A token, as our second episode explained, is a small piece of text. [Pause] So even this Arabic-first model saw more than twice as much English. Its model card lists commercial use, including businesses serving Arabic-speaking audiences.

[Pause] In Saudi Arabia, the Saudi Data and Artificial Intelligence Authority, SDAIA, listed a 7-billion-parameter version of its Arabic model ALLaM on Hugging Face in March 2025.

[Pause] ALLaM also shows that one model can take both routes. The Saudi Press Agency says it was first offered through IBM's watsonx platform, then on Microsoft Azure. Only after that did SDAIA list it on Hugging Face. [Pause] So open and closed can describe how a model is offered, not only the model itself.

[Pause] In Qatar, the Qatar Computing Research Institute built Fanar, which supports Modern Standard Arabic plus Gulf, Levantine and Egyptian dialects. The model card for Fanar-1-9B states the Apache 2.0 licence. It was built on Google's open Gemma 2.

[Pause] Fanar's card also carries a warning worth repeating. It says the model is not suitable for high-stakes legal, medical or financial decisions. Open weights don't change what a model is fit for.

[Pause] Nigeria's government launched N-ATLaS at the UN General Assembly in September 2025. It is built on Meta's Llama 3, under its own research licence, the one with the 1,000-user cap we met earlier.

[Pause] Nigeria's digital economy ministry says the country has over 500 languages. The model card names four that N-ATLaS covers: Hausa, Igbo, Yoruba and English.

[Pause] And in Türkiye, the newspaper Daily Sabah reports that T3 AI, from the T3 Foundation, entered beta testing in July 2025.

Labels vary. The licence text is what applies. The full story of these models is in our series "AI in the Gulf."

[On-Screen Text: Wissam's view]

This next part is my personal view, and nothing here is legal or investment advice. [Pause] Arabic and its dialects, Nigerian languages, Turkish: each now has open models of its own, and I'm genuinely glad of it. [Pause] But a shared word doesn't replace paperwork. These models share one word, open, and their licences say very different things. [Pause] In my experience, the companies that handle this well keep one simple table: every model, its exact generation, its licence, any user or revenue limit. Their own lawyers read the terms, and someone keeps the table current, because some use policies say they can change. [Pause] My question for you: could your company name the licence behind every AI model it runs today?

[Section: The bottom line]

Three things to remember.

[On-Screen Text: 1. Open weights ≠ open source · 2. Read the licence, not the label · 3. Self-hosting means more control, and more responsibility]

One: open weights means you get the file. Open source, by the OSI's definition, also means training data information and code.

[Pause] Two: read the licence, not the label. Licences range from Apache 2.0 to use policies, size limits and non-commercial terms.

[Pause] Three: running a model yourself keeps data in your building. But you take on the hardware, the support and the security. Closed vendors offer contracts and residency instead.

[Pause 2s]

Next in AI Explained: AI agents, what they are, and what they can and can't do yet. Once a model runs inside your company, the next step is letting it act. If this helped, please like the video, then subscribe and comment.
