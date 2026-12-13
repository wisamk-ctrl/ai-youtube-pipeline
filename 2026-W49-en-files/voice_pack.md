# Voice-first pack · 2026-W49-en

14 chunks · about 12.8 min of speech, 50 s of face · ≈ 60 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-W49-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-face (face, 77 chars)

```
The UAE is training eighty thousand federal employees to work with AI agents.
```

## 02-voice (voice, 174 chars)

```
The goal: 50 per cent of its operations and services on AI agents, within two years. What will it take? Also this week: Claude goes on-premises, and Nvidia's chief testifies.
```

## 03-face (face, 144 chars)

```
Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.
```

## 04-voice (voice, 2204 chars)

```
Let's start in Abu Dhabi, with a plan for the whole federal government. According to WAM, the Emirates News Agency, the UAE government has launched partnerships with nine technology companies. Their job is to build agentic AI skills among federal employees. The UAE companies are Etisalat, Inception42, Presight and ai71. The global ones are Microsoft, Google Cloud, Oracle, Amazon Web Services and Accenture. WAM calls it the government's largest training programme. It aims to give more than 80,000 employees agentic AI skills. To put 80,000 in perspective: this is not one department. The training runs in five tiers, from leadership to the general workforce. And to deliver it, the government is preparing 1,000 trainers of its own, drawn from 50 federal entities. The programme includes courses, labs and workshops at several levels, and a digital learning platform that itself runs on agentic AI. There is a second piece. Wamda reports that the UAE Cabinet has adopted a platform called FedAI. It is described as a unified, secure and sovereign platform, where federal entities build and run AI inside government infrastructure. Its first cohort has 17 partners, including e&, Microsoft, IBM, Oracle, Google Cloud and the UAE company Arabic.AI. That's the news. Now, what it means. First, what is an agent? A chatbot answers you. An agent takes the step for you: it fills in the form, submits it and follows up. Second, look at the order. The government is training people at the same time as it builds the platform. Mohammad Al Gergawi, the UAE's Minister of Cabinet Affairs, says the aim is national expertise and leaders who can guide the move to agentic AI. So who feels this first? Suppliers to the federal government. If half of its operations and services run through agents, the systems they sell may have to work with those agents. And the word "sovereign" matters. It signals that where the models run, and who holds the data, will be part of the conversation. What are we watching? Which services and processes move first, and how the two-year target is measured. Before the next story, a short personal view. What follows is my opinion, from my own experience. It is not news reporting.
```

## 05-face (face, 144 chars)

```
In 25 years of enterprise software, I have rarely seen a project fail because of the technology. They fail because people were not ready for it.
```

## 06-voice (voice, 374 chars)

```
<break time="0.8s"/> So training 80,000 people alongside the platform is, to me, the right order. What I would watch is how success gets counted. Not how many people finished a course, but how many services got faster or simpler for the person using them. And there is a fair view on the other side: two years is a short time to move half of a government's work onto agents.
```

## 07-face (face, 96 chars)

```
But I would rather see an ambitious target with training behind it than a careful one with none.
```

## 08-voice (voice, 2221 chars)

```
The next stories share one question: who controls the AI? Where the model runs, who operates it, and who can see the data. Now to Las Vegas, and Amazon's re:Invent conference. AWS and Anthropic announced that Claude models can now run inside customers' own data centres, for the first time. It works through a service called AWS AI Factories. AWS installs and operates the hardware. The customer provides the space and the power. AWS says its Nitro v7 system gives "Zero Operator Access". That is designed to stop anyone, including AWS staff and model providers, from reaching customer data. And Claude is not alone. A day earlier, OpenAI said it is also bringing its models to customers' data centres through AWS AI Factories. What does it mean? Until now, a regulated organisation had two choices. Send data to a frontier model in someone's cloud, or run a smaller open model at home. This adds a third: a frontier model, at home, with the vendor running the hardware. One of the first names is from our region. Akbank, one of Türkiye's largest private banks, is looking at it. Its executive vice president, Gökhan Gökçay, says banks in Türkiye work under strict local rules on where their systems and data must reside. No Gulf customer is named so far. But the same question, where must the data sit, runs through banking and government across the Gulf. What are we watching? The price, which the announcement does not give, and the first Gulf name. Now to Washington, and a week of hard questions for Nvidia. On 30 November, Nvidia said it will use chip-tracking technology, and it created three senior security roles. AI cloud providers outside the United States that rent out its chips must now run Nvidia's "Fleet Intelligence" software. It verifies where each chip is and that it is genuine. Nvidia says more than 100,000 chips are already on it. The three roles are a chief compliance officer, a chief security officer and a vice president for global intelligence and national security. In Nvidia's statement, its chief executive, Jensen Huang, called protecting US national security and US technology leadership "core priorities" for the company. Then, on 3 December, Mr Huang faced a three-hour Senate hearing.
```

## 09-voice (voice, 2356 chars)

