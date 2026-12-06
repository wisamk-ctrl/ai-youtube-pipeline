[On-Screen Text: "Essentially autocomplete" (Google)]

Gemini, Claude, GPT: Google calls these systems "essentially autocomplete". [Pause] So why can the same text cost up to 15 times more in one language? By the end, you'll know what tokens, parameters and model size really mean.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: What a language model actually learns]

Google describes a large language model, or LLM, as a system that predicts the next piece of text. Sometimes that is one word. Sometimes it is many paragraphs.

Google calls these models "essentially autocomplete mechanisms" that can predict thousands of tokens, the small pieces of text a model works in. At each step, the model produces probabilities: a score for every possible next piece. [Pause] One piece is chosen and added to the text. Then the model predicts again, from everything written so far. So a long answer is not fetched in one go. It is built, piece by piece.

[On-Screen Text: LLM = large language model]

How does it learn? Google says it reads an enormous amount of text. Some pieces are hidden, and the model tries to guess them. [Pause] Every wrong guess nudges its internal settings. Slowly, it picks up the patterns and structures of language. Think of the autocomplete on your phone, scaled up enormously.

Those internal settings are called parameters, and we'll come back to them shortly. What the model keeps from training is the adjusted settings: the patterns. It does not keep a searchable copy of everything it read.

[Pause] That clears up a common misconception. An LLM is not a database or a search engine. When it answers, it predicts what a good answer looks like, based on the patterns it learned.

[Pause] Then comes an optional step called instruction tuning: extra training that teaches the model to follow instructions. It turns a text predictor into something that behaves like an assistant.

The design behind these models is called the Transformer, proposed in a 2017 research paper and built on something called "attention".

[On-Screen Text: The Transformer (2017): "based solely on attention mechanisms"]

[Pause] Attention means the model weighs every other word to understand each one. Google's example is this sentence: "The animal didn't cross the street because it was too tired." The model works out that "it" means the animal. [Pause] Change "tired" to "wide", and "it" should mean the street.

That's the whole idea of attention: each word is read in the light of every other word. It's how the model keeps track of who did what, across a long sentence or a long document.

Why did the Transformer take over? Its authors said it was more parallelizable, and needed significantly less time to train. Parallel means many calculations at once, which is exactly what the GPUs from our first episode are built for. [Pause] Their English-to-French translation model trained in three and a half days, on eight GPUs.

Now the catch. A predictor is built to sound plausible, not to be right. [Pause] Google lists the problems plainly. LLMs hallucinate, meaning they confidently state things that are false. They consume enormous computing power and electricity. And they can show bias.

[Pause] Trendyol, a Turkish e-commerce company, says so on its own model's card. The model is "primarily designed to predict the next token" and may produce inaccurate information.

What does this mean for a business? Picture a made-up bank in Riyadh using an assistant to draft replies to customer emails. Every draft is a prediction of what a good reply looks like. [Pause] Most drafts may read well. But the model itself does not check them against the bank's records, so a person or a system still has to. Our episode on hallucinations covers how companies guard against this.

[Section: Tokens, the unit you pay for]

Next: tokens, the unit every AI bill is counted in.

A token is the small chunk of text a model reads and writes. OpenAI, the company behind the GPT models, says a token can be a single character, part of a word, a whole word, or punctuation.

Google adds two terms. The full set of tokens a model knows is its vocabulary. Splitting text into tokens is called tokenization. [Pause] A short, common word may be a single token. A long word is broken into several.

[On-Screen Text: 1 token ≈ 4 characters ≈ ¾ of an English word]

[Pause] OpenAI and Google share a rule of thumb. One token is about four characters, roughly three-quarters of a word in English. Both say it varies by model and language. Images count too: Google says pictures are also turned into tokens.

[Pause] The two companies differ slightly at the edges. OpenAI says 100 tokens is about 75 English words. Google says 60 to 80. That's normal: each model splits text in its own way.

[On-Screen Text: 100 tokens ≈ 75 words (OpenAI) · 60-80 words (Google)]

