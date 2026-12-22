[On-Screen Text: OpenAI gpt-oss: "open-weight" models, Apache 2.0 licence]

[Face]
OpenAI, the company behind ChatGPT, has released AI models anyone can download and use commercially. [Pause]
[Visual: list What open weights means for | Your data | Your costs | Your lawyers]
So what is being given away? By the end, you'll know what "open weights" means for your data, costs and lawyers.

[Pause]

[Face]
Hi everyone, welcome to AI This Week. I'm Wissam Kishek.
[Visual: stock Drone over a Gulf corniche at blue hour]
I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Visual: title The series: AI Explained]
This episode is part of the series AI Explained: episodes on the ideas behind AI, in plain language.
[Visual: list The series so far | The chips | Language models | Training vs inference | Today: Open vs closed models]
We've already covered the chips, what a large language model is, and training versus inference. Today: open versus closed models.
[Visual: stock robot shuttle pulls glowing gold bin from storage aisle]
Links to the earlier episodes are in the description below, one by one, along with a link to our weekly AI news episodes.

[Pause]

[Section: What is actually being opened]

[Visual: title Part 1 of 7: What is actually being opened]
Part one: what is actually being opened.

[Visual: stock giant amber training pod beside cyan request-lit inference cabinets]
When an AI model learns, it adjusts billions of internal numbers. Each one is called a parameter.
[Visual: title The weights]
Together, they're called the weights.

[On-Screen Text: Weights = "the set of learned parameters that overlay the model architecture to produce an output from a given input" (OSI)]

[Pause]
[Visual: title Open Source AI Definition (OSI)]
The Open Source Initiative, or OSI, publishes the Open Source AI Definition. It calls weights "the set of learned parameters" that turn an input into an output.
[Visual: stock neural network animation]
Put simply, the weights are what the model has learned.

[Visual: stock single server rack in a small server room, blue light]
Why does that matter? Whoever holds the weights can run the model on their own machines, within the licence terms.
[Visual: title Renting access vs holding a copy]
That's the difference between renting access and holding a copy.

[Visual: stock sealed steel vault cabinet beside a lit glass server cabinet]
With a closed model, you never see the weights. You rent access. Your question travels to the vendor's servers, and the answer comes back. [Pause]
[Visual: stock macro of liquid-cooled server blade, glass coolant tubes, amber and cyan]
With an open-weight model, you get the file itself, and you can run it on your own machines.

[Pause]
[Visual: title Open source is a higher bar]
Open source is a higher bar.
[Visual: list The four freedoms | Use for any purpose | Study | Modify | Share]
The OSI's definition, from October 2024, asks for four freedoms: use for any purpose without asking permission, study, modify and share.

[On-Screen Text: Open source AI (OSI) = training data information + complete code + weights]

[Visual: list What must come with the model | Training data information | Complete code | Weights]
The OSI says three things must come with the model. Detailed information about the training data. The complete code to train and run it. And the weights.

[Pause]
[Visual: title Detailed enough to rebuild]
How detailed must that data information be? The OSI says detailed enough that a skilled person could build a substantially equivalent system.
[Visual: stock source code scrolling on a monitor]
In other words, an expert could rebuild something close to the model.

[Pause]
[Visual: title Weights are the blueprints]
Think of it this way. Weights are like the finished blueprints of a building, which you can copy and extend.
[Visual: stock digital data flow animation]
Fully open source also hands you the surveyor's soil reports and the engineer's calculations. With those, you could design the same building yourself. [Pause]
[Visual: title The licence is the planning permit]
And the licence is the planning permit. It says what you may build, and for whom.

[Pause]
[Visual: title Open weights do not show the training data]
A common mix-up is to think open weights show you what a model was trained on. They don't. The file holds the learned numbers, not the documents behind them.

[Visual: stock circuit board macro, light tracing paths]
So why would a company care about the rest? Training data information tells you what went into the model.
[Visual: stock laptop with code on screen, close up]
Training code lets engineers repeat and audit the work. [Pause]
[Visual: stock empty Gulf council chamber, mashrabiya sunlight, glowing display wall]
Both help when a regulator, or your own board, asks how a model was made.

[On-Screen Text: Closed API → Open weights → Fully open (data, code, weights)]