```
The BBC reports his words: "Regretfully, I do believe that computers are being smuggled with our chips in it." He said this came from customers, not from Nvidia itself, and that the supply chain is very complicated. The committee's leaders indicated they will subpoena Nvidia's board. And Howard Lutnick, the US Commerce Secretary, is due to testify on 17 December. What does it mean here? Last week, we covered the new questions about who rents Nvidia's chips. This goes a step further. So tracking software, and questions about who uses the chips, are becoming part of doing business with Nvidia. And notice where the rule comes from. This is not a new law. It is a condition set by the chip maker itself, on cloud providers outside the United States. What are we watching? The Commerce Secretary's testimony on 17 December, and whether Congress turns any of this into law. Three more stories. First, Anthropic. The National reports that Dario Amodei, Anthropic's chief executive, is delaying the training of its next model by at least six weeks. He says the time is for stronger security, and that it was a choice, not a response to an incident. He also asked the US Congress for safeguards on frontier AI and tighter chip export controls. Why does it matter? Teams that build on Claude can expect the next model later than planned. Second, Amazon released Ergo, an AI model with open weights. Anyone can download it and run it on their own hardware. It has 1.1 trillion parameters, and Amazon says the licence is free and allows commercial products. Amazon built it for software work and for AI agents. In Amazon's own tests, it ranks first among US open-weights models on seven coding benchmarks. If you rent it from Amazon instead, it costs 1 dollar per million input tokens, and 3 dollars per million output tokens. What does that mean? A token is a piece of a word. OpenAI's rule of thumb: 100 tokens is about 75 words. So one million tokens is roughly 750,000 words. Input is what you send the model: your question and your documents. Output is what it writes back, and output costs more. For comparison, on Anthropic's own price list, Claude Sonnet 5.5 costs 2 dollars in and 10 out, and Claude Opus 5.5 costs 4 dollars in and 20 out. But the price per token is not the whole bill, because models use different numbers of tokens for the same job.
```

## 10-voice (voice, 2391 chars)

```
Amazon says that on its own software tasks, Ergo averaged 1.41 dollars per task, about 10 per cent less than the open model Kimi K3.1 Pro. And on that same test, the closed models from Anthropic and OpenAI still scored higher. So, on Amazon's own numbers, Ergo wins on price, not on top scores. There is a hardware story too. The Decoder reports that Amazon paired Ergo with a new chip set-up of its own, built for much faster answers. Yet AWS still plans to add 2 million more Nvidia chips by the end of 2028. Its own chips are an addition, not a replacement. Why does it matter? Download it, and it is one more route to a capable model inside your own walls. Rent it, and it costs less per token than the leading closed models. And these are Amazon's own scores, so independent tests will matter. Third, Nvidia again. Its software OpenShell sets what an AI agent is allowed to touch: which systems, which data, which outside services. Justin Boitano, Nvidia's vice president of enterprise, called it "the three-point seatbelt for agents". Nvidia has given it to the Cloud Native Computing Foundation. Why does it matter? Any plan to put agents to work, including a government's, needs limits like these. One thing on the radar. In Cairo, CFA Society Egypt has launched an AI investment challenge for students. 14 teams from eight Egyptian universities are taking part. It is a small sign of where finance talent is heading. And one event to explain before it starts. GITEX Global opens in Dubai on Monday, the seventh of December. So what is it? GITEX is a technology trade show, now in its 46th edition. Its organisers call it the world's largest tech and AI event. They expect more than 6,000 exhibitors, and visitors from more than 120 countries. This year it opens with a one-day summit at Dubai World Trade Centre. Then the show moves to its new home at Expo City Dubai, from the 8th to the 11th. The big names are on the floor: AWS, Etisalat, G42, Google, Huawei, IBM, Lenovo, Microsoft and Oracle. And so are governments. The organisers count more than 400 government entities among the exhibitors. What does it mean for the region? GITEX is where many of the Gulf's technology projects are announced: partnerships and launches, in one week, in one place. And look at this year's themes in the organisers' programme: AI sovereignty, regulation, the agentic economy and data centres.
```

## 11-voice (voice, 535 chars)

```
Those are the same themes as this episode. What are we watching? Which government projects are announced, who builds them, and where the AI behind them runs. We'll bring you the biggest announcements as they land. The week in three points. One: the UAE is training 80,000 people while it builds the platform for government agents. Two: Claude can now run inside a customer's own data centre, and OpenAI says its models are coming too. Three: Nvidia is tracking its chips, and its chief has told the Senate that some are being smuggled.
```

## 12-face (face, 116 chars)

```
And the thread tying them together: control. Who runs the model, where the data sits, and who is watching the chips.
```

## 13-voice (voice, 138 chars)

```
And you? Where does your AI run today, and who else can see the data? Next week: the announcements from GITEX that matter for this region.
```

## 14-face (face, 129 chars)

```
If this episode was useful, give it a like, subscribe to the channel, and tell us what you think. Thanks for watching, take care.
```