[Pause] And language matters a great deal. A paper at NeurIPS 2023, a major AI research conference, tested the same text in many languages. The token counts differed by up to 15 times in some cases. [Pause] The authors say this makes commercial AI more expensive and slower for some language communities. Less of their text fits into the model at once.

[Pause] Model builders say much the same about their own training. Meta says over 5 per cent of the training data for its Llama 3 model was non-English. It said it did not expect the same performance in those languages as in English.

Here's what that means in practice. Picture a made-up government call centre in the Gulf, answering in Arabic and English. [Pause] If Arabic text becomes more tokens on a given model, each Arabic conversation costs more, runs slower and fills the model's memory sooner. Same service, a different bill by language.

So is your language one of the expensive ones? [Pause] That 15-times figure is the widest gap across many languages, not an Arabic number. The honest answer is to test your own documents. Our episode on Arabic AI models goes deeper.

That is also why builders adapt tokenizers, the tools that split text into tokens. Türkiye's Turkcell built a Turkish model on top of an open model called Mistral Seven-B. According to its public fact sheet, the model card, its tokenizer was "specifically extended for Turkish".

Turkcell says it then trained the model on 5 billion Turkish tokens.

[Pause] Meta made a similar choice for Llama 3. It says the model's tokenizer has a vocabulary of 128,000 tokens, which "encodes language much more efficiently". A bigger vocabulary lets more whole words have their own token. [Pause] Fewer tokens for the same text means a smaller bill, and more room in the model's memory.

[Pause] Different models can also count the same text differently. Anthropic, the maker of the Claude models, says its newer tokenizer produces about 30 per cent more tokens for the same text.

[On-Screen Text: Same text, different models: ~30% more tokens (Anthropic)]

So a price per token only means something once you know how many tokens your own documents become.

