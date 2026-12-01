# Voice-first pack · 2026-s2e05-gulf-data-centres-en

8 chunks · about 11.3 min of speech, 27 s of face · ≈ 45 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-s2e05-gulf-data-centres-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-face (face, 94 chars)

```
A single AI data centre can use as much electricity as a hundred thousand homes, the IEA says.
```

## 02-voice (voice, 128 chars)

```
The Gulf is planning many. By the end, you'll understand what a gigawatt of AI means, who is building it, and what 2026 changed.
```

## 03-face (face, 144 chars)

```
Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.
```

## 04-voice (voice, 2380 chars)

```
First, the basics. A data centre is a building full of computers that run websites, apps and AI. So how do you measure one? Not by floor space, but by power. According to the International Energy Agency, the IEA, a traditional one uses between 10 and 25 megawatts. A hyperscale AI centre, meaning a giant site built for AI, can exceed 100 megawatts. The IEA says the largest data centre now being built could use as much electricity as 2 million homes. So what is a megawatt here? The consultancy Knight Frank defines it as one million watts. In a data centre, it usually means the IT load. That is the amount of computing equipment the site can power. A gigawatt is 1,000 megawatts. Here is a simple way to picture it. Think of your home's electricity connection in a Gulf summer. The number of rooms does not tell you how many air conditioners can run at once. The size of the connection does. A data centre's megawatts are that connection. The hundred thousand homes from the start? That is one 100-megawatt AI site. Across the world, this adds up. The IEA says data centres used 1.5 per cent of global electricity in 2025. By 2030, in its base case, that rises to about 3 per cent. One more idea: distance. Latency is the delay as data travels between a user and a computer. The property firm JLL says AI training, the process of teaching a model, does not need low latency. Training sites of 100 megawatts and above "follow available power." Work that needs fast answers stays near major cities. That is why a Gulf site can serve users far away. OpenAI says Stargate UAE, its giant AI computing project in Abu Dhabi, could reach users within 2,000 miles. That is up to half the world's population. Now to the biggest single plan in the region, in Abu Dhabi. Stargate UAE was announced on 22 May 2025. OpenAI called it the first international deployment of Stargate, its programme of very large AI data centres. OpenAI describes the project as a 1-gigawatt cluster, a group of AI computing buildings working together. That cluster sits inside a much bigger plan, the 5-gigawatt UAE–U.S. AI Campus. G42, the Abu Dhabi technology group, says the campus covers about 10 square miles. It says the campus will be powered by nuclear, solar and natural gas. Who does what? According to G42, it builds the cluster through its company Khazna Data Centers. OpenAI and Oracle operate it.
```

## 05-voice (voice, 2350 chars)

```
NVIDIA, the chipmaker, supplies AI computing systems called Grace Blackwell GB300. Cisco provides security and networking, and SoftBank is a partner. <break time="0.8s"/> The first stage is 200 megawatts. When it was announced, that stage was expected to go live in 2026. Mubadala, the Abu Dhabi investor, said first-phase construction was expected to finish in the third quarter of 2026. When this episode was researched, no source we checked confirmed it was operating. The price has grown. In January 2026, His Excellency Omar Sultan Al Olama, Minister of State for Artificial Intelligence, put it at more than 30 billion dollars. He said that was about half as much again as the first estimate, of around 20 billion in spring 2025. Reports differ on exactly what the figure covers. In January 2026, G42's chief executive described the pace after the first stage. He said it would add "anywhere between 200 to 500 megawatts per quarter." <break time="0.8s"/> The goal is the full 5 gigawatts. Beyond Stargate, Khazna plans more than 1 gigawatt of new capacity over five years. It announced that plan in October 2025. More than 400 megawatts of it is abroad, in markets such as Saudi Arabia and Italy. Microsoft and G42 also announced 200 megawatts in the UAE, delivered through Khazna. It is part of the 15.2 billion dollars Microsoft says it is investing in the UAE. How tight is the market? Knight Frank said in October 2025 that UAE live capacity had passed 376 megawatts. Vacancy, the share of space still free to rent, was just 2.4 per cent. Knight Frank called that one of the lowest in Europe, the Middle East and Africa. Next, Saudi Arabia, and then a quick tour of the neighbours. HUMAIN was launched in May 2025 as a company of the Public Investment Fund. In May 2025, it targeted 1.9 gigawatts by 2030. For 2034, the target was 6.6 gigawatts. Its chief executive said that would cost 77 billion dollars at market rates at the time. Episode 3 covers how those targets have moved since. HUMAIN has secured 211 plots of land across the country. Its Riyadh and Dammam sites were planned at 100 megawatts each, to begin with. The target was the second quarter of 2026. Their launch was not confirmed in our sources. The partner list is long. HUMAIN announced an "AI Zone" with AWS, Amazon's cloud business, worth more than 5 billion dollars.
```

