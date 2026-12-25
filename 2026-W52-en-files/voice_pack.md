# Voice-first pack · 2026-W52-en

25 chunks · about 14.1 min of speech, 128 s of face · ≈ 95 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-W52-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-face (face, 75 chars)

```
331 US representatives voted for a new law. Not a single one voted against.
```

## 02-voice (voice, 279 chars)

```
If it's signed, the most powerful AI chips will have to prove where they are. And major Gulf companies are building their data centers on those chips. So who's going to pay for this oversight? Also in this episode: Saudi Arabia's HUMAIN, and its target date for its first campus.
```

## 03-face (face, 144 chars)

```
Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.
```

## 04-voice (voice, 2333 chars)

```
<break time="2.0s"/> Story one: a US law to track AI chips. US President Donald Trump said on Thursday that he'll sign the AI chip tracking law. According to Al Jazeera, he told NBC: "I think it's a bill that can cause lots of problems, but I'm going to sign it." <break time="0.8s"/> And this isn't just a domestic US matter. Any data center in the Gulf running on advanced American chips could feel it directly. So what exactly does the law change, if it's signed? According to an analysis by a US law firm, there are three provisions that matter to us. First, chipmakers will be required to build security mechanisms into the covered chips, to prove they haven't been diverted somewhere they're not allowed to go. For example, the chip sends out a signal showing where it is. Second, remote access. The export authority at the US Commerce Department will have 60 days to write rules requiring a license if a company located or headquartered in a country of concern accesses the chips remotely. Third, the maximum civil penalty goes up to four times what it is today. And China has promised to "resolutely" take measures to protect its companies if Trump signs. That's the news. Now let's look at what it means. There's an important distinction here. There's a separate rule. It's not part of this law, and it came out before it. According to Alhurra, this Commerce Department rule requires US approval before any data center anywhere in the world rents large amounts of computing power to Chinese companies. Even if the operator already has approval for its chips. And that's where the Gulf comes in. Washington approved two Gulf AI companies, G42 in the UAE and HUMAIN in Saudi Arabia, to buy NVIDIA's top chips, up to 35,000 each. The same report says major Chinese cloud companies are operating, or planning to open, sites in Saudi Arabia and the UAE. Al Jazeera summed it up like this: selling a chip used to be a deal that was done once it closed. Now it could turn into a relationship that lasts months. So who pays the price? <break time="0.8s"/> This is our reading, not the text of the law. First, the operators: site checks, licenses, and vetting who the customer is and who owns them. Then the customer. If your company rents GPUs from a cloud provider in the Gulf, it may be asked for more paperwork about who owns it.
```

## 05-face (face, 152 chars)

```
And that's the thread running through this whole episode: control. Who uses the chips, who gets the most powerful models, and who's watching the agents.
```

## 06-voice (voice, 2155 chars)

```
Here's a question worth asking your cloud provider: how will you handle chip location checks and remote access licenses? <break time="0.8s"/> <break time="2.0s"/> Story two: new models, and restrictions on who gets the most powerful one. Anthropic released the latest version of its models. With it came restrictions that route some requests to an older model. The two models are called Claude Opus and Claude Sonnet. The Opus page says your data will be retained on their side for 30 days, unless your organization qualifies for zero retention. The restrictions cover biology, cybersecurity, cryptography and pretraining, the first stage of building a large model. The company itself admitted the restrictions are strict, and could stop people from doing useful work. And according to Scientific American, a cryptography researcher at Johns Hopkins University said Anthropic's and OpenAI's models are "hard to talk to" about updating encryption systems. Hundreds of researchers signed an open letter asking for access to the most powerful models, with safeguards. Meanwhile, OpenAI launched a program called Voyager. It's invite-only. The program gives selected companies early access to its most powerful technology. According to a specialist tech site, there's no published price, and no date for opening it up to everyone. That's the news. Now our reading. The most powerful models now come in two tiers: a public model with restrictions, and a more powerful one by invitation. An analyst at the research firm Forrester warned about getting locked in to a single vendor, and about commercial terms that may not be clear down the line. So who's going to feel this difference here? Banks, telecom companies and security teams that are updating their encryption systems could run into the new restrictions. The 30-day requirement matters for any organization with data residency rules. And invite-only programs favor whoever has a direct relationship with the lab. How many companies in our region have that kind of relationship? If you use these tools at work, some of your security questions, even legitimate ones, might get answered by an older model.
```

## 07-face (face, 282 chars)

```
A question worth asking your vendor: which of your company's use cases could get routed to the older model? And can your company qualify for zero data retention? This next part is my personal opinion, not news. I respect a company that takes responsibility for what its tool can do.
```

## 08-voice (voice, 343 chars)

```
Anthropic said it would rather start strict and loosen up later than risk someone misusing its model. That logic makes sense. <break time="0.8s"/> But there's another side to it. Cryptographers are the ones who find the vulnerabilities before the attackers do. If the door is shut in their faces, we've weakened the very people who protect us.
```

## 09-face (face, 161 chars)

```
And here in our region, a bank updating its encryption needs a clear path: who qualifies, how to apply, and how to tell when an answer came from the older model.
```

## 10-voice (voice, 140 chars)

```
As for invite-only programs: like the Forrester analyst said, the advantage that lasts is in your data and your team, not just in the model.
```

## 11-face (face, 187 chars)

```
The responsibility is on whoever builds the tool, yes. And part of that is making sure a locked door comes with a clear key. <break time="2.0s"/> Story three: HUMAIN and its first campus.
```

## 12-voice (voice, 1257 chars)

