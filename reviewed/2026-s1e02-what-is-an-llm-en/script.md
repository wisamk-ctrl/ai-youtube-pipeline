[On-Screen Text: "Essentially autocomplete" (Google)]

[Face]
Gemini, Claude, GPT: Google calls these systems "essentially autocomplete". [Pause]
[Visual: number 15x | Up to 15 times more tokens for the same text]
So why can the same text cost up to 15 times more in one language?
[Visual: list What you'll learn | Tokens | Parameters | Model size]
By the end, you'll know what tokens, parameters and model size really mean.

[Pause]

[Face]
Hi everyone, welcome to AI This Week. I'm Wissam Kishek.
[Visual: stock Middle East at night seen from orbit, dawn limb]
I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Visual: title The series: AI Explained]
This episode is part of the series AI Explained: episodes on the ideas behind AI, in plain language.
[Visual: list The series so far | The chips: GPU, CPU, TPU and NPU | Today: What an LLM is]
We've already covered the chips. Today: what a large language model is.
[Visual: stock trainees at laptops from behind, glowing agent graph above desks]
Links to the earlier episodes are in the description below, one by one, along with a link to our weekly AI news episodes.

[Pause]

[Section: What a language model actually learns]

[Visual: title Part 1 of 6: What a language model actually learns]
Part one: what a language model actually learns.

[Visual: title A system that predicts the next piece of text]
Google describes a large language model, or LLM, as a system that predicts the next piece of text. Sometimes that is one word. Sometimes it is many paragraphs.

[Visual: stock neural network animation, glowing nodes]
Google calls these models "essentially autocomplete mechanisms" that can predict thousands of tokens, the small pieces of text a model works in.
[Visual: title A score for every possible next piece]
At each step, the model produces probabilities: a score for every possible next piece. [Pause]
[Visual: stock text cursor blinking on a dark screen]
One piece is chosen and added to the text. Then the model predicts again, from everything written so far.
[Visual: title Built piece by piece]
So a long answer is not fetched in one go. It is built, piece by piece.

[On-Screen Text: LLM = large language model]

[Visual: stock endless archive hall, cyan pulses run toward gold]
How does it learn? Google says it reads an enormous amount of text. Some pieces are hidden, and the model tries to guess them. [Pause]
[Visual: title Every wrong guess nudges the internal settings]
Every wrong guess nudges its internal settings. Slowly, it picks up the patterns and structures of language.
[Visual: stock smartphone keyboard typing close-up]
Think of the autocomplete on your phone, scaled up enormously.

[Visual: stock abstract glowing particles network, slow motion]
Those internal settings are called parameters, and we'll come back to them shortly. What the model keeps from training is the adjusted settings: the patterns. It does not keep a searchable copy of everything it read.

[Pause]
[Visual: title Not a database, not a search engine]
That clears up a common misconception. An LLM is not a database or a search engine.
[Visual: stock artificial intelligence digital brain animation]
When it answers, it predicts what a good answer looks like, based on the patterns it learned.

[Pause]
[Visual: title Instruction tuning: learning to follow instructions]
Then comes an optional step called instruction tuning: extra training that teaches the model to follow instructions. It turns a text predictor into something that behaves like an assistant.

[Visual: source 32b9d4c781]
The design behind these models is called the Transformer, proposed in a 2017 research paper and built on something called "attention".

[On-Screen Text: The Transformer (2017): "based solely on attention mechanisms"]

[Pause]
[Visual: stock interconnected nodes network animation, blue]
Attention means the model weighs every other word to understand each one.
[Visual: title "The animal didn't cross the street because it was too tired."]
Google's example is this sentence: "The animal didn't cross the street because it was too tired." The model works out that "it" means the animal.
[Visual: title Change "tired" to "wide": "it" is the street]
[Pause] Change "tired" to "wide", and "it" should mean the street.

[Visual: title Each word, read in the light of every other word]
That's the whole idea of attention: each word is read in the light of every other word.
[Visual: stock thick open law book on a walnut lectern, lattice sunlight across pages]
It's how the model keeps track of who did what, across a long sentence or a long document.

[Visual: stock circuit board macro, parallel traces]
Why did the Transformer take over? Its authors said it was more parallelizable, and needed significantly less time to train.
[Visual: stock macro of AI accelerator die, memory stacks, gold capacitors]
Parallel means many calculations at once, which is exactly what GPUs, the chips that most AI runs on, are built for. [Pause]
[Visual: number 3.5 days | Translation model training time on eight GPUs]
Their English-to-French translation model trained in three and a half days, on eight GPUs.