## 06-voice (voice, 2394 chars)

```
It is a dedicated area for AI computing and services. It has a 1-gigawatt joint venture with stc, the Saudi telecoms group, and another with the chipmaker AMD and Cisco. And xAI, the company behind Grok, plans a 500-megawatt data centre with HUMAIN, its first outside the US. The global clouds are arriving too. A cloud region is a cluster of data centres a provider runs in one country. In August 2026, AWS said its first Saudi region was on track for December 2026. Microsoft said its Saudi Arabia East region would be available in November 2026. Around the Gulf: in Oman, a consortium led by the Omani firm Mubbadrah plans an AI data centre of up to 400 megawatts in Salalah. In Kuwait, power is the planning question. According to the business news site AGBI, peak summer demand has led Kuwait to import electricity through the GCC Interconnection Authority. And Bahrain was early: AWS opened a region there in 2019. Now the hard part: what can go wrong. Computers like it cool. ASHRAE, the engineering body, recommends keeping them between 18 and 27 degrees Celsius. Two groups looked at the heat: Rest of World, a technology news site, and Climate Central, a climate research group. They found every UAE data centre sits in an area averaging above 27 degrees. Cooling needs water. Citing the market research firm Mordor Intelligence, Rest of World reports the Middle East and Africa's data centre water use rising sharply. In 2025, it was 119 billion litres. By 2030, it is projected at more than 426 billion. Gulf summers push operators toward evaporative cooling, which uses water to carry heat away. Khazna says it is exploring reuse of treated sewage water. Then came the strikes. <break time="0.8s"/> In March 2026, AWS said two of its UAE facilities were "directly struck" by drones. A strike near a Bahrain facility also caused physical impacts. Fires set off sprinklers, which damaged equipment. To understand the damage, you need one term. An availability zone is a separate group of data centres within a region. Clouds spread copies across zones, so losing one should not lose your data. In September 2026, AWS said it could not restore data held only in one UAE zone. In Bahrain, AWS said the damage exceeded what its services spread across several zones are designed to withstand. So what does all this mean if you run a business here? Local cloud regions bring two promises.
```

## 07-voice (voice, 2191 chars)

```
Microsoft describes them as "local data residency," meaning your data stays in the country, and "low-latency access." <break time="0.8s"/> Its Saudi Arabia East region has three availability zones. And Knight Frank says Abu Dhabi's Digital Strategy 2025 to 2027 mandates sovereign cloud, meaning cloud services kept under national control. The growth story continues. In its mid-2026 report, JLL put Middle East live capacity at 1.6 gigawatts. It counted 2.6 gigawatts in development and 13.8 gigawatts planned. JLL still points to a quadrupling by 2030. It says conflict "stalled major completions," but schemes are "deferred rather than dropped." <break time="0.8s"/> There is a tension here. Residency rules ask you to keep data in the country. After the strikes, AWS advised customers to back up data and consider moving workloads to other regions. Every regulated business has to square those two. This next part is my personal view, and nothing in it is investment advice. I've worked in this region's technology business for most of my career, and I'm proud to see the Gulf become a place where serious AI computing gets built. Here is what I take from 2026. "In the country" is not the same as "in a safe place." A local cloud region is the starting line, not the finish line. If your systems live in one zone, that zone is a single point of failure. Spreading critical systems across zones and regions costs money. In my experience, it costs far less than rebuilding customers' trust. So the question for every board is simple: if one building goes dark, does your business keep running? Three things to remember. One: AI data centres are measured in power. A hyperscale AI site can use as much electricity as 100,000 homes, the IEA says. Two: the Gulf's plans are enormous. They include a 5-gigawatt campus in the UAE. In Saudi Arabia, HUMAIN's May 2025 target reached 6.6 gigawatts by 2034. Several key launch dates were still unconfirmed when this was researched. Three: heat, water and resilience are part of the bill. The 2026 strikes showed that data kept in a single zone can be lost. Next in our AI in the Gulf series: AI rules in the Gulf, and what businesses need to know.
```

## 08-face (face, 142 chars)

```
If this helped, give the video a like, then subscribe and tell me in the comments: if one building went dark, would your systems keep running?
```