[Pause]
[Visual: title The openness ladder]
Real releases sit at different points on that ladder.
[Visual: source 9dcfa53870]
OpenAI calls its gpt-oss models, released in August 2025, "open-weight."
[Pause]
[Visual: title MBZUAI: most open models stop at weights]
MBZUAI, the Mohamed bin Zayed University of Artificial Intelligence, says most "open" models "stop at releasing weights."
[Visual: list K2 Think includes | Training data | Weights | Deployment code]
Its K2 Think model was launched with the technology group G42 in September 2025, and MBZUAI says it includes training data, weights and deployment code.

[On-Screen Text: MBZUAI: "only open weight" vs "fully open source"]

[Pause]
[Visual: title Only open weight vs fully open source]
MBZUAI's own comparison chart makes the same split. It sorts models into "only open weight" and "fully open source."
[Pause]
[Visual: title K2-65B (2024): fully reproducible]
It also says an earlier model, K2-65B, from 2024, was "the world's first fully reproducible open-source foundation model."
[Pause]
[Visual: stock CMM probe checks a row of machined parts; one stopped]
Reproducible means outsiders can rerun the training and check the result. That's MBZUAI's claim.

[Section: Read the licence, not the label]

[Visual: title Part 2 of 7: Read the licence, not the label]
Part two: read the licence, not the label.

[Visual: stock thick open law book on a walnut lectern, lattice sunlight across pages]
The word "open" tells you little. The licence tells you much more.

[On-Screen Text: This is not legal advice]

[Pause]
[Visual: title One word, many licences]
The same word, open, covers licences with almost no conditions, and licences that rule out commercial use entirely. I'll describe what each licence says, without interpreting it.
[Visual: title Your own lawyers read the terms]
Each company's own lawyers read the terms for themselves.

[Pause]
[Visual: title Apache License 2.0 (2004)]
At the permissive end is the Apache License 2.0, from 2004.
[Visual: list Apache 2.0, in its own words | Royalty-free | Irrevocable]
In its own words, the licence is "royalty-free" and "irrevocable". Royalty-free means no fee per use. Irrevocable means it can't be taken back.

[Pause]
In return, the licence asks for little.
[Visual: list What Apache 2.0 asks | Include a licence copy | Mark changed files]
Anyone who redistributes the work must include a copy of the licence and mark the files they changed. [Pause]
[Visual: list Two more details | Patent licence ends if you sue | No trademark rights]
Two more details are worth knowing. The patent licence ends for anyone who sues, claiming the work infringes a patent. And the licence grants no rights to the maker's trademarks.
[Visual: title It covers the work, not the name]
It covers the work, not the maker's name.

[On-Screen Text: Apache 2.0: "perpetual, worldwide, non-exclusive, no-charge, royalty-free, irrevocable" · gpt-oss · Falcon-40B · Jais 13B chat (2023)]

[Visual: title gpt-oss: Apache 2.0]
OpenAI's gpt-oss uses Apache 2.0.
[Visual: source ce97ba1c80]
So does Falcon-40B, from the Technology Innovation Institute, or TII, in Abu Dhabi. TII says that licence allows "commercial use, without any royalties or restrictions."

[Visual: title Custom licences and acceptable use policies]
[Pause] Next come custom licences with acceptable use policies, lists of things you may not do with the model.

