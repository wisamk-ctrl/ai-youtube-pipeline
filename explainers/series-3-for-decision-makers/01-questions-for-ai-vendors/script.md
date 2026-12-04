Even with UAE data residency, your logins and billing may still sit outside the country. As of late 2026, OpenAI's own help page says so. By the end, you'll know the key questions to ask any AI vendor before you sign.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Pause]

[Section: Why buying AI is different]

First, why buying AI needs its own checklist.

[On-Screen Text: Informational only. Not legal advice.]

[Pause]

This episode is informational only. It is not legal advice. It describes what published frameworks and regulators say buyers check. It does not tell anyone what to sign.

[Pause]

A demo shows you the best case. A contract decides what happens on a bad day. Regulators and standards bodies have started writing down the buyer's questions.

[On-Screen Text: NIST AI Risk Management Framework 1.0]

[Pause]

NIST, the US government standards agency, released its AI Risk Management Framework. [Pause] It came out on 26 January 2023. NIST says it is "intended for voluntary use", and version 1.0 is now being revised. [Pause] In July 2024, it added a profile for generative AI, the kind that writes text and images.

[On-Screen Text: ISO/IEC 42001, December 2023]

[Pause]

ISO, the international standards body, published a standard called ISO forty-two thousand and one in December 2023. ISO calls it "the world's first AI management system standard". Certification under it covers how a company manages AI, not a specific product.

[Pause]

The UK government's 2020 procurement guidelines list ten considerations. Number eight is "Avoid Black Box algorithms and vendor lock in". A black box is a system whose reasoning you cannot see. Lock-in means you cannot easily leave a supplier.

[Pause]

The US Office of Management and Budget issued a memo in April 2025.

[On-Screen Text: OMB memo M-25-22, April 2025] It sets out how federal agencies buy AI.

[On-Screen Text: CBUAE, February 2026 | QCB, September 2024]

[Pause]

In the Gulf, the Central Bank of the UAE issued AI guidance in February 2026. Qatar Central Bank issued its AI guideline in September 2024. Both are addressed to licensed financial firms. But their questions are useful for any buyer.

If terms like large language model or hallucination are new, series one explains them. Now, the scorecard.

[On-Screen Text: The 10-question scorecard]

[Pause]

[Section: Your data]

Questions one and two are about your data.

Question one: will you train on our data?

[Pause]

Training is how a model learns from examples. Your prompts could become its lessons.

The US memo tells agencies to make contracts "permanently prohibit" training on their non-public data, "absent explicit agency consent".

[Pause]

SDAIA, Saudi Arabia's data and AI authority, says in its guidelines that providers should let users give or refuse consent to training. They should also let users delete their prompt history. SDAIA also says organisations should bar users from entering classified information into third-party tools.

[Pause]

Here is how one vendor words it. OpenAI's privacy page, updated in January 2026, says, "We do not train our models on your data by default." That covers its business plans and its API, the connection developers use to build OpenAI into their own software.

[Pause]

An OpenAI post from November 2025 adds, "unless a customer explicitly opts in". The UK guidance adds a related question: what data did the supplier train on?

Question two: where is our data stored, and where is it processed?

[Pause]

Those are two separate questions.

[On-Screen Text: Stored ≠ Processed]

[Pause]

Think of leasing a car. It is registered and parked in Dubai. That is your data at rest. But where is it serviced?

[Pause]

If the engine work happens in another country, the car still crosses the border. That engine work is inference: the moment the model actually computes an answer, on powerful chips called GPUs.

[Pause]

OpenAI makes this split itself. Its help page separates "data residency", meaning storage, from "inference residency", meaning processing. As of late 2026, it lists the UAE for both, for ChatGPT Enterprise and Education. One limit: with UAE inference residency, OpenAI's page says workspace agents are not available.

[Pause]

The vendor's own wording matters here. Asked whether inference residency keeps all processing in-region, the page answers, "No." [Pause] Logins, billing and workspace details, called metadata, may sit outside. New features are not covered unless OpenAI explicitly says they are. These terms change fast. [Pause] In November 2025, the tech news site Computerworld reported that inference then defaulted to the US.

[On-Screen Text: Microsoft 365 Copilot, UAE processing announced 14 Oct 2025]

[Pause]

Microsoft announced in October 2025 that Microsoft 365 Copilot would process data inside the UAE. It said this would come in early 2026, from Dubai and Abu Dhabi data centres, for "qualified UAE organizations". As of December 2026, we found no Microsoft confirmation that it is live. Microsoft says data stays in the country "under normal operations".

[Pause]

The UAE central bank's guidance also refers to "rules on data being retained in the country". A later episode in this series covers data residency in depth.

[Pause]

[Section: Proof, not promises]

Questions three and four turn claims into evidence.

Question three: what certificates can you show, and what do they cover?

[Pause]

SOC 2 is an independent auditor's report on a company's controls, meaning its safeguards. It can cover security, availability, processing integrity, confidentiality and privacy.

[On-Screen Text: SOC 2 Type 1 vs Type 2]

[Pause]

Then there are the two types. The AICPA, the US accounting body behind these criteria, explains the difference. A Type 2 report gives an opinion on whether controls worked over a period, with the tests and results. A Type 1 report has neither. So the type, and the period covered, both matter.

[Pause]

The AICPA also says it is looking into anonymous allegations about one compliance vendor offering these services. These are allegations, not findings. It says SOC services "should be thoroughly evaluated".

Back to the car. The dealer's "certified" badge might cover the showroom, not the workshop. Read the service history.

[Pause]

