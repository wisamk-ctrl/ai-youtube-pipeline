Your AI vendor says your data stays in the UAE. That promise is often about where it is stored. Where the model actually reads it can be another country. By the end, you'll know how to tell those apart.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Pause]

One note first. This episode describes what published rules and vendor terms say. It is not legal advice. Rules change, so the current official text and a qualified lawyer have the final word.

[Section: Three words that get mixed up]

First, three words people use as if they meant the same thing.

[Pause]

Start with localisation. The OECD, an international organisation of governments, says there is no single or official definition.

For a 2022 study, it used this one: a rule that data must be stored, processed, or both, inside the country.

The OECD sorts these rules into three types.

[Pause]

One: keep a copy at home, but copies can travel and processing can happen abroad.

Two: store at home, and send or process abroad only under defined conditions.

Three: store and process at home, with transfers banned except for case-by-case exceptions.

[On-Screen Text: OECD: 92 localisation measures in 39 countries, by 2021]

[Pause] The OECD counted 92 such measures by 2021. [Pause] They were spread across 39 countries. More than half had appeared in the previous five years.

Now the other two words. IBM, the US technology company, defines data residency as the geographical location of data. In plain words, it is the physical place of the servers that store or handle it.

[Pause]

Data sovereignty, IBM says, is the principle that nations have legal authority over data generated or processed within their borders. Sovereignty is a legal idea. Residency is a geographical one.

IBM adds that residency often comes from a company's own policy or contracts. Localisation is a legal requirement.

[Pause]

Residency alone does not settle whose law applies. Where data was collected, and who it is about, can matter too.

[On-Screen Text: Residency = where it sits | Localisation = a rule that it must sit here | Sovereignty = whose law reaches it]

[Pause]

For a Gulf buyer, this matters. Several rules coming up are localisation rules, while a vendor's residency promise is a company policy.

[Pause]

So here is a working shorthand. Residency is where it sits. Localisation is a rule that it must sit here. Sovereignty is whose law, and whose hands, can reach it.

[Section: What must stay home in the Gulf]

Next, what kinds of data some Gulf rules keep in the country.

[Pause]

These are examples, not a full list. Our earlier episode on AI rules in the Gulf covers the laws themselves.

Health data in the UAE comes first. The health data law is Federal Law Number 2 of 2019.

[On-Screen Text: UAE Federal Law No. 2 of 2019, Article 13]

[Pause]

Its Article 13 covers health data linked to health services provided inside the UAE. That data may not be stored, processed, generated or transformed outside the country. The exception is a resolution from the health authority, in coordination with the Ministry.

Breaking that rule carries a penalty of between [Pause] 500,000 and 700,000 dirhams.

Latham and Watkins, an international law firm, reports that a 2021 ministerial decision kept the in-country default but added exemptions. These include overseas treatment, research, insurance claims, remote care and patient consent. Several still require a copy of the data to stay in the UAE.

[Pause]

Now banks. The Central Bank of the UAE has an outsourcing regulation, in force since July 2021.

[On-Screen Text: CBUAE Outsourcing Regulation, Article 6.1: Master System of Record stored in the UAE]

It says banks must keep the Master System of Record, which includes all confidential data, continuously stored in the UAE. Think of it as the bank's official book of record.

[Pause]

Customer confidential data may not be shared outside the UAE without Central Bank approval and the customer's prior written consent. Those duties reach the provider's subcontractors too.

[Pause]

In Qatar, the newspaper Gulf Times reports on a Qatar Central Bank regulation from February 2025, on data handling and protection. Supervised financial institutions must keep their main environment for customer data inside Qatar. An environment abroad needs the central bank's explicit approval.

[Pause]

Saudi Arabia works differently, and its rules are moving. [Pause] According to King and Spalding, a law firm, the Personal Data Protection Law allows transfers abroad under conditions.