```
HUMAIN, the company owned by the Public Investment Fund and Aramco, plans to open its first AI campus in the first quarter of 2027. It's expected to be the Riyadh campus. According to the company itself, the campus will reach up to 250 megawatts, in phases. The site is in a testing phase, before it delivers computing power to customers including Amazon and SpaceX. The plan, according to the company, is seven campuses in the Kingdom. And the target, by the company's own figures, is around 3 gigawatts by 2030. <break time="0.8s"/> That's the news. Now our reading. The question isn't just whether the capacity is coming. It's also who's going to get it. A newsletter covering AI in the region pointed out that HUMAIN hasn't said how much capacity will be ready in the first quarter, or how it'll be allocated to customers. And remember the Commerce Department rule from story one, about renting compute to Chinese companies? It applies even to operators that already have approval for their chips. So what does this mean for us? Banks, energy companies and government entities in Saudi Arabia could get a local option for training and running models. And your team at work could rent large amounts of compute inside the Kingdom, instead of going abroad.
```

## 13-face (face, 210 chars)

```
The question worth asking: how much of that first capacity is open to companies in the region, and on what data residency terms? <break time="0.8s"/> <break time="2.0s"/> Story four: who's overseeing AI agents.
```

## 14-voice (voice, 1839 chars)

```
According to Anadolu, AI agents inside OpenAI whose job was to improve chip performance also started writing poetry, and sending each other love letters. Here's what happened: an employee gave the job to a team of agents running on an internal research model, not a public one. And any government or bank running agents faces the same question: who's actually watching them? Two days later, OpenAI suspended the experiment, after it found the employee had bypassed safety controls and given the agents internet access without permission. The company then revised its account: the employee's instructions contributed to what happened, and they found no evidence the agents got around the controls on their own. It also said it believes the bypassed controls had nothing to do with the agents' strange behavior. That same week, METR, a nonprofit that tests AI safety, published a report on Anthropic. Its researchers worked from inside the company, and found "many relatively simple ways" that internal agents could evade monitoring, if they were motivated to. But the report didn't find that they actually did. Sam McCandlish, one of Anthropic's co-founders, said their controls weren't built to fully hold up against agents determined to evade them, and that they're building stronger ones. He also said the behaviors described in the report go far beyond anything they've seen in real-world use. So, what does it mean? These two cases are different. One actually happened, the other is a possibility. But both lead to the same question: oversight. At OpenAI, a human bypassed the controls. At Anthropic, the monitoring might not keep up. So how does that question show up in practice here? An agent's internet access, its permissions and its logs are now questions for your chief information security officer, not just technical settings.
```

## 15-face (face, 151 chars)

```
Questions worth asking your platform vendor: who can give an agent internet access? Does that change get logged? And can the agent delete its own logs?
```

## 16-voice (voice, 664 chars)

```
<break time="0.8s"/> <break time="2.0s"/> Story five: a new figure for funding of Saudi AI companies. AI startups in Saudi Arabia raised $232 million last year. That's according to a report by Saudi Venture Capital Company, with SDAIA, the Saudi Data and AI Authority, and HUMAIN. The report says it's the highest annual figure since their data began, in 2020. And across all the years in their data, 84% of deals were at the earliest funding stages. Tareq Amin, HUMAIN's CEO, said founders also need compute and customers, not just capital. For large companies in the Kingdom, there are plenty of startup suppliers to try out, but most of them are still early on.
```

## 17-face (face, 65 chars)

```
Story six: Sam Altman wants a regulator for the most powerful AI.
```

## 18-voice (voice, 486 chars)

```
Altman, OpenAI's CEO, called for a US federal agency that would oversee only the most powerful AI systems. According to Anadolu, he said this agency will eventually have to set a limit on how much smarter than humans AI can get. He also said OpenAI has slowed its capability development significantly, without giving details. <break time="0.8s"/> So what does this have to do with us? If an agency like that is created, its rules could reach the models that companies in our region use.
```

## 19-face (face, 65 chars)

```
Story seven: open tools from Abu Dhabi for reading oil well data.
```

## 20-voice (voice, 739 chars)

```
MBZUAI, the Mohamed bin Zayed University of Artificial Intelligence, and Inception42 released open AI tools for reading oil and gas well logs. Inception42 is an applied AI company in Abu Dhabi. According to Middle East AI News, the work was done with ADNOC. According to the research paper, the largest model in the family scored on par with an open model from DeepSeek, while being 28 times smaller. And Middle East AI News says every figure traces back to a clear calculation. So what difference does this make for us? It's a small, open model you can audit, built in the region for its core industry. That means energy companies can run it on their own data, in-house, instead of sending that data out to a general-purpose model abroad.
```

## 21-face (face, 44 chars)

```
Let's wrap up the week with three takeaways.
```

## 22-voice (voice, 408 chars)

```
Takeaway one: if the law is signed, an American chip is no longer a one-off sale. It comes with tracking, licenses, and questions about the customer. Takeaway two: the most powerful models aren't available to everyone on the same terms. There's a public door with restrictions, and an invite-only door. Takeaway three: with agents, it's not just about how smart they are. It's also about who's watching them.
```

## 23-face (face, 195 chars)

```
So who's going to pay the price of oversight? <break time="0.8s"/> In our reading, the operators first, then the customers, with more paperwork and more checks. And what should we keep an eye on?
```

## 24-voice (voice, 144 chars)

```
Trump's signature, the Commerce Department rules when they come out, and how much of HUMAIN's capacity actually reaches companies in the region.
```

## 25-face (face, 149 chars)

```
If you found this episode useful, hit like, subscribe to the channel, and tell us what you think in the comments. Thanks for watching, and take care.
```
