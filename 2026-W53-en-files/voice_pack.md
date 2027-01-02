# Voice-first pack · 2026-W53-en

16 chunks · about 16.5 min of speech, 63 s of face · ≈ 75 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-W53-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 315 chars)

```
G42, a company in the UAE, has US approval to receive advanced AI chips. That approval ends on its own on April 6, unless Washington renews it. The tools your work depends on: who controls them, and who can see your data? <break time="0.8s"/> Also today: code stolen from Gemini, and a test nobody told users about.
```

## 02-face (face, 144 chars)

```
Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.
```

## 03-voice (voice, 2371 chars)

```
<break time="2.0s"/> Our first story: the US has allowed two companies in the UAE to receive advanced chips, but only until a set date. The US has rules for selling its advanced chips abroad. They're set by a government office called the Bureau of Industry and Security, or BIS. Two UAE companies are on the office's approved list: G42, and its cloud company, Core42. There's a small note in the rule. If the bureau doesn't announce anything new, its approval for the two companies simply runs out. In other words, if Washington says nothing, it ends. So, what does this mean for us? Think of it like a residence permit with an expiry date. If it isn't renewed, it ends. And here, the renewal is in Washington's hands. But the rule doesn't say what happens to chips that have already arrived, and it doesn't close off the other ways to get a license. So nobody can say today that any service is going to stop. The people this date matters to most are those running on cloud from these two companies, or planning to. If you just use AI tools at work, nothing changes for you today. And here's the important question for the cloud company you deal with: if the new chips are delayed, what happens to our service? And what does the contract say? In my opinion, a date like April 6 is more useful than it is scary. Because it gets companies to ask now what usually gets asked after the problem: if the service stops, what do we do tomorrow morning? <break time="2.0s"/> Our second story: new AI rules at the Dubai International Financial Centre, the DIFC. If a company in the center has a system that infers things about people from their data, meaning it works them out by itself, that system will need an audit and a certificate. The update came out on December 22, and it changes the center's data protection rules. Our Thursday episode didn't mention it, so this story is a follow-up. And companies have until January 1, 2028. So, what does it mean when a system "infers"? Say you applied for a loan and filled in your details. Nowhere did you write that you're a risky customer. The system came up with that about you, all by itself. And that can affect the decision. That's why the new rules are stricter on this kind of system. The rules also make clear who's responsible for what: whoever built the system, the company that decided to use it, and whoever operates it.
```

## 04-voice (voice, 2351 chars)

```
So if you bought a ready-made system, it's not enough to say: go ask the people who sold it to me. And the impact can reach beyond Dubai. If your company is in Amman or Riyadh and it sells a system to a customer in the center, they may ask you how your system works. But these are the center's own rules, not a law for the whole UAE. And so far, no penalties have been announced, according to the website Middle East AI News. In my opinion, if software decides something that affects your life, like a loan, you have a right to know why. "The system said so" isn't an answer. Software doesn't get held accountable. The one who's accountable is whoever chose to use it. <break time="2.0s"/> Our third story: code from two Gemini models has been stolen. Google confirmed that an attacker copied code from two of its models. Both are in public use today. This happened on December 24 and 25, so over the Christmas holiday. The attacker didn't come in through the main door. They got into a test environment, a separate place where the models get tried out. And they used a security hole linked to an employee's account. Google says it has shut off the attacker's access, and that there's no evidence they reached customer or user data, or changed anything in the models. That's Google's own account, and the investigation is still going on. So, why does a story like this matter to a company in our region? Because the same thing could happen to any company that makes software: it protects the main system well, and forgets the copy it uses for testing. It's like someone who puts the best lock on the front door, and leaves the kitchen door open. And if your company uses Gemini, Google says its services are running normally. But there's an important question for any company: who can get into our test environment? And do they still need to? In my opinion, the lesson here isn't that Google was robbed. The lesson is that the theft came through a side door. We all look after the big door, because everyone can see it. And we forget the small one, because everyone thinks somebody else is watching it. <break time="2.0s"/> Our fourth story: Saudi Arabia wants its government bodies to think of AI first. The Saudi Data and AI Authority, SDAIA, has issued a policy called "AI First", together with the Digital Government Authority. The idea is simple.
```

## 05-voice (voice, 2346 chars)

```
When a government body wants to create a new service, the first question it asks is: can AI solve this? But there are three conditions: it has to be suitable, it has to be doable, and it has to have a benefit we can measure. So it's not "use it everywhere". And no targets, deadlines or budgets have been announced yet. So, what changes for someone who sells to the Saudi government? A good pitch isn't enough on its own. They may ask you: why is your solution better than the other ones, the ones with no AI in them? They may also ask where the data is and who controls it, because data sovereignty, meaning keeping control over your own data, is one of the policy's five principles. And for ordinary people, the stated goal is better service. The question we want to keep following is: how will they protect people's data? <break time="2.0s"/> Our fifth story: the UAE is asking its sensitive sectors to raise their readiness. On December 25, the Cybersecurity Council asked the energy, finance, health and transport sectors to raise their alert level. And it asked everyone, government and companies, to report any attack or attempted attack without delay. During the Formula 1 race days in Abu Dhabi, attempts reached up to 250,000 a day, according to The National. Those are attempts. That's someone knocking on the door, not someone who got in. So, what does this mean for someone working at an ordinary company? It means being ready isn't only about attacks from outside. It's also about what's inside the company. The AI tool the company brought in to save time might open files it isn't supposed to see. Salaries, for example, or customer contracts. So the question is: which files can our tools open today, and who approved it? <break time="2.0s"/> Our sixth story: a dispute between Anthropic, the company that makes the chat assistant Claude, and SpaceX. The New York Times says engineers at SpaceX secretly used Claude to train Grok, the rival assistant their own company makes. And according to the report, when Anthropic found out, it cut off their access. The report is based on people who weren't named. Elon Musk, the owner of SpaceX, has a different version. He says he's the one who stopped the use of Claude, because of a dispute over data, and that the dispute was settled in a few days. So, why do we care who cut off whom?
```