[Visual: stock low glide down desert highway into a shimmering mirage]
Now the catch. A predictor is built to sound plausible, not to be right. [Pause]
[Visual: list Three problems | Hallucinations | Heavy compute and power | Bias]
Google lists the problems plainly. LLMs hallucinate, meaning they confidently state things that are false.
[Visual: stock cold aisle between server racks, cyan and magenta LED strips, haze]
They consume enormous computing power and electricity. And they can show bias.

[Pause]
[Visual: source 89cd3126ce]
Trendyol, a Turkish e-commerce company, says so on its own model's card. The model is "primarily designed to predict the next token" and may produce inaccurate information.

[Visual: stock empty marble bank hall at night, one terminal glowing]
What does this mean for a business? Picture a made-up bank in Riyadh using an assistant to draft replies to customer emails. Every draft is a prediction of what a good reply looks like. [Pause]
[Visual: stock CMM probe checks a row of machined parts; one stopped]
Most drafts may read well. But the model itself does not check them against the bank's records, so a person or a system still has to.

[Section: Tokens, the unit you pay for]

[Visual: title Part 2 of 6: Tokens, the unit you pay for]
Part two: tokens, the unit every AI bill is counted in.

[Visual: source b776422e51]
A token is the small chunk of text a model reads and writes.
[Visual: list A token can be | A single character | Part of a word | A whole word | Punctuation]
OpenAI, the company behind the GPT models, says a token can be a single character, part of a word, a whole word, or punctuation.

[Visual: list Two terms | Vocabulary | Tokenization]
Google adds two terms. The full set of tokens a model knows is its vocabulary. Splitting text into tokens is called tokenization. [Pause]
[Visual: title Short word: one token. Long word: several]
A short, common word may be a single token. A long word is broken into several.

[On-Screen Text: 1 token ≈ 4 characters ≈ ¾ of an English word]

[Visual: stock digital data flow, glowing particles]
[Pause] OpenAI and Google share a rule of thumb. One token is about four characters, roughly three-quarters of a word in English. Both say it varies by model and language.
[Visual: title Images become tokens too]
Images count too: Google says pictures are also turned into tokens.

[Visual: stock streams of light through fibre optic cables]
[Pause] The two companies differ slightly at the edges. OpenAI says 100 tokens is about 75 English words. Google says 60 to 80. That's normal: each model splits text in its own way.

[On-Screen Text: 100 tokens ≈ 75 words (OpenAI) · 60-80 words (Google)]

[Visual: source a7f688fa54]
[Pause] And language matters a great deal. A paper at NeurIPS 2023, a major AI research conference, tested the same text in many languages.
[Visual: number 15x | Largest token-count gap between languages]
The token counts differed by up to 15 times in some cases. [Pause]
[Visual: title More expensive and slower for some languages]
The authors say this makes commercial AI more expensive and slower for some language communities. Less of their text fits into the model at once.

[Pause]
[Visual: source a1b4ecba8d]
Model builders say much the same about their own training.
[Visual: number Over 5% | Non-English share of Llama 3 training data]
Meta says over 5 per cent of the training data for its Llama 3 model was non-English.
[Visual: title Not the same performance as in English]
It said it did not expect the same performance in those languages as in English.

[Visual: stock blue-hour Gulf office, blue task tiles leave screen, gold arrives]
Here's what that means in practice. Picture a made-up government call centre in the Gulf, answering in Arabic and English. [Pause]
[Visual: title Same service, a different bill by language]
If Arabic text becomes more tokens on a given model, each Arabic conversation costs more, runs slower and fills the model's memory sooner. Same service, a different bill by language.

[Visual: title Is your language expensive?]
So is your language one of the expensive ones? [Pause] That 15-times figure is the widest gap across many languages, not an Arabic number.
[Visual: title Test your own documents]
The honest answer is to test your own documents.

[Visual: title Adapting the tokenizer]
That is also why builders adapt tokenizers, the tools that split text into tokens.
[Visual: source e7ea415ea1]
Türkiye's Turkcell built a Turkish model on top of an open model called Mistral Seven-B.
[Visual: title Tokenizer "specifically extended for Turkish"]
According to its public fact sheet, the model card, its tokenizer was "specifically extended for Turkish".