[Section: Parameters, and why bigger isn't better]

Now the number every vendor pitch leads with: parameters.

AGBI, a Gulf business news outlet, defines parameters as "learnable variables" that a model adjusts during training. Picture billions of tiny dials, each one turned a little by every wrong guess.

[Pause] In 2020, OpenAI's GPT-3 had 175 billion parameters. Its authors said that was 10 times more than any previous model of its kind.

[On-Screen Text: GPT-3 (2020): 175 billion parameters]

[Pause] Google says Transformers can now contain hundreds of billions, or even trillions, of parameters. It says research shows that models with more parameters consistently beat those with fewer.

But size is only half the story. [Pause] In 2022, researchers trained over 400 models. They found the big models of the time were "significantly undertrained". Their rule was simple: when you double the model's size, double its training data too.

[Pause] Their model, Chinchilla, had 70 billion parameters and four times more data. It beat GPT-3, and it was cheaper to run.

[On-Screen Text: Chinchilla 70B beat GPT-3 175B (2022)]

The paper says Chinchilla also beat far bigger models of the time, including Megatron-Turing, at 530 billion parameters. Size alone had stopped being the measure.

[Pause] Then the thinking moved again. In April 2024, Meta released Llama 3, in sizes of 8 and 70 billion parameters. [Pause] Meta says the Chinchilla rule pointed to about 200 billion training tokens for its small model. Instead, it trained on over 15 trillion, and the model kept improving.

[On-Screen Text: Llama 3 8B: ~200B tokens suggested, 15T+ used (Meta, 2024)]

Why train a small model far longer than the rule says? Because training is paid once, while a smaller model is cheaper every time it runs. Our next episode, on training versus inference, unpacks that trade.

[Pause] Our region has been building its own models too. For Arabic, a 2023 research paper introduced Jais, an Arabic-centric open model with 13 billion parameters. It was trained on a mix of Arabic and English text, plus code. [Pause] Its authors say it beat existing open Arabic and multilingual models in Arabic, by a sizable margin. Our AI in the Gulf series covers it in depth.

In the Gulf, the headline number came from Saudi Aramco. It launched METABRAIN at the LEAP technology event in Riyadh, in March 2024. [Pause] At launch, Gulf News and AGBI reported 250 billion parameters, trained on 7 trillion data points from the company's history.

Then the momentum shifted toward small models. [Pause] Abu Dhabi's Technology Innovation Institute, or TII, released Falcon 3 in December 2024. The largest size has 10 billion parameters, and TII says they run on laptops and a single graphics chip.

TII also offers quantized versions. That means the same model with each number stored in less detail, so it needs less memory and computing. Google does the same with its Gemma models. [Pause] It's the trick from our first episode that helps AI run on a laptop's NPU.

[Pause] Small can go very small. In 2024, a research team described phi-3-mini, a model of 3.8 billion parameters. They say it rivals GPT-3.5 on academic tests, "despite being small enough to be deployed on a phone". That's their own claim, from their own tests.

[Pause] In Africa, the AI company Lelapa AI built InkubaLM, with just 400 million parameters. It covers isiZulu, Yoruba, Hausa, Swahili and isiXhosa, and runs on laptops. Lelapa says it beat a Llama 3 model on one African-language reasoning test, while larger models did better on another.

[Pause] In 2025, Lelapa ran a public challenge with its partner Zindi to shrink the model further. It says over 490 people from 61 countries took part. [Pause] The model shrank by up to 75 per cent while keeping its performance, Lelapa says.

[On-Screen Text: InkubaLM: up to 75% smaller (Lelapa AI, 2025)]

Lelapa's reason is practical. It argues small models suit places where phones are basic, connections are patchy and cloud access is limited. It names farmers, students on budget smartphones, call centres and clinics.

One technique makes big models leaner. It's called Mixture-of-Experts: the model is split into specialist parts, and each token wakes only a few. [Pause] DeepSeek-V3, a model from the AI company DeepSeek, has 671 billion parameters in total. But only 37 billion are used for each token, its authors say.

[On-Screen Text: DeepSeek-V3: 671B total, 37B active per token]

So DeepSeek-V3 holds a lot of learned knowledge, but uses only a slice of it for each token. Its total size and its running cost are no longer the same number.

[Pause] So how should a business read a parameter count? As one specification among several. Picture a made-up ministry choosing a model to answer staff questions about internal policy. [Pause] The questions that matter are how the model performs on that task, in Arabic and English, and where it can run. A smaller model that runs on the ministry's own servers may answer them better than a giant.

[Section: The context window, the model's radar]

Parameters are what a model knows. The context window is what it can see while answering.

Anthropic defines the context window as everything the model can refer to while answering, including its own reply. It calls it a "working memory", separate from training.

That last part matters. What sits in the window is not learned. When you paste your company's policy into a chat, the model can use it for that answer. It does not permanently learn it. [Pause] Teaching a model your own data is a different job, and our episode on RAG and fine-tuning covers it.

[Pause] Picture a seasoned air-traffic controller. Years of training built their instincts. Those are the parameters, fixed before the shift starts. [Pause] The radar screen shows only the flights in range right now. That is the context window.

Everything you send lands on that screen. Your instructions, the conversation, attached documents and images all count. So does the model's own answer.

Anthropic's list also includes the system prompt: the standing instructions a company gives its assistant before any customer speaks. And it includes the results of any tools the model uses, such as a search.

[On-Screen Text: Context windows, as of late 2026: 32K · 128K · 1M tokens]

[Pause] As of late 2026, Trendyol's model holds about 32,000 tokens. Google's Gemma 3 holds 128,000. Several Claude models hold one million.

Anthropic says a larger window handles longer prompts. [Pause] It also caps what comes out: as of late 2026, one request to its million-token models can write up to 128,000 tokens.

For a Turkish retailer summarising product reviews, a smaller window may be enough. A Gulf bank reading long contracts may need far more room on the screen.

[Pause] Bigger is not automatically better. Put too many blips on the screen, and even a great controller misses one. Anthropic says accuracy and recall degrade as the token count grows. It calls this "context rot".

In practice, that means choosing what goes on the screen: the few pages that matter, not the whole manual. That is more likely to be accurate, and it costs less, because every token in the window is billed.

[Section: How per-token pricing works]

Finally, how the bill is actually built.

Google says the cost of a call depends partly on input and output tokens. Input is what you send. Output is what the model writes back. [Pause] Vendors price them separately, per million tokens, and output costs more.

Let's build one bill in words. A customer asks a bank's assistant a question. [Pause] The input is the company's standing instructions, the conversation so far, any documents attached, and the question itself. The output is the answer. Each part is counted in tokens and multiplied by its price. Add that up across every customer, every day, and you have the monthly bill.

[On-Screen Text: Per million tokens, as of November 2026. Claude Haiku 4.5: $1 in / $5 out · Claude Opus 4.1: $15 in / $75 out]

Take one vendor's published list, Anthropic's, as of November 2026. [Pause] Its small Haiku model costs one dollar per million input tokens, and five for output. Its older Opus 4.1 model costs 15 dollars in, and 75 out.

[Pause] OpenAI's list, as of the same month, shows an even wider gap. Its most capable model costs 80 times more per input token than its most efficient one.

OpenAI describes that cheapest model as built for focused, high-volume tasks. So matching the model to the job is one lever on the bill. A small model takes routine work, and a large one takes hard problems.

[Pause] Some costs hide. Models that "reason" produce thinking tokens you never see, and OpenAI and Google bill them as output.

Thinking tokens are the model's working-out: steps it writes for itself before the final answer, a bit like a student's rough notes. [Pause] You don't see the notes, but you pay for every token in them. So a short answer from a reasoning model can cost more than it looks.

[Pause] Some costs shrink. Reusing long instructions and sending non-urgent work in batches both cut the bill.

Anthropic calls the first one prompt caching. As of late 2026, reading cached instructions back costs a tenth of its normal input price on most of its models. [Pause] Google says its Batch API, for work that can wait, gives a 50 per cent cost reduction. Batch means sending many jobs together and accepting a slower reply.

[On-Screen Text: Cached input: 0.1x price (Anthropic) · Batch: 50% off (Google), late 2026]

And prices move. Vendors change them often: one Google list price doubled on 1 December 2026.

Even location can change the price. As of late 2026, Anthropic applies a 1.1 times multiplier when its newer models run only in the US. So where a model runs is a cost question too.

[Pause] That brings us to the region. Running a model to get answers is called inference, the subject of our next episode. On 19 October 2026, the bank Emirates NBD and OpenAI made an announcement. [Pause] The bank says it will be the first in the Middle East and North Africa to run GPT models on inference infrastructure inside the UAE.

[On-Screen Text: Emirates NBD: OpenAI GPT models on in-country inference in the UAE (Oct 2026)]

The bank plans to use them for customer service, risk and compliance, workflow automation and staff productivity. It says running inside the UAE supports data residency, privacy and operational resilience. Data residency means keeping data inside a chosen region; our episode on open and closed models covers it.

So the questions a CIO asks have changed. Which size? Where does it run? And what does it cost per million tokens?

[On-Screen Text: Wissam's view]

This next part is my personal view, and nothing here is investment advice. [Pause] Falcon from Abu Dhabi. Turkish models from Turkcell and Trendyol. InkubaLM for African languages. [Pause] I'm proud of that list, because it shows builders here thinking about their own languages and their own costs. [Pause] In my view, the token count of your own documents tells you more than any price list. A useful test is simple: the same page in Arabic, Turkish and English, through each model you're considering. [Pause] And where the model runs is now part of the conversation. [Pause] So my question for you: has anyone in your team counted how many tokens your own documents become?

[Section: The bottom line]

Three things to remember.

One: a language model predicts the next token. It can sound right and still be wrong.

[Pause] Two: tokens are the unit you pay for. The same text becomes different token counts on different models and in different languages. So know your own token count before you compare prices.

[Pause] Three: parameters are a specification, not a score. Smaller, well-trained models can beat giants. And the context window is working memory, and filling it has a cost.

[Pause 2s]

Next in AI Explained: training versus inference, and why running AI costs so much. If this helped, please like the video, then subscribe and tell me in the comments what you want explained next.
