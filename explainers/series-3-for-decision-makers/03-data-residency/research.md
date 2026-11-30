# Research: Data residency: why where your data lives decides which AI you can use

Episode 03, series 3 ("AI for Decision-Makers"). Researched 2026-11-30. Sources: `items.json` (34 sources, ids
`03-data-residency-01` to `-34`; below, `[NN]` is short for `[03-data-residency-NN]`). Every page was fetched on
2026-11-29/30.

> **Informational only, not legal advice.** This episode describes what published rules and vendor terms say, so a
> buyer knows which questions to ask. It never tells a company what it must do. Rules change (see "Conflicts and
> dates"); anyone deciding on compliance should read the current official text and ask a qualified lawyer in the
> jurisdiction. Say this on air at the start and the end.

**Link, don't repeat.** Series 2 episode 6, "AI rules in the Gulf" (`series-2-ai-in-the-gulf/06-ai-rules-in-the-region`),
covers the UAE PDPL, DIFC/ADGM, the Saudi PDPL's lawful bases, the QCB AI guideline and the CBUAE AI guidance in depth.
Series 2 episode 5 (`05-gulf-data-centre-boom`) covers the data-centre build-out and the March 2026 strikes as news;
episode 4 (`04-sovereign-ai`) covers sovereignty at the state level. Series 1 episode 3 (`03-training-vs-inference`)
explains what inference is. This episode uses only the parts of those topics a buyer needs: what must stay in
the country, what vendors offer in the country, and how to tell storage from processing.

## Facts

### The three words (definitions)
1. The OECD says there is "no single or official definition of data localisation". For its 2022 mapping it defines it as "an explicit requirement that data be stored and/or processed within the domestic territory" [01].
2. The OECD sorts localisation rules into three types: (a) keep a copy locally, but copies may go abroad and processing may happen abroad; (b) store locally, and transfer or process abroad only under defined conditions; (c) store and process locally, with transfers banned except for ad hoc exceptions [01].
3. By 2021 the OECD counted 92 data localisation measures in 39 countries. More than half had appeared in the previous five years, and two-thirds combined a storage requirement with a ban on flows [01].
4. IBM defines data residency as "the geographical location of data", meaning the physical place of the servers that store or handle it. It defines data sovereignty as the principle that nations have legal authority over data generated or processed within their borders. In IBM's words, sovereignty is a legal concept and residency a geographical category [02].
5. IBM says residency often comes from a company's own policy or contracts, while localisation is a legal requirement. Localisation can mean anything from keeping a copy in the country to a ban on transfers [02].
6. Residency does not settle sovereignty on its own: where data was collected and who it is about can also bring in a country's law. IBM's example is that GDPR can apply to data held outside the EU [02].
   - Working shorthand for the script (ours, built on [01][02]): residency = *where it sits*; localisation = *a rule that it must sit here*; sovereignty = *whose law and whose hands reach it*.

### What Gulf rules keep in the country (examples, not a full list; details in S2E6)
7. UAE health data: Federal Law No. 2 of 2019, Article 13, says health data "related to the health services provided inside State" may not be stored, processed, generated or transformed outside the UAE unless the health authority, in coordination with the Ministry, issues a resolution allowing it [03].
8. Breaking Article 13 carries a penalty of AED 500,000 to AED 700,000 (Article 24) [03]. The same law requires health data to be kept for at least 25 years from the last health procedure (Article 20) [03].
9. Latham & Watkins reports that the law came into effect in May 2019. Ministerial Decision No. 51 of 2021 (28 April 2021) kept the in-country default but added exemptions, for example overseas treatment, research, insurance claims, remote care and patient consent. Several exemptions require a copy of the data to stay in the UAE [04].
10. UAE banks: under the Central Bank's Outsourcing Regulation (C 14/2021, effective 15 July 2021), banks must keep the "Master System of Record, which includes all Confidential Data" continuously stored in the UAE [05].
11. Branches of foreign banks may, with Central Bank approval, meet that rule by keeping a copy updated at least daily in the UAE [05].
12. A UAE bank's customer Confidential Data may not be shared outside the UAE without Central Bank approval and the customer's prior written consent. The same obligations reach subcontractors of the outsourcing provider [05].
13. UAE banks may not outsource storage to a country whose laws would block the Central Bank's supervisory access to the data [05].
14. Qatar: Gulf Times reports that the QCB's Data Handling and Protection Regulation (February 2025) requires supervised financial institutions to keep the main environment where customers' personal and financial data is stored and processed inside Qatar. An environment abroad needs QCB's explicit approval [06].
15. Gulf Times also reports that the CBUAE requires licensed payment providers to keep user and transaction data in the UAE, and that the Saudi Central Bank expects customer and payment data to stay in the Kingdom. As a result, a payment provider active in several Gulf markets runs a separate set-up in each [06].
16. Saudi personal data today: the PDPL allows transfers abroad. A transfer needs a permitted purpose, must not prejudice national security or the Kingdom's vital interests, must go to a destination with adequate protection as SDAIA determines, and must be minimised. Exempt cases can rely on Saudi standard contractual clauses, binding common rules or a certificate, plus a risk assessment [07].
17. King & Spalding says SDAIA has not published its list of adequate jurisdictions, and that some other kinds of data, such as highly confidential state secrets, have separate local requirements [07].
18. The Saudi PDPL reaches entities outside the Kingdom that process the personal data of people living in Saudi Arabia (Article 3) [07].
19. Saudi proposal (not in force): on 6 October 2026, SDAIA opened a consultation, which closed on 5 November 2026, on draft rules that would add an express requirement for controllers to store personal data inside the Kingdom (draft Article 23) while still allowing lawful transfers [08][09].
20. Clyde & Co says the current Saudi framework has no general requirement to store personal data in the Kingdom. If adopted, the amendments take effect 60 days after publication in the Official Gazette [08].
21. Reed Smith says the draft wording is ambiguous. It could mean a local copy must always be kept, or it could leave today's position unchanged. Reed Smith calls the first reading a "major policy shift" for businesses that host Saudi data abroad [09].
22. Under the draft, a controller that transfers personal data outside Saudi Arabia would also have to register in SDAIA's National Register of Controllers [08].
23. Saudi cybersecurity rules: the NCA's 2024 edition of its Essential Cybersecurity Controls (ECC-2:2024) deleted the sub-control that said an entity's "information hosting and storage must be inside the Kingdom". Localisation was moved to the National Data Management Office at SDAIA, and entities are told to refer to the NDMO on localisation [10].

### Storage vs processing: what AI vendors now offer
24. OpenAI separates two things. "Data residency" means customer content is stored at rest in a region. "Inference residency" means model inference (GPU execution) on that content also runs only in that region [11].
25. ChatGPT Enterprise/Edu storage regions include the UAE. The only inference-residency regions are Europe (EEA + Switzerland), the United States and the United Arab Emirates [11].
26. Even with UAE inference residency, OpenAI says CPU processing (such as extracting text from uploaded PDFs, or routing), authentication, analytics, workspace metadata, billing, logins and external integrations (apps, MCP servers, web search) may happen or be stored outside the region [11].
27. UAE inference residency currently comes with fewer features: OpenAI lists internal search, improved memory, GPT-Live and workspace agents as unavailable [11]. Buying ChatGPT Enterprise through AWS Marketplace changes the answer: inference residency is then available only in the US [11].
28. On OpenAI's API, data-residency endpoints carry a 10% price uplift for eligible models released on or after 5 March 2026. Where a region lacks regional processing, OpenAI "may also process and temporarily store Customer Content outside of the Region" [12].
29. OpenAI's API documentation states: "Support for regional storage does not imply support for regional processing." It lists the UAE with both storage and processing, access by contacting sales [12].
30. Middle East AI News (12 Aug 2026) reported that OpenAI had switched on UAE inference residency, making the UAE the first MENA market with it, after the UAE became a ChatGPT storage-residency region in November 2025 [13].
31. On 19 October 2026, Emirates NBD and OpenAI announced that the bank would be the first in MENA to deploy GPT models using in-country inference infrastructure in the UAE. The release says this supports "local regulatory expectations around data residency, privacy and operational resilience" [14].
32. Emirates NBD says it will use the models for customer engagement, risk and compliance analytics, knowledge-heavy workflows and staff productivity, and will connect them to its internal systems, APIs and enterprise data [14].
33. On 14 October 2025, Microsoft announced in-country processing of Microsoft 365 Copilot interactions (prompts and responses) for qualified UAE organisations from early 2026, in its Dubai and Abu Dhabi data centres. Microsoft says the data is stored and processed in the UAE "under normal operations" [15].
34. Microsoft says the Copilot service was developed with the UAE Cyber Security Council and the Dubai Electronic Security Center and is compliant with the Council's AI Policy [15].
35. Anthropic's API has a per-request "inference geo" setting, either `us` or `global`. Global may run in any available geography. Its separate storage setting ("workspace geo") is US-only and cannot be changed later. US-only inference costs 1.1x the standard rate on newer models. The page lists no Gulf option [26].
36. Google Cloud says a request to a "global" AI endpoint "may be processed in any Google Cloud location around the world" and gives no residency guarantee. Locational endpoints keep machine-learning processing within that region's country or jurisdiction [27].
37. Google's per-model ML-processing table (last updated 24 Nov 2026) has columns for the US, EU, Brazil, Canada, France, Germany, Netherlands, UK, Australia, India, Japan, Singapore and South Korea, and none for a Gulf region [27].

### Cloud regions in the Gulf (dated)
38. Microsoft's first Middle East cloud regions, in Abu Dhabi and Dubai, became generally available on 19 June 2019 [17].
39. AWS launched its Middle East (Bahrain) region on 30 July 2019 and its Middle East (UAE) region on 29 August 2022 [19].
40. Microsoft opened its Qatar region on 31 August 2022 and said it was the first hyperscale cloud provider to deliver enterprise services in the country [18].
41. DCD reports that Google launched a Doha region in April 2023 and launched its Dammam, Saudi Arabia, region at an event on 15 November 2023. DCD reports that the Dammam region is operated in partnership with Aramco [25].
42. Oracle lists four Gulf public cloud regions: Riyadh, Jeddah, Abu Dhabi and Dubai, each with one availability domain [24]. DCD reports that Oracle's Jeddah region opened in 2020 [25].
43. Microsoft said its Saudi Arabia East region (Eastern Province, three availability zones) would be available to customers in November 2026 [16].
44. AWS said its first Saudi region is on track for December 2026, with more than $5.3 billion of planned investment, and that it will provide up to 50 MW in HUMAIN's AI Zone by 2028 [20].

### The resilience lesson: in-country is not the same as safe
45. On 1 March 2026, AWS said a UAE availability zone "was impacted by objects that struck the data center, creating sparks and fire". AWS later said two UAE facilities were directly struck by drones and that a strike near a Bahrain facility caused physical impacts [21][22].
46. With two of its three UAE zones impaired, AWS said S3 storage, which is designed to survive the loss of one zone, saw "high failure rates for data ingest and egress" [21].
47. AWS advised customers to back up their data and consider moving workloads to "alternate AWS Regions" [22]. On 30 April (the dashboard gives no year; the sequence places it in 2026) it said the UAE region could not "reliably support customer applications" and strongly recommended migrating to other regions [21].
48. In September 2026, AWS said it could not restore access to resources and data hosted only in the UAE zone mec1-az2. For Bahrain, it said the damage "exceeded what our regional and multi-AZ services are designed to withstand" and that resources and data held only in that region could not be restored. A Bahrain update is due in early 2027 [21][23].
49. An Amazon spokesperson told DCD that reports it would not reopen the sites contradicted its status updates, but declined to say whether they would be rebuilt or replaced [23].
50. The buyer's question this raises (framing, from [05][21]): a rule that says "store in the UAE" (fact 10) and advice to "migrate to other regions" (fact 47) can pull in opposite directions. The CBUAE regulation itself tells banks to plan for "changes in economic, political, social, legal or regulatory conditions" affecting providers abroad (Article 6.7) [05]. So the questions to ask are: where is the in-country backup, and how many separate sites are there in the country?

### Regional providers: in-country AI and sovereign cloud (dated)
51. HUMAIN is a Saudi AI company launched under PIF in May 2025 to build the AI stack, including cloud infrastructure [34]. Since 1 November 2026 it has been 51% owned by PIF and 49% by Aramco [32].
52. In August 2025 HUMAIN and Groq announced that OpenAI's openly released gpt-oss-120B and gpt-oss-20B models run on Groq's inference platform inside HUMAIN's data centres in Saudi Arabia. Saudi Gazette says the models run in HUMAIN's "sovereign data centers", in line with local rules and data-sovereignty requirements [28][29].
53. Arab News (7 Aug 2025) says the deployment lets Saudi developers, researchers and enterprises use the models under national data regulations. The companies did not disclose commercial terms [29]. These are open-weight models a customer calls through an API, not ChatGPT.
54. Core42 is a G42 company in Abu Dhabi, formed on 16 October 2023 by merging G42 Cloud, Inception and Injazat, for sovereign cloud and AI for the public sector and regulated industries [31]. (Inception was later spun back out; see S2E2.)
55. On 25 February 2026 the Central Bank of the UAE announced that it had partnered with Core42 to build a sovereign financial cloud for licensed financial institutions, as part of its Financial Infrastructure Transformation programme. The CBUAE calls it the world's first (its claim; not used on air) [30][33].
56. The CBUAE describes the platform as a dedicated, isolated infrastructure that ensures data sovereignty and resilience, powered by AI and analytics, with multi-cloud management in one framework [30]. Neither source names the AI models or says the platform is live.

## Conflicts and dates
- **OpenAI UAE inference models.** Middle East AI News (12 Aug 2026) said only GPT-5.2 was supported, with image generation also unavailable [13]. OpenAI's own help page (read 30 Nov 2026) lists the GPT-5.6 family and a different set of unavailable features [11]. The OpenAI page is newer and primary, so use it, and say "at the time of recording". This list changes often.
- **When OpenAI's UAE storage residency started.** Middle East AI News says November 2025 [13]. OpenAI's own announcement page was not fetched (see Unverified).
- **Microsoft Copilot in-country processing in the UAE** was announced for "early 2026" [15]. We have no page confirming it went live. Say "announced for early 2026".
- **Microsoft Saudi Arabia East** (due November 2026) [16] and **AWS Saudi region** (due December 2026) [20] were announced dates, not confirmed launches. The AWS region-history page lists no Saudi region as launched [19]. Use "announced to open". The AWS page's date (31 Aug 2026) is page metadata, and the text says the announcement was made at LEAP in Riyadh.
- **Saudi localisation.** The current transfer rules permit transfers [07]. The draft storage requirement [08][09] was out for consultation until 5 Nov 2026 and has not been adopted as far as these sources show, and its meaning is disputed [09]. Never say Saudi Arabia "requires local storage of all personal data".
- **QCB regulation.** The Data Handling and Protection Regulation (Feb 2025) is sourced from Gulf Times [06]. QCB's own PDFs were unreachable when fetched. The QCB Cloud Computing Regulation was published around 30 April 2024 (law-firm note; not used as a fact).
- **HUMAIN–Groq date.** The joint HUMAIN/Groq release is dated 5 August 2025 (PR Newswire; not fetched); Arab News dates its report 7 August 2025 [29]. On air: "In August 2025". Semafor (Aug 2025) reports users of the HUMAIN–Groq service in more than 130 countries, so the service is not Saudi-only (not used as a fact).
- **CBUAE–Core42 cloud is announced, not live.** The CBUAE and WAM say "partnered … to build" [30][33]; Khaleej Times called it a launch. Use "announced", never "live".
- **HUMAIN ownership changed.** Wholly PIF-owned at launch, 51% PIF / 49% Aramco since 1 Nov 2026 [32]. Say "majority-owned by PIF".
- **AWS UAE/Bahrain recovery** is ongoing, and the status page will change. Quote AWS's words with their dates [21].
- **Microsoft's Abu Dhabi region:** DCD (June 2022) said UAE Central had been de-listed and might be a reserved-access region (fetched page, not used as a fact). Microsoft's 2019 blog lists both Abu Dhabi and Dubai [17]. Say "Microsoft's UAE regions in Dubai and Abu Dhabi opened in 2019" and avoid claiming both are open to all customers today.

## Unverified (worth checking, not sourced)
- A standards-body definition (ISO/IEC, NIST, ENISA) of "data residency" or "data sovereignty": none found. The definitions used are OECD for localisation and a vendor (IBM) for residency and sovereignty. If a standards definition matters, look at ISO/IEC 22123 (cloud vocabulary) or the UAE TDRA/Cyber Security Council cloud policies.
- The UAE government's own cloud or data-classification rules for federal entities (e.g. a TDRA or Cyber Security Council cloud policy that requires in-country hosting of government data): not fetched.
- The CBUAE rule for payment providers (Retail Payment Services / Stored Value Facilities regulations) quoted secondhand in [06]: not read in the primary text.
- SAMA's cloud computing framework and its residency clauses: secondhand only, via [06].
- QCB primary texts (Cloud Computing Regulation 2024, Data Handling and Protection Regulation 2025): the PDFs were unreachable.
- Whether Microsoft 365 Copilot UAE in-country processing is generally available now.
- Whether SDAIA has adopted the amendments after 5 Nov 2026.
- Google Gemini on Google Distributed Cloud or partner clouds in Saudi Arabia/Qatar (a Google press listing mentioned "Gemini models in Saudi Arabia for regulated customers", but we did not open it).
- In-country AI from regional players: HUMAIN and Core42 now have one dated example each (facts 51-56). Ooredoo, stc and du not researched. Also not used: HUMAIN's AI Cloud on NVIDIA B300 with the Ministry of Commerce as a customer (Middle East AI News, date not confirmed); Core42 Compass API models hosted in the UAE (Qualcomm blog, Oct 2024, body not read); the Abu Dhabi Government sovereign cloud with Microsoft and Core42 (DGE, 18 Mar 2025).
- Source pages for facts 51-56 could not be fetched from this session (network blocked on 2026-11-30); they were checked through search-result text of the CBUAE, WAM, Arab News and Saudi Gazette pages. Re-open the pages before recording.
- Price premiums for in-region processing on Azure and AWS (only OpenAI's 10% [12] and Anthropic's 1.1x [26] are sourced).

## Proposed outline
- **Working title (55 chars):** "Data residency: where your AI's data lives, and why"
  - Alternatives: "Data residency vs sovereignty: an AI buyer's guide" / "Which AI can a Gulf bank use? Data residency explained"
- **First 15 seconds:** "Your AI vendor says your data stays in the UAE. That is usually true of where it's *stored*. Where the model *thinks* about it can be a different country. That gap decides which AI you can buy."
- **Chapter 1: Three words that get mixed up (≈2 min).** Residency, localisation and sovereignty, with the OECD's three types of localisation. Facts 1-6. On-screen: a three-column card (where it sits / a rule that it must / whose law reaches it).
- **Chapter 2: What must stay home in the Gulf, by data type (≈3 min).** Health data (UAE), bank records (CBUAE), Qatar's financial data, Saudi transfer rules and the pending storage proposal. Facts 7-23. Keep it to "what kind of data, what the rule says", and send viewers to S2E6 for the laws themselves. On-screen: a data-type × country grid (health / banking / payments / personal data) with source cards; mark the Saudi draft as "proposed".
- **Chapter 3: Storage is not processing (≈3 min).** The core idea of the episode. OpenAI's split between data residency and inference residency, what still leaves the country, and Anthropic's and Google's settings (`global` vs regional endpoints). Emirates NBD as the dated example. Facts 24-37. On-screen: a flow diagram of one prompt, showing the login, routing, PDF text extraction, GPU inference, storage and web search, each coloured by where it can run.
- **Chapter 4: What is actually in the region (≈1.5 min).** A dated timeline of cloud regions from 2019 to 2026, and which ones are only announced. Facts 38-44. On-screen: a Gulf map with dated pins, with announced regions drawn as hollow pins.
- **Chapter 5: Five questions for the vendor, and the resilience catch (≈2 min).** (1) Where is it stored at rest, including backups? (2) Where does inference run, and on which models? (3) Which steps still run outside the country (logins, routing, file parsing, web search, plug-ins)? (4) Does the answer change if I buy through a marketplace? (5) If the in-country site goes down, where is the copy, and is that copy allowed by our rules? Close on the AWS 2026 events as a fact about resilience, not as news (link S2E5). Facts 26-29, 45-50.
- **Analogy (not a kitchen):** a bank safe-deposit box vs the counting room. Your documents can sit in a vault in Dubai (residency), but if every time you want them read, a courier takes them to an office abroad, opens them and brings back a summary, they have still crossed the border. Inference residency means the reading happens in the same building as the vault. The courier's address label (login, routing) may still be printed abroad.
- **Visual ideas:** the three-word card; data-type × country grid; "one prompt's journey" flow diagram; map of Gulf regions with dated pins (solid = launched with source date, hollow = announced); a settings-style card showing "inference geo: global / us" (redrawn, no screenshots of third-party UIs); quote cards for CBUAE Article 6.1 and UAE Health Data Law Article 13; a "five questions" checklist card. No third-party video.
- **"What to watch next":** "If your regulator asks *where the model ran*, not just where the data sits, does your current AI contract give you an answer in writing?" Then point viewers to S3E04 (company AI policy) and S2E06 (the laws).

## Shorts (AI in 30 seconds)
1. **"Stored in the UAE ≠ processed in the UAE."** Fact: OpenAI's own documentation says "Support for regional storage does not imply support for regional processing" [12]. Takeaway: ask your vendor two questions, not one: where does it *sit*, and where does it *run*?
2. **"Your bank's master records live here."** Fact: the UAE Central Bank requires banks to keep the Master System of Record, including all confidential data, continuously stored in the UAE (in force since 15 July 2021) [05]. Takeaway: in regulated sectors, the cloud region your AI vendor uses is a compliance question before it is an IT question.
3. **"In-country isn't the same as safe."** Fact: in 2026 AWS told customers it could not restore resources and data held only in one damaged UAE zone and in its Bahrain region [21][23]. Takeaway: when data must stay in the country, ask how many separate sites the vendor has there and where the backup lives.