A transfer needs a permitted purpose, and must not harm national security or the Kingdom's vital interests. The destination needs adequate protection, as judged by SDAIA, the Saudi data and AI authority. King and Spalding says SDAIA has not yet published its list of adequate countries.

[On-Screen Text: Saudi draft Article 23: PROPOSED, not in force]

[Pause]

Then there is a proposal. In October 2026, SDAIA opened a consultation on draft rules. It closed on the fifth of November.

Draft Article 23 would add an express requirement to store personal data inside the Kingdom, while still allowing lawful transfers.

[Pause]

Reed Smith, another law firm, says the wording is ambiguous. It might mean a local copy must always be kept, or it might change nothing. As of recording, our sources do not show it adopted.

[Section: Storage is not processing]

Now the core idea. Where data sits, and where the model works on it, are two different questions.

[Pause]

Inference is the moment an AI model reads your request and produces an answer. It runs on GPUs, specialised chips built for that heavy maths.

[Pause]

OpenAI separates the two. Data residency, in its terms, means your content is stored at rest, sitting on disk, in a chosen region. Inference residency means the model's GPU work on that content also runs only in that region.

[Pause]

Think of a bank safe-deposit box. Your documents sit in a vault in Dubai. That is residency. But suppose every time you want one read, a courier takes it to an office abroad, opens it, and brings back a summary. Your documents still crossed the border. Inference residency means the reading happens in the same building as the vault.

[Pause]

Even then, the courier's address label may be printed abroad.

[On-Screen Text: May still run outside the region: logins, routing, PDF text extraction, analytics, billing, web search, apps]

That label is the small print. OpenAI says that even with UAE inference residency, some steps may happen or be stored outside the region. These include pulling text out of uploaded PDFs, routing requests, logins, analytics and billing.

[Pause]

They also include outside connections, such as apps and web search.

As of November 2026, OpenAI lists three inference-residency regions for ChatGPT Enterprise: Europe, the United States and the UAE. At the time of recording, the UAE option has fewer features. If you buy through AWS Marketplace, Amazon's software store, inference residency is available only in the United States.

[On-Screen Text: "Support for regional storage does not imply support for regional processing." (OpenAI)]

[Pause]

OpenAI's developer documentation puts it in one sentence: "Support for regional storage does not imply support for regional processing."

[Pause]

A dated example. On the nineteenth of October 2026, Emirates NBD, a Dubai-based bank, announced a deal with OpenAI. The bank says it will be the first in the Middle East and North Africa to run GPT models on in-country inference in the UAE.

[Pause]

Microsoft, in October 2025, announced in-country processing for Microsoft 365 Copilot for qualified UAE organisations, for early 2026. [Pause] It says the data is stored and processed in the UAE "under normal operations". As of December 2026, we found no Microsoft confirmation that it is live.

Other vendors use different switches. Anthropic, the company behind the Claude models, offers an inference setting of United States only, or global.

[Pause]

Global can run in any available geography.

Google Cloud says a request to a global endpoint, the web address your software calls, may be processed anywhere in the world. As of November 2026, neither company's processing documentation that we read lists a Gulf option.

[Section: What is actually in the region]

Next, a short timeline, so you know what exists and what is only announced.

[Pause]

A cloud region is a cluster of data centres in one area. An availability zone is a separate site inside it.

[On-Screen Text: UAE 2019 (Microsoft) | Bahrain 2019 (AWS) | UAE & Qatar 2022 | Doha & Dammam 2023 (Google) | Microsoft & AWS Saudi: announced for late 2026, not confirmed open]

Microsoft's UAE regions in Dubai and Abu Dhabi opened in 2019. AWS, Amazon's cloud arm, launched its Bahrain region the same year.

[Pause]

In August 2022, AWS added a UAE region and Microsoft opened one in Qatar.

DatacenterDynamics, a trade publication, reports Google launched regions in Doha and in Dammam, Saudi Arabia, in 2023.

Oracle lists four Gulf regions: Riyadh, Jeddah, Abu Dhabi and Dubai. So a Gulf buyer already has several choices of where data is stored. Where the AI itself runs is the harder question.