## 06-voice (voice, 1945 chars)

```
We care because in both versions, there are people who lost the tool they work with. And if your company's work runs on one model, from one company, the same thing could happen to you. It's like running all your work on one email account, and suddenly you're locked out. So what's the backup? In my opinion, it doesn't matter who's right in this dispute. What matters is that two companies disagreed, and the one who lost the tool was the employee who works with it. And that can happen at any company. <break time="2.0s"/> Our seventh story, and we're still with Claude: a test nobody told users about. Anthropic was trying something out inside the Claude app on computers, to catch fraudsters. It was collecting information about some people's devices. Independent researchers discovered it, and the company stopped it. The company says it ran on less than 10% of individual accounts, free and paid. And not on company accounts. It also says the test didn't read conversations or files, and that it's deleting what was collected. But it admitted the test was broader than it needed to be. And the news site Axios looked inside the app, and found no way for the user to say no. So, what does this have to do with our companies? An employee with their personal account open on a work computer could have been part of this test, without the company knowing. So it makes a difference which account the employee is working on. Then something else came out, separate from the test. Anthropic admitted that it had been sending chat titles, by mistake, to an outside company that helps it catch fraud. In a few cases, it sent the user's location too. That went on for more than two years, on every type of plan. So here, the type of account made no difference. The company says the chats themselves weren't sent, and that it's working on getting the data deleted. But a title on its own can say a lot. Imagine one like: "Sales director's resignation".
```

## 07-face (face, 156 chars)

```
What comes next is my personal opinion, not news. In my opinion, the company that makes the tool is the one that should tell you what it collects about you.
```

## 08-voice (voice, 269 chars)

```
It shouldn't take an outside researcher to discover it. And I understand the other side. If they explain every detail, the fraudster learns how to get around it. That's true. But there's a difference between hiding how you check, and hiding that you're checking at all.
```

## 09-face (face, 155 chars)

```
Anthropic stopped the test and admitted it was broader than necessary, and that counts in its favor. But trust gets built before the problem, not after it.
```

## 10-voice (voice, 2349 chars)

```
That's why any company in our region that's about to sign with a provider has the right to ask: what does your software collect, and who tells us if that changes? And now the radar: one story from Riyadh, and one from Washington. In Riyadh, the Communications, Space and Technology Commission, CST, measured the speed of the most used AI services in the kingdom. According to its report, HUMAIN Chat, the Saudi chat assistant, was the fastest to answer: about half a second, on average. But the report measures speed, not whether the answer is correct. And in Washington, there's the chip law we talked about last week. US President Donald Trump wouldn't sign it, but he didn't block it either. So the law goes ahead without his signature. The law tightens the rules on exporting chips, and it requires tracking where each chip ends up. So even after a chip is sold, the US wants to know where it went. China has threatened to respond. And according to Reuters, it's considering tighter limits on exports of rare earths. Those are metals that factories need to make chips and devices. But China hasn't announced an official decision yet. <break time="2.0s"/> In our first story, we asked: if the service stops, what do we do tomorrow morning? Let's answer that. This isn't news, and it isn't a prediction. It's just a question: what if? For news and safety instructions, follow the official channels in your country. What if the electricity went out for a few days? Or the internet? Or the cloud stopped, meaning the faraway computers where your work is stored? Last September, AWS, Amazon's cloud company, said it couldn't restore data that was kept only in Bahrain, or only in one of its locations in the UAE. So for anyone who didn't have a copy somewhere else, even Amazon can't bring that data back. In my opinion, there are five steps any company can start on now. Step one, people: agree how you'll reach each other if WhatsApp is down, and print the phone numbers on paper. Step two, electricity: have a generator that can run the essentials, and agree now on who'll supply the fuel. And if you have solar power, ask whether it keeps working when the grid goes down. Step three, internet: have a second line, from a different provider, that doesn't follow the same route as the first. Step four, data: keep a second copy, far from the first.
```

## 11-voice (voice, 375 chars)

```
And if there's a law about where your data can be kept, ask your regulator before you move it. And step five, daily work: write down how you'd pay salaries and serve customers for two days without computers. Then try the backup for one hour, on a quiet day. The idea isn't to be afraid. It's like the fire extinguisher in the office: it's there, and we hope we never need it.
```

## 12-face (face, 123 chars)

```
Let's go back to our question from the start: the tools your work depends on, who controls them, and who can see your data?
```

## 13-voice (voice, 588 chars)

```
First point: the decision isn't always yours. Sometimes it's in the hands of a government, and sometimes it's in the hands of the company that sells you the service. And whoever has a backup sleeps better at night. Second point: big promises about AI aren't enough anymore. The DIFC wants a certificate for systems that infer things about people. And the Saudi government wants a benefit that can be measured. And the third point: your data might be seen by someone you never thought of. Through a tool that opens more files than it should, or software that collects and doesn't tell you.
```

## 14-face (face, 114 chars)

```
And the date we'll keep watching: April 6, 2027. That's the day the US approval for G42 ends, unless it's renewed.
```

## 15-voice (voice, 163 chars)

```
If you found this episode useful, give it a like, subscribe to the channel, and tell us in the comments: if your AI service stopped tomorrow, do you have a backup?
```

## 16-face (face, 196 chars)

```
Before we go: may God protect the UAE, the Gulf and Jordan from this terrible attack, and everyone living there. We pray that it ends soon. <break time="0.8s"/> Thanks for watching, and take care.
```