Certificates have a defined scope too. SGS, a certification company, says it awarded its first ISO forty-two thousand and one certificate in Saudi Arabia in November 2025. It went to Unifonic, a customer engagement platform.

[Pause]

SGS says the scope covers specific AI uses, "as defined in the Statement of Applicability". That document lists what the certificate covers. Buyers can ask to see it.

[Pause]

In the Dubai International Financial Centre, or DIFC, a financial free zone, its data protection rules say misleading claims about certifications can count as an unfair or deceptive practice. DIFC's own AI certification assesses the system, not the company. [Pause] It lasts a maximum of three years.

Question four: how did you test accuracy, and can we test it ourselves?

[Pause]

NIST lists "confabulation" as a generative AI risk. That means confident but false answers, "known colloquially as hallucinations". It suggests evaluating capability claims "using empirically validated methods".

[Pause]

The US memo goes further. Agencies test with their own data, which the vendor should not see. That test data should look like real deployment data. Contracts must not stop agencies sharing test results internally.

[Pause]

The UK guidance asks buyers to define acceptable performance and test "under a range of conditions". The UAE central bank expects bias testing once a year, or whenever a model is upgraded.

[Pause]

[Section: When things go wrong]

Questions five to seven assume something will break.

Question five: where is the human, and can we switch it off?

[On-Screen Text: Human in / on / out of the loop]

[Pause]

The UAE central bank defines three oversight models. Human-in-the-loop means a person approves each decision. Human-on-the-loop means a person watches and can step in. Human-out-of-the-loop means no person involved. That last one is "only" for low-risk, non-material processes.

[Pause]

The bank says firms should "at all times retain the clear and immediate ability" to stop using an AI system. It also says they should not use AI models they have no control over.

[Pause]

A summary of Qatar's guideline by law firm Pinsent Masons says a human oversight protocol is mandatory. The board and senior management are accountable for AI outcomes.

Question six: what happens when it fails, or the model changes?

[Pause]

NIST suggests asking for notice of serious incidents. It also suggests service level agreements, the contract's promised performance, covering response times. It suggests rehearsing incident plans "at a regular cadence".

[Pause]

Models also change underneath you. SDAIA warns that providers "may update their offerings without informing end users". The US memo suggests notice before new features, and an option to "roll-back to a previous version". The UAE central bank says automatic updates should be tested before use.

Question seven: can we, and our regulator, audit you?

[Pause]

The UAE central bank expects audit rights in contracts. It also expects annual cybersecurity reviews by independent, qualified third parties. In Qatar, according to that law firm summary, firms register every AI system and name its provider. For high-risk AI, purchase or outsourcing agreements need approval from Qatar Central Bank before signing.

[On-Screen Text: Wissam's view]

[Pause]

«[DRAFT VIEW: founder to confirm]»

This next part is my personal view, and nothing here is legal or investment advice. After many years selling software in this region, I feel proud seeing our regulators write these questions so plainly.

[Pause]

The off switch and the update notice are easy to skip. A demo shows the best day. These two questions are about day two. [Pause] So here is a question worth asking before any pilot. Can the vendor show you, live, how the system would be stopped?

[Pause]

And how will they tell you before the model changes? A clear answer to both is a good sign.

[Pause]

So my question to you: in your last AI purchase, who in your company held the off switch?

[Pause]

[Section: The exit, the bill and the risk]

Finally, questions eight to ten: leaving, paying and liability.

Question eight: how do we leave?

[Pause]

The US memo lists protections against lock-in. These include knowledge transfer, data and model portability, clear licences and pricing transparency. At contract end, it asks both sides to agree on the format and usability of the data.

[Pause]

The UAE central bank asks firms to try to use a range of AI providers where feasible. The Open Contracting Partnership, a non-profit, asks about "clear exit strategies and data portability". Its guidance was supported by AWS.

Question nine: what will we really pay?

[Pause]

The US memo favours no minimum spend and uniform, public prices. The Open Contracting guidance asks for separate pilot and production charges. A newer UK government guide, its 2025 AI Playbook, warns of hidden costs.

[Pause]

Pricing can also hide in features. As of late 2026, OpenAI says data residency comes at no extra cost on Enterprise and Education plans. The next episode goes deep on costs.

Question ten: who carries the risk if something infringes or harms someone?

[Pause]

The UK guidance says, "Allocate risk to the parties best able to manage it." NIST warns about non-standard terms that shift liability unexpectedly.

[On-Screen Text: Indemnities come with conditions]

[Pause]

An indemnity is a vendor's promise to cover you if you are sued. In 2023, Microsoft said it would defend commercial Copilot customers over copyright claims. That applied "as long as" customers used its guardrails and content filters.

[Pause]

Google Cloud described two indemnities that year, one for training data and one for output. The output one covered listed products, and only if customers did not try to infringe. These terms change. The point is that conditions are attached.

[Pause]

The UAE central bank says firms should remain responsible for outsourced AI. SDAIA names vendors and procurers among those accountable. Again, this is information, not legal advice.

[Pause]

[Section: The bottom line]

Three things to remember.

One: stored is not processed. The frameworks ask two things: where the data rests, and where the model works on it.

[Pause]

Two: proof, not promises. The standards point to a certificate's type and scope, and to testing on the buyer's own data.

[Pause]

Three: the bad day is planned before signing. The regulators' questions cover the off switch, the update notice, the audit rights and the exit.

Ten questions, one scorecard, and a much better contract conversation.

[Pause 2s]

Next in AI for Decision-Makers: what AI really costs, from licences and cloud to people and hidden costs. If this helped, please like the video, then subscribe and tell me in the comments which question you'll ask first.