[Pause]

Microsoft said its Saudi region would open in November 2026; AWS said its own was on track for December. As of early December, we found no official confirmation that either is open.

[Pause]

Regional companies offer in-country AI too.

[On-Screen Text: HUMAIN, Saudi Arabia, Aug 2025: OpenAI's open models in Saudi data centres | Core42, UAE, Feb 2026: sovereign financial cloud with the Central Bank (announced)]

HUMAIN is a Saudi AI company, majority-owned by the Public Investment Fund. In August 2025, HUMAIN and its partner Groq announced OpenAI's openly released models running in HUMAIN's data centres in Saudi Arabia. These are models a company calls from its own software, not ChatGPT.

[Pause]

Core42 is G42's cloud and AI company, based in Abu Dhabi. In February 2026, the Central Bank of the UAE announced it had partnered with Core42 to build a sovereign financial cloud. It is meant for licensed financial institutions. Our sources do not confirm that it is live.

[Pause]

So the same two questions apply as with the US vendors. Where is the data stored? And where does the model actually run?

[Pause]

[Section: Five questions and the resilience catch]

Finally, what to ask a vendor, and why in-country is not the same as safe.

[Pause]

[On-Screen Text: 1. Where is it stored, including backups? 2. Where does inference run, on which models? 3. Which steps still run abroad? 4. Does a marketplace change it? 5. If the site goes down, where is the copy?]

One: where is my data stored at rest, including backups? Two: where does inference run, and on which models? Three: which steps still run outside the country? Four: does the answer change if I buy through a marketplace? Five: if the in-country site goes down, where is the copy, and do our rules allow it there?

[Pause]

Here is why the fifth matters. On the first of March 2026, AWS said a UAE availability zone was impacted by objects that struck the data centre. AWS later said two UAE facilities were directly struck by drones. With two of its three UAE zones impaired, even storage built to survive losing one zone saw high failure rates.

[Pause]

[On-Screen Text: AWS, September 2026: unable to restore data held only in one UAE zone or only in Bahrain]

AWS advised customers to back up data and consider moving workloads to other regions. In September 2026, it said it could not restore data held only in one UAE zone, or only in its Bahrain region. AWS says a Bahrain update is due in early 2027.

[Pause]

Now set that beside the bank rule: store in the UAE. And beside the advice: move to other regions. They can pull in opposite directions.

[On-Screen Text: Wissam's view]

[DRAFT VIEW: founder to confirm]

This next part is my personal view.

[Pause]

I feel proud seeing in-country AI arrive in this region, with a Dubai bank announcing it will run these models on infrastructure in the country. When I was selling, many clients asked in writing where the servers sit and what happens to the data. [Pause] They asked where the data is stored, where it is processed, and how it is secured and encrypted. With AI, those questions matter even more, because the model may run somewhere else.

[Pause]

Here is something practical. A useful habit is to get those five answers in writing, model by model and feature by feature. And to read them with compliance and IT in the same room. Those two teams often read the same document and hear different things. What goes into a contract is a question for your lawyer.

[Pause]

So my question to you is this. If your regulator asked where the model ran, not just where the data sits, could you show them the page?

[Section: The bottom line]

Three things to remember.

[Pause]

First, residency, localisation and sovereignty are different. Where data sits, a rule that it must sit there, and whose law reaches it.

[Pause]

Second, storage is not processing. Two questions follow for any vendor: where does it sit, and where does it run?

[Pause]

Third, in-country is not the same as resilient. The AWS outage shows what else matters: how many separate sites hold the data, and where the backup lives.

[Pause]

And again, this is not legal advice. The current official text and a qualified lawyer have the final word.

[Pause 2s]

Next in «AI for Decision-Makers»: how to write a company AI policy, so your teams know what they can use, and how.

If this helped, please like the video, then subscribe, and tell me in the comments which question your vendor found hardest to answer.