[Visual: source c40ae317fb]
Meta, the maker of the Llama models, published its Llama 3.1 licence in July 2024. The licence says it is royalty-free but "limited."
[Pause]
[Visual: list Llama 3.1 conditions | Follow Meta's policy | Display Built with Llama | Names start with Llama]
Use must follow Meta's policy. Products must display "Built with Llama", and any model built on it must start its name with "Llama".
[Visual: title Meta may end the licence on breach]
And the licence says Meta may end it on breach.

[Pause]
[Visual: title Governing law: California]
The licence also names California law as the law that governs it.
[Visual: stock Middle East at night seen from orbit, dawn limb]
For a company in Riyadh or Cairo, that's one more line its own lawyers will read.

[Pause]
[Visual: source f49843287e]
TII also changed licences between generations. Falcon 3, from December 2024, uses the TII Falcon License.
[Visual: title Apache 2.0 with modifications]
TII says it is based on Apache 2.0 "with a series of modifications", and that its use policy "may be updated from time to time".

[Pause]
[Visual: title The licence travels with the model]
Notice a pattern. Several of these licences travel with the model. [Pause]
[Visual: stock fiber optic cables with light pulses]
The TII Falcon License says anyone who passes the model on must include its use restrictions as enforceable terms.

[On-Screen Text: Gemma Terms of Use (last modified April 2026): restrictions pass to "Model Derivatives"]

[Visual: source 7c47beb512]
Google's terms for its open Gemma models, last updated in April 2026, say the same for Gemma and for models built from it. [Pause]
[Visual: title Distillation: a small model learns from a big one]
They count even models trained on Gemma's outputs. That technique is called distillation: a smaller model learns by copying a bigger model's answers. [Pause]
[Visual: title Google: no rights in Outputs]
Google says it "claims no rights in Outputs", meaning the text the model produces.
[Visual: stock digital shield animation, network security]
But it reserves the right to restrict usage "remotely or otherwise" if it believes the terms are broken.

[Pause]
[Visual: stock engineers and sales team at a long table, laptops, wall screen of node diagrams, dusk]
Say a team builds on one of these models and shares the result with a sister company or a client. The licence text says the use conditions go with it.

[Visual: title Size limits]
Then there are size limits.

[On-Screen Text: 700M monthly users (Llama 3.1) · $20M monthly revenue (Mistral, modified MIT) · 1,000 users (N-ATLaS)]

[Pause]
[Visual: number 700 million | monthly active users, Llama 3.1]
The Llama 3.1 licence says products with more than 700 million monthly active users must request a licence, which Meta "may grant" "in its sole discretion."

[Visual: source bebf5cfbb6]
Mistral, an AI model maker, says most of its open models use Apache 2.0, as of August 2026. [Pause]
[Visual: number 20 million dollars | monthly revenue triggers a commercial licence]
But it says certain models use a modified licence, under which companies with monthly revenue above 20 million dollars need a commercial licence, or Mistral's platform.

[Pause]
[Visual: source b4326c286f]
And Nigeria's N-ATLaS model sets a much lower cap.
[Visual: number 1,000 | active end-users, N-ATLaS cap]
Its terms limit use to organisations with up to 1,000 active end-users, and commercial use needs a separate agreement.

[Pause]
[Visual: title Non-commercial licences]
At the far end are non-commercial licences.
[Visual: source 1a47b609fc]
Cohere, an AI model maker, calls its Command R+ model "an open weights research release."

[On-Screen Text: Cohere Command R+ 08-2024: 104B parameters · CC-BY-NC (non-commercial)]

[Visual: number 104 billion | parameters, Command R+]
[Pause] Anyone can download the weights of this 104-billion-parameter model. But the licence is CC-BY-NC, a Creative Commons licence for non-commercial use, plus Cohere's use policy. [Pause]
[Visual: number 23 | languages, including Arabic and Turkish]
Its card says it was trained on 23 languages, including Arabic and Turkish.
[Visual: stock concentric voice waveform rings flowing into a glass AI core]
So a model can speak your customers' language, carry the word open, and still not be licensed for business use.

[Pause]
[Visual: title OSI: Llama licences fail the Open Source Definition]
Even the label is contested. The OSI says Meta's Llama licences "continue to fail the Open Source Definition." That's the OSI's view.

[Pause]
[Visual: title Open washing]
The OSI goes further. It calls this kind of labelling "open washing".
[Visual: title OSI: no EU persons allowed]
And it says newer Llama licences exclude "any persons in the European Union" from using the model. Again, that's the OSI's description.

[Section: Running it yourself]

[Visual: title Part 3 of 7: Running it yourself]
Part three: running it yourself.

[Visual: stock rack servers with blinking lights]
Now, what it takes to run a model on your own servers.
Self-hosting means the model runs on hardware you control.
[Visual: stock macro of AI accelerator die, memory stacks, gold capacitors]
The key part is the GPU, the chip that does huge numbers of calculations at once.

[On-Screen Text: gpt-oss-120b: 117B parameters, 5.1B active · one 80GB GPU, e.g. NVIDIA H100 or AMD MI300X (OpenAI)]

[Pause]
OpenAI's larger open model is called gpt-oss one-twenty-B.
[Visual: number 117 billion | parameters in gpt-oss-120b]
Despite the name, it has 117 billion parameters.
[Visual: number 5.1 billion | parameters active at a time]
Only 5.1 billion are active at a time, and it fits on a single 80-gigabyte GPU, OpenAI says. [Pause]
[Visual: stock receipt printer beside server rack feeding blank paper onto a floor pile]
That GPU, and the people to run it, is your cost line.

[Visual: stock network with only a few nodes lit, animation]
What does "active" mean here?
[Visual: title Mixture-of-Experts]
It's an idea called Mixture-of-Experts. For each piece of text it handles, the model uses only 5.1 billion of its parameters.
[Visual: stock circuit board macro, few lights switching on]
Fewer active parameters means less calculation for every word.

[On-Screen Text: gpt-oss-20b: 21B parameters, 3.6B active · "lower latency, and local or specialized use cases" (OpenAI)]

[Pause]
[Visual: number 21 billion | parameters in gpt-oss-20b]
Its smaller sibling, gpt-oss-20b, has 21 billion parameters, with 3.6 billion active.
[Visual: title Lower latency, local use]
OpenAI aims it at "lower latency, and local or specialized use cases." Latency is the wait before an answer arrives. [Pause]
[Visual: title Fine-tuning: trained further on a company's own examples]
OpenAI also says both models can be fine-tuned, meaning trained further on a company's own examples.

[Visual: number 1 billion to 10 billion | parameters across Falcon 3's four sizes]
TII's Falcon 3 comes in four sizes, from 1 billion to 10 billion parameters.
[Visual: stock laptop screen glowing in a dark room]
And TII says these models can run on "light infrastructures, including laptops."

[Visual: title NTIA report, 2024]
[Pause] Why bother? A 2024 US government report, from the National Telecommunications and Information Administration, gave one answer.
[Visual: stock digital shield animation over a server]
Open models, it said, "enable users to leverage models without sharing data with third parties."

[Visual: stock decentralised network of connected nodes animation]
[Pause] The same report gave a second reason. Open models, it said, "decentralize AI market control from a few large AI developers."
[Visual: title Less dependence on one vendor]
For a buyer, that means less dependence on one vendor's prices and decisions.

[On-Screen Text: NTIA, July 2024: 332 public comments · recommended monitoring risks, not restricting open weights]

[Pause]
[Visual: list Risks the report listed | Misuse | Failures of oversight | Unclear accountability]
The report also listed risks: misuse, failures of oversight, and unclear accountability. [Pause]
[Visual: number 332 | public comments]
After 332 public comments, it recommended monitoring those risks rather than restricting open models. That was US policy advice in 2024, and US policy may have changed since.

[On-Screen Text: Closed model: your data → vendor's servers | Self-hosted: your data stays on your servers]

[Pause]
[Visual: title Closed vendors: published data commitments]
Closed vendors answer the same worry with published data commitments.
[Visual: source 3b3a4cec9a]
OpenAI, for example, says that by default it doesn't train its models on data from its business products or its API, the connection your software uses to send it requests. [Pause]
[Visual: list OpenAI's commitments | Encryption | Customer-held keys | Zero data retention]
It says it encrypts business data, offers customer-held keys, and, for qualifying organisations, zero data retention.

[Pause]
[Visual: title Zero data retention]
Those terms deserve a plain translation. Zero data retention means the vendor doesn't keep your requests once it has answered them.
[Visual: title Customer-held keys]
Customer-held keys mean your company controls the key that unlocks its stored data. [Pause]
[Visual: stock binary code streaming down a screen]
OpenAI says it encrypts data at rest, meaning while stored, and in transit, meaning while it travels over the network.
[Visual: title Opt in to training: the customer's choice]
And customers can choose to opt in to training if they wish.

[On-Screen Text: OpenAI data residency: 10 regions incl. UAE · in-region model processing: US or Europe (as of late 2025)]

[Pause]
[Visual: stock cold aisle between server racks, cyan and magenta LED strips, haze]
It also offers data residency, meaning your content is stored inside a chosen region.
[Visual: source 6715cb68fe]
As of late 2025, OpenAI listed 10 regions for storage, including the United Arab Emirates.
[Visual: stock armoured subsea fibre cable on Gulf seabed, cyan pulse]
Running the model itself in-region was then offered only in the US or Europe. [Pause]
[Visual: title Emirates NBD: in-country inference in the UAE]
Since then, the bank Emirates NBD has announced in-country inference with OpenAI in the UAE.
Inference means running a model to get answers.

[Pause]
[Visual: list Two separate questions | Storage | Processing]
So storage and processing are two separate questions. A regulated company asks both, of any vendor, open or closed.

[Pause]
[Visual: number more than 1 million | business customers using OpenAI directly]
Plenty of companies accept the closed route. In November 2025, OpenAI said more than 1 million business customers were using it directly.

[Section: The trade-offs for a regulated company]

[Visual: title Part 4 of 7: The trade-offs for a regulated company]
Part four: the trade-offs for a regulated company.

[Visual: title The regulated-company scorecard]
For a bank, an insurer or a ministry, it comes down to a scorecard.

[On-Screen Text: Data control · Cost · Support · Security]

[Visual: stock padlocked server cage in a data centre]
Data control: open weights let you keep everything in-house. Closed vendors offer contracts, encryption and residency instead.

[Pause]
[Visual: stock small edge box, 2U server and big GPU chassis on bench]
Cost: with open weights, you buy and run the hardware. With closed models, you pay per use, and prices change often.

[Pause]
[Visual: title Support: "AS IS" or a counterparty]
Support: the Apache licence provides the model "AS IS," without warranties.
[Visual: stock signed contract on walnut desk, gold foil seal, black pen]
A vendor contract gives you a counterparty, someone on the other side of the agreement.

[Pause]
[Visual: source 448aea28d5]
And security surprises people. Hugging Face, a website where developers share models, warns about a common file format for weights called pickle. [Pause]
[Visual: stock programmer's monitor with source code]
It says loading one can enable "arbitrary code execution attacks." Put simply, opening the file can run someone else's program.

[On-Screen Text: Pickle files: "arbitrary code execution attacks" (Hugging Face)]

[Pause]
[Visual: title Scanned, but "not 100 per cent foolproof"]
Hugging Face scans uploads, but says this "is not 100 per cent foolproof."
[Visual: stock macro patch cords, one pulse stopped at an inline filter]
It suggests loading models only from people and organisations you trust, and points to a safer format called safe-tensors.

[Pause]
[Visual: title Safety is the user's responsibility]
Hugging Face is also clear about who carries the risk. It says checking a file's safety is the user's responsibility.
[Visual: stock code on screen close-up]
And it suggests relying on signed commits, a digital signature showing who uploaded a file. [Pause]
[Visual: stock data download streaming into a computer, animation]
In practice, a downloaded model belongs in the same category as any software from the internet.

[Visual: title Data, cost, support or security?]
If you ran a bank here, which of those four would you check first?

[Pause]
[Visual: source 264be67d7d]
The Central Bank of the UAE and Core42, a G42 company, announced a sovereign financial cloud in February 2026, on "dedicated and isolated infrastructure".
[Visual: stock aerial desert AI data-centre campus at golden hour, pylons, solar]
Sovereign here means computing kept under national control. The announcement concerns infrastructure, and names no model.

[Pause]
[Visual: title UAE central bank: AI guidelines]
That same week, the newspaper The National reports, the UAE central bank issued guidelines to licensed financial institutions on the responsible use of AI and machine learning. [Pause]
[Visual: title Scale AI "without compromising national control"]
Core42's interim chief executive said the cloud lets regulated institutions scale AI "without compromising national control."

[On-Screen Text: EU AI Act: open-source exemption needs a free licence "without monetisation" and public weights]

[Visual: title Rules elsewhere treat open and closed differently]
[Pause] Rules elsewhere also treat open and closed differently.
[Visual: title EU AI Act: open-source exemption]
Under the EU AI Act, the European Commission says providers of open-source general-purpose models may be exempt from some documentation duties. [Pause]
The conditions are strict.
[Visual: list Exemption conditions | Free licence | Public weights]
The licence must allow use, change and sharing "without monetisation", and the weights must be public. [Pause]
[Visual: list Still required | Copyright policy | Training data summary]
Even then, providers must keep a copyright policy and publish a summary of their training data.
[Visual: title Never for systemic-risk models]
And the exemption never applies to models the Act classes as carrying systemic risk.

[Section: One bank, two routes]

[Visual: title Part 5 of 7: One bank, two routes]
Part five: one bank, two routes.

[Visual: title The scorecard in practice]
Let's put the scorecard to work. The example is made up, but every rule in it comes from the sources we've quoted.

[On-Screen Text: Illustration: a bank in Dubai drafts customer replies in Arabic and English]

[Pause]
[Visual: stock empty marble bank hall at night, one terminal glowing]
Picture a bank in Dubai.
[Visual: stock blue-hour Gulf office, blue task tiles leave screen, gold arrives]
It wants an assistant that drafts replies to customer emails, in Arabic and English. Those emails contain account details.

[On-Screen Text: Route 1: closed model via a vendor's API]

[Visual: title Route 1: closed model via API]
Route one is a closed model, reached through a vendor's API. [Pause]
[Visual: list Vendor data checks | No training by default | Encryption | How long requests kept]
The bank checks the vendor's data commitments: no training on its data by default, encryption, and how long requests are kept. [Pause]
Then it asks where the data sits.
[Visual: title Stored in the UAE, processed in US or Europe]
As of late 2025, OpenAI could store content in the UAE, while in-region processing was offered in the US or Europe. [Pause]
[Visual: title A question for the bank and its regulator]
So the bank's risk team asks where this data would be processed, and whether that is acceptable. That's for the bank and its regulator to answer, not the vendor.

[On-Screen Text: Route 2: open-weight model on the bank's own servers]

[Visual: title Route 2: open weights on own servers]
Route two is an open-weight model on the bank's own servers. [Pause]
[Visual: stock concrete vault blast door opens onto caged server racks]
The data stays inside. But the bank takes on new jobs. [Pause]
[Visual: list The bank takes on | An 80-gigabyte GPU | People to run it]
It needs the hardware, such as an 80-gigabyte GPU for a model the size of gpt-oss-120b. It needs people to run and update it. [Pause]
[Visual: title "AS IS": no warranty]
And under Apache 2.0, it gets the model "AS IS", with no warranty.

[Pause]
[Visual: stock tabbed contract under lamp, vendor laptop, Gulf boardroom night]
Then comes the paperwork. Which model, which generation, which licence? [Pause]
[Visual: title Falcon 3: the use policy can change]
If it's Falcon 3, the TII Falcon License and its use policy apply, and that policy can change.
[Visual: title Llama 3.1: size limit and naming rule]
If it's Llama 3.1, there's a size limit and a naming rule. [Pause]
[Visual: list Before loading | Security check | Trusted source | Safer format]
And the file itself gets a security check before it's loaded, from a trusted source, in a safer format.

[On-Screen Text: Closed: effort in contracts and vendor checks | Open: effort in hardware, people and licences]

[Pause]
[Visual: title Neither route is free of work]
Neither route is free of work.
[Visual: list Closed route effort | Contracts | Vendor checks]
The closed route puts the effort into contracts and vendor checks.
[Visual: list Open route effort | Hardware | People | Licence tracking]
The open route puts it into hardware, people and licence tracking. [Pause]
[Visual: title The guidelines apply whichever model]
And the UAE central bank's AI guidelines were issued to licensed institutions like this bank, whichever model it picks.

[Section: The region's open models]

[Visual: title Part 6 of 7: The region's open models]
Part six: the region's open models.

[Visual: stock museum relief model of Arabian Peninsula, Gulf capitals linked by light]
A one-minute map of the region's open models, and the licence each one carries.

[On-Screen Text: UAE: Falcon · Jais · K2 Think | Saudi Arabia: ALLaM | Qatar: Fanar | Nigeria: N-ATLaS | Türkiye: T3 AI]

[Pause]
[Visual: list UAE models and licences | Falcon 3: TII licence | Falcon-40B: Apache 2.0 | Jais 13B: Apache 2.0]
In the UAE, Falcon 3 is under TII's own licence, unlike the Apache Falcon-40B.
[Visual: source ba51373ac9]
The original Jais 13B chat model, from 2023, is under Apache 2.0.
[Visual: number 70 billion | parameters in K2 Think V2]
And MBZUAI says its K2 Think V2 has 70 billion parameters, and is open at every stage of training.

[On-Screen Text: Jais base model: 116B Arabic tokens · 279B English tokens]

[Pause]
[Visual: stock glowing text characters streaming, data visualization]
Look inside Jais and you see the balance of languages.
[Visual: list Jais base model training | 116 billion Arabic tokens | 279 billion English tokens]
Its base model was trained on 116 billion Arabic tokens and 279 billion English ones. A token is a small piece of text. [Pause]
[Visual: title More than twice as much English]
So even this Arabic-first model saw more than twice as much English. Its model card lists commercial use, including businesses serving Arabic-speaking audiences.

[Pause]
[Visual: source b439e14e66]
In Saudi Arabia, the Saudi Data and Artificial Intelligence Authority, SDAIA, listed a 7-billion-parameter version of its Arabic model ALLaM on Hugging Face in March 2025.

[Pause]
[Visual: title One model, both routes]
ALLaM also shows that one model can take both routes.
[Visual: list ALLaM's path | IBM watsonx | Microsoft Azure | Hugging Face]
The Saudi Press Agency says it was first offered through IBM's watsonx platform, then on Microsoft Azure. Only after that did SDAIA list it on Hugging Face. [Pause]
[Visual: title Open or closed: how a model is offered]
So open and closed can describe how a model is offered, not only the model itself.

[Pause]
[Visual: source 3b77149b16]
In Qatar, the Qatar Computing Research Institute built Fanar, which supports Modern Standard Arabic plus Gulf, Levantine and Egyptian dialects.
[Visual: title Fanar-1-9B: Apache 2.0]
The model card for Fanar-1-9B states the Apache 2.0 licence.
[Visual: title Built on Gemma 2]
It was built on Google's open Gemma 2.

[Pause]
[Visual: title Fanar's warning]
Fanar's card also carries a warning worth repeating.
[Visual: list Not suitable for high-stakes | Legal | Medical | Financial decisions]
It says the model is not suitable for high-stakes legal, medical or financial decisions.
[Visual: title Open weights don't change what a model is fit for]
Open weights don't change what a model is fit for.

[Pause]
[Visual: title N-ATLaS: launched September 2025]
Nigeria's government launched N-ATLaS at the UN General Assembly in September 2025.
[Visual: title Built on Llama 3, with a 1,000-user cap]
It is built on Meta's Llama 3, under its own research licence, the one with the 1,000-user cap we met earlier.

[Pause]
[Visual: number over 500 | languages in Nigeria]
Nigeria's digital economy ministry says the country has over 500 languages.
[Visual: list N-ATLaS covers | Hausa | Igbo | Yoruba | English]
The model card names four that N-ATLaS covers: Hausa, Igbo, Yoruba and English.

[Pause]
[Visual: source 1737238d2e]
And in Türkiye, the newspaper Daily Sabah reports that T3 AI, from the T3 Foundation, entered beta testing in July 2025.

[Visual: title The licence text is what applies]
Labels vary. The licence text is what applies.

[On-Screen Text: Wissam's view]

[Visual: title Personal view: not legal or investment advice]
This next part is my personal view, and nothing here is legal or investment advice. [Pause]
[Visual: list Open models now exist for | Arabic and dialects | Nigerian languages | Turkish]
Arabic and its dialects, Nigerian languages, Turkish: each now has open models of its own, and I'm genuinely glad of it. [Pause]
[Visual: title Same word, different paperwork]
But a shared word doesn't replace paperwork. These models share one word, open, and their licences say very different things. [Pause]
[Visual: list The simple table | Every model | Exact generation | Licence | User or revenue limit]
In my experience, the companies that handle this well keep one simple table: every model, its exact generation, its licence, any user or revenue limit.
[Visual: stock office worker using a laptop]
Their own lawyers read the terms, and someone keeps the table current, because some use policies say they can change. [Pause]
[Visual: title Which licence is behind every model?]
My question for you: could your company name the licence behind every AI model it runs today?

[Section: The bottom line]

[Visual: title Part 7 of 7: The bottom line]
And the last part: the bottom line.

Three things to remember.

[On-Screen Text: 1. Open weights ≠ open source · 2. Read the licence, not the label · 3. Self-hosting means more control, and more responsibility]

[Visual: list Three takeaways | Open weights ≠ open source | Read the licence | More control, more responsibility]
One: open weights means you get the file. Open source, by the OSI's definition, also means training data information and code.

[Pause]
[Visual: title Read the licence, not the label]
Two: read the licence, not the label. Licences range from Apache 2.0 to use policies, size limits and non-commercial terms.

[Pause]
[Visual: stock server hall interior, wide shot]
Three: running a model yourself keeps data in your building. But you take on the hardware, the support and the security. Closed vendors offer contracts and residency instead.

[Pause 2s]

[Face]
This episode is part of our series, AI Explained. You'll find the whole series on the channel.
If this helped, please like the video, then subscribe and comment.