[Visual: number 5 billion | Turkish tokens used to train Turkcell's model]
Turkcell says it then trained the model on 5 billion Turkish tokens.

[Pause]
[Visual: title Llama 3: a bigger vocabulary]
Meta made a similar choice for Llama 3.
[Visual: number 128,000 | Tokens in Llama 3's vocabulary]
It says the model's tokenizer has a vocabulary of 128,000 tokens, which "encodes language much more efficiently". A bigger vocabulary lets more whole words have their own token. [Pause]
[Visual: title Fewer tokens, smaller bill]
Fewer tokens for the same text means a smaller bill, and more room in the model's memory.

[Pause]
[Visual: title Different models, different counts]
Different models can also count the same text differently.
[Visual: number 30% | more tokens for the same text, newer tokenizer (Anthropic)]
Anthropic, the maker of the Claude models, says its newer tokenizer produces about 30 per cent more tokens for the same text.

[On-Screen Text: Same text, different models: ~30% more tokens (Anthropic)]

[Visual: title Count your own tokens first]
So a price per token only means something once you know how many tokens your own documents become.

[Section: Parameters, and why bigger isn't better]

[Visual: title Part 3 of 6: Parameters, and why bigger isn't better]
Part three: parameters, and why bigger isn't better.
Parameters are the number every vendor pitch leads with.

[Visual: source cd48384a97]
AGBI, a Gulf business news outlet, defines parameters as "learnable variables" that a model adjusts during training.
[Visual: stock network nodes lighting up one by one, animation]
Picture billions of tiny dials, each one turned a little by every wrong guess.

[Pause]
[Visual: source 449543a475]
In 2020, OpenAI's GPT-3 had 175 billion parameters. Its authors said that was 10 times more than any previous model of its kind.

[On-Screen Text: GPT-3 (2020): 175 billion parameters]

[Pause]
[Visual: stock small edge box, 2U server and big GPU chassis on bench]
Google says Transformers can now contain hundreds of billions, or even trillions, of parameters. It says research shows that models with more parameters consistently beat those with fewer.

[Visual: title Size is only half the story]
But size is only half the story. [Pause]
[Visual: source ac31afbbba]
In 2022, researchers trained over 400 models. They found the big models of the time were "significantly undertrained".
[Visual: title Double the size, double the data]
Their rule was simple: when you double the model's size, double its training data too.

[Pause]
[Visual: number 70 billion | Chinchilla's parameters]
Their model, Chinchilla, had 70 billion parameters and four times more data. It beat GPT-3, and it was cheaper to run.

[On-Screen Text: Chinchilla 70B beat GPT-3 175B (2022)]

[Visual: number 530 billion | Parameters in Megatron-Turing]
The paper says Chinchilla also beat far bigger models of the time, including Megatron-Turing, at 530 billion parameters. Size alone had stopped being the measure.

[Pause]
[Visual: title Llama 3 (April 2024): 8B and 70B]
Then the thinking moved again. In April 2024, Meta released Llama 3, in sizes of 8 and 70 billion parameters. [Pause]
[Visual: stock rows of servers with blinking lights, close up]
Meta says the Chinchilla rule pointed to about 200 billion training tokens for its small model. Instead, it trained on over 15 trillion, and the model kept improving.

[On-Screen Text: Llama 3 8B: ~200B tokens suggested, 15T+ used (Meta, 2024)]

[Visual: stock giant amber training pod beside cyan request-lit inference cabinets]
Why train a small model far longer than the rule says? Because training is paid once, while a smaller model is cheaper every time it runs.

[Pause]
[Visual: stock museum relief model of Arabian Peninsula, Gulf capitals linked by light]
Our region has been building its own models too.
[Visual: source 7e2676bf7a]
For Arabic, a 2023 research paper introduced Jais, an Arabic-centric open model with 13 billion parameters.
[Visual: list Jais training data | Arabic text | English text | Code]
It was trained on a mix of Arabic and English text, plus code. [Pause]
[Visual: stock sealed steel vault cabinet beside a lit glass server cabinet]
Its authors say it beat existing open Arabic and multilingual models in Arabic, by a sizable margin.

[Visual: source 1051d1aa31]
In the Gulf, the headline number came from Saudi Aramco. It launched METABRAIN at the LEAP technology event in Riyadh, in March 2024. [Pause]
[Visual: number 250 billion | METABRAIN's parameters at launch]
At launch, Gulf News and AGBI reported 250 billion parameters, trained on 7 trillion data points from the company's history.

[Visual: title The shift to small models]
Then the momentum shifted toward small models. [Pause]
[Visual: source 6e73d544ef]
Abu Dhabi's Technology Innovation Institute, or TII, released Falcon 3 in December 2024.
[Visual: number 10 billion | Parameters in the largest Falcon 3]
The largest size has 10 billion parameters, and TII says they run on laptops and a single graphics chip.

[Visual: title Quantization: less detail per number]
TII also offers quantized versions. That means the same model with each number stored in less detail, so it needs less memory and computing.
[Visual: source f1e497dd9c]
Google does the same with its Gemma models. [Pause]
[Visual: stock CPU, GPU, TPU and phone NPU chips on lab bench]
It's a trick that helps AI run on a laptop's NPU, the chip that takes the core AI maths at low power.

[Pause]
[Visual: number 3.8 billion | Parameters in phi-3-mini]
Small can go very small. In 2024, a research team described phi-3-mini, a model of 3.8 billion parameters.
[Visual: source 1f8ab35b56]
They say it rivals GPT-3.5 on academic tests, "despite being small enough to be deployed on a phone". That's their own claim, from their own tests.

[Pause]
[Visual: number 400 million | Parameters in InkubaLM]
In Africa, the AI company Lelapa AI built InkubaLM, with just 400 million parameters.
[Visual: list InkubaLM languages | isiZulu | Yoruba | Hausa | Swahili | isiXhosa]
It covers isiZulu, Yoruba, Hausa, Swahili and isiXhosa, and runs on laptops.
[Visual: title Beat Llama 3 on one test, not another]
Lelapa says it beat a Llama 3 model on one African-language reasoning test, while larger models did better on another.

[Pause]
[Visual: stock data compression animation, blocks shrinking]
In 2025, Lelapa ran a public challenge with its partner Zindi to shrink the model further.
[Visual: number Over 490 | people from 61 countries took part]
It says over 490 people from 61 countries took part.
[Visual: number 75% | smaller, performance kept (Lelapa AI)]
[Pause] The model shrank by up to 75 per cent while keeping its performance, Lelapa says.

[On-Screen Text: InkubaLM: up to 75% smaller (Lelapa AI, 2025)]

[Visual: list Small models suit | Basic phones | Patchy connections | Limited cloud access]
Lelapa's reason is practical. It argues small models suit places where phones are basic, connections are patchy and cloud access is limited.
[Visual: list Who small models serve | Farmers | Students | Call centres | Clinics]
It names farmers, students on budget smartphones, call centres and clinics.

[Visual: title Mixture-of-Experts]
One technique makes big models leaner. It's called Mixture-of-Experts: the model is split into specialist parts, and each token wakes only a few. [Pause]
[Visual: source d7650744d5]
DeepSeek-V3, a model from the AI company DeepSeek, has 671 billion parameters in total. But only 37 billion are used for each token, its authors say.

[On-Screen Text: DeepSeek-V3: 671B total, 37B active per token]

[Visual: stock network with only a few nodes lit, animation]
So DeepSeek-V3 holds a lot of learned knowledge, but uses only a slice of it for each token. Its total size and its running cost are no longer the same number.

[Pause]
[Visual: title One specification among several]
So how should a business read a parameter count? As one specification among several.
[Visual: stock empty Gulf council chamber, mashrabiya sunlight, glowing display wall]
Picture a made-up ministry choosing a model to answer staff questions about internal policy. [Pause]
[Visual: list What to ask | Performance on the task | Arabic and English | Where it can run]
The questions that matter are how the model performs on that task, in Arabic and English, and where it can run.
[Visual: stock single server rack in a small server room, blue light]
A smaller model that runs on the ministry's own servers may answer them better than a giant.

[Section: The context window, the model's radar]

[Visual: title Part 4 of 6: The context window, the model's radar]
Part four: the context window, the model's radar.
Parameters are what a model knows. The context window is what it can see while answering.

[Visual: source 3727624b41]
Anthropic defines the context window as everything the model can refer to while answering, including its own reply. It calls it a "working memory", separate from training.

[Visual: title In the window is not learned]
That last part matters. What sits in the window is not learned.
[Visual: stock hands typing on a laptop keyboard]
When you paste your company's policy into a chat, the model can use it for that answer. It does not permanently learn it.
[Visual: title Teaching a model your data: a different job]
[Pause] Teaching a model your own data is a different job.

[Pause]
[Visual: title Parameters: years of training]
Picture a seasoned air-traffic controller. Years of training built their instincts. Those are the parameters, fixed before the shift starts. [Pause]
[Visual: title Context window: the radar screen]
The radar screen shows only the flights in range right now. That is the context window.

[Visual: list What fills the window | Instructions | Conversation | Documents and images | The model's answer]
Everything you send lands on that screen. Your instructions, the conversation, attached documents and images all count. So does the model's own answer.

[Visual: title System prompt: the standing instructions]
Anthropic's list also includes the system prompt: the standing instructions a company gives its assistant before any customer speaks.
[Visual: stock data pipeline animation, glowing connected nodes]
And it includes the results of any tools the model uses, such as a search.

[On-Screen Text: Context windows, as of late 2026: 32K · 128K · 1M tokens]

[Pause]
[Visual: stock stack of digital documents flowing into a glowing core]
As of late 2026, Trendyol's model holds about 32,000 tokens. Google's Gemma 3 holds 128,000. Several Claude models hold one million.

Anthropic says a larger window handles longer prompts. [Pause]
[Visual: number 128,000 | Most tokens one request can write]
It also caps what comes out: as of late 2026, one request to its million-token models can write up to 128,000 tokens.

[Visual: title Match the window to the job]
For a Turkish retailer summarising product reviews, a smaller window may be enough.
[Visual: stock tabbed contract under lamp, vendor laptop, Gulf boardroom night]
A Gulf bank reading long contracts may need far more room on the screen.

[Pause]
[Visual: title Bigger isn't automatically better]
Bigger is not automatically better. Put too many blips on the screen, and even a great controller misses one.
[Visual: title Context rot]
Anthropic says accuracy and recall degrade as the token count grows. It calls this "context rot".

[Visual: stock robot shuttle pulls glowing gold bin from storage aisle]
In practice, that means choosing what goes on the screen: the few pages that matter, not the whole manual.
[Visual: stock receipt printer beside server rack feeding blank paper onto a floor pile]
That is more likely to be accurate, and it costs less, because every token in the window is billed.

[Section: How per-token pricing works]

[Visual: title Part 5 of 6: How per-token pricing works]
Part five: how per-token pricing works.
So how is the bill actually built?

[Visual: list Two kinds of tokens | Input: what you send | Output: what comes back]
Google says the cost of a call depends partly on input and output tokens. Input is what you send. Output is what the model writes back. [Pause]
[Visual: title Priced per million tokens]
Vendors price them separately, per million tokens, and output costs more.

[Visual: title One bill, built in words]
Let's build one bill in words. A customer asks a bank's assistant a question. [Pause]
[Visual: list What the input holds | Standing instructions | Conversation so far | Attached documents | The question]
The input is the company's standing instructions, the conversation so far, any documents attached, and the question itself.
[Visual: stock switch room energy meters spinning, copper busbars, cyan server-hall door]
The output is the answer. Each part is counted in tokens and multiplied by its price. Add that up across every customer, every day, and you have the monthly bill.

[On-Screen Text: Per million tokens, as of November 2026. Claude Haiku 4.5: $1 in / $5 out · Claude Opus 4.1: $15 in / $75 out]

[Visual: source e4164609c7]
Take one vendor's published list, Anthropic's, as of November 2026.
[Visual: number $1 in, $5 out | Haiku, per million tokens]
[Pause] Its small Haiku model costs one dollar per million input tokens, and five for output.
[Visual: number $15 in, $75 out | Opus 4.1, per million tokens]
Its older Opus 4.1 model costs 15 dollars in, and 75 out.

[Pause]
[Visual: source 8d1e66fbaa]
OpenAI's list, as of the same month, shows an even wider gap.
[Visual: number 80x | Input price, most capable vs most efficient model]
Its most capable model costs 80 times more per input token than its most efficient one.

[Visual: title Right model for the job]
OpenAI describes that cheapest model as built for focused, high-volume tasks.
[Visual: list Match model to task | Small model: routine work | Large model: hard problems]
So matching the model to the job is one lever on the bill. A small model takes routine work, and a large one takes hard problems.

[Pause]
[Visual: title Hidden costs: thinking tokens]
Some costs hide. Models that "reason" produce thinking tokens you never see, and OpenAI and Google bill them as output.
[Visual: title Thinking tokens: the model's working-out]
Thinking tokens are the model's working-out: steps it writes for itself before the final answer, a bit like a student's rough notes. [Pause]
[Visual: title Unseen, but billed]
You don't see the notes, but you pay for every token in them. So a short answer from a reasoning model can cost more than it looks.

[Pause]
[Visual: list Two ways to cut costs | Reuse long instructions | Batch non-urgent work]
Some costs shrink. Reusing long instructions and sending non-urgent work in batches both cut the bill.

[Visual: title Prompt caching]
Anthropic calls the first one prompt caching. As of late 2026, reading cached instructions back costs a tenth of its normal input price on most of its models. [Pause]
[Visual: title Batch: many jobs, slower reply]
Google says its Batch API, for work that can wait, gives a 50 per cent cost reduction. Batch means sending many jobs together and accepting a slower reply.

[On-Screen Text: Cached input: 0.1x price (Anthropic) · Batch: 50% off (Google), late 2026]

[Visual: title Prices move often]
And prices move. Vendors change them often: one Google list price doubled on 1 December 2026.

[Visual: number 1.1x | Price multiplier for US-only models]
Even location can change the price. As of late 2026, Anthropic applies a 1.1 times multiplier when its newer models run only in the US.
[Visual: stock digital world network map animation]
So where a model runs is a cost question too.

[Pause]
[Visual: stock Drone over a Gulf corniche at blue hour]
That brings us to the region.
[Visual: title Inference: running a model]
Running a model to get answers is called inference.
[Visual: title Emirates NBD + OpenAI: 19 October 2026]
On 19 October 2026, the bank Emirates NBD and OpenAI made an announcement. [Pause]
[Visual: stock concrete vault blast door opens onto caged server racks]
The bank says it will be the first in the Middle East and North Africa to run GPT models on inference infrastructure inside the UAE.

[On-Screen Text: Emirates NBD: OpenAI GPT models on in-country inference in the UAE (Oct 2026)]

[Visual: list Planned uses | Customer service | Risk and compliance | Workflow automation | Staff productivity]
The bank plans to use them for customer service, risk and compliance, workflow automation and staff productivity.
[Visual: list Why in-country | Data residency | Privacy | Operational resilience]
It says running inside the UAE supports data residency, privacy and operational resilience.
Data residency means keeping data inside a chosen region.

[Visual: list A CIO's three questions | Which size? | Where does it run? | Cost per million tokens?]
So the questions a CIO asks have changed. Which size? Where does it run? And what does it cost per million tokens?

[On-Screen Text: Wissam's view]

[Visual: title My view, not investment advice]
This next part is my personal view, and nothing here is investment advice. [Pause]
[Visual: list Built in our region | Falcon from Abu Dhabi | Turkcell and Trendyol | InkubaLM for Africa]
Falcon from Abu Dhabi. Turkish models from Turkcell and Trendyol. InkubaLM for African languages. [Pause]
[Visual: title Builders thinking about their own languages and costs]
I'm proud of that list, because it shows builders here thinking about their own languages and their own costs. [Pause]
[Visual: title Count your own documents' tokens]
In my view, the token count of your own documents tells you more than any price list.
[Visual: list One page, three languages | Arabic | Turkish | English]
A useful test is simple: the same page in Arabic, Turkish and English, through each model you're considering. [Pause]
[Visual: stock aerial desert AI data-centre campus at golden hour, pylons, solar]
And where the model runs is now part of the conversation. [Pause]
[Visual: stock engineers and sales team at a long table, laptops, wall screen of node diagrams, dusk]
So my question for you: has anyone in your team counted how many tokens your own documents become?

[Section: The bottom line]

[Visual: title Part 6 of 6: The bottom line]
And the last part: the bottom line.

[Visual: list Three takeaways | Predicts the next token | Tokens: the unit you pay | Parameters are a specification]
Three things to remember.

One: a language model predicts the next token. It can sound right and still be wrong.

[Pause]
[Visual: title Two: tokens are the unit you pay for]
Two: tokens are the unit you pay for.
[Visual: stock streaming data lines animation, parallel lanes]
The same text becomes different token counts on different models and in different languages.
[Visual: title Know your own token count]
So know your own token count before you compare prices.

[Pause]
[Visual: title Parameters are a spec, not a score]
Three: parameters are a specification, not a score. Smaller, well-trained models can beat giants. And the context window is working memory, and filling it has a cost.

[Pause 2s]

[Face]
This episode is part of our series, AI Explained. You'll find the whole series on the channel.
If this helped, please like the video, then subscribe and tell me in the comments what you want explained next.
