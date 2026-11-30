The same text, translated, [Pause] can take up to fifteen times more tokens in one language than another, a 2023 study found. Tokens are what AI services bill by. By the end, you'll know what tokens and parameters mean, and why bigger isn't always better.

[On-Screen Text: Same text, up to 15x more tokens, depending on language (NeurIPS 2023)]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: What a language model actually learns]

First, what a language model actually does.

Google describes a large language model, or LLM, as a system that predicts the next piece of text. Sometimes that is one word. Sometimes it is many paragraphs.

[On-Screen Text: LLM = large language model]

[Pause]

How does it learn? Google says it reads an enormous amount of text. Some pieces are hidden, and the model tries to guess them. Every wrong guess nudges its internal settings. Slowly, it picks up the patterns and structures of language.

[Pause]

Google calls LLMs "essentially autocomplete mechanisms" that can predict thousands of tokens. Think of the autocomplete on your phone, scaled up enormously.

[Pause]

Then comes an optional step called instruction tuning. That is extra training that teaches the model to follow instructions. It turns a text predictor into something that behaves like an assistant.

The design behind these models is called the Transformer. It was proposed in a 2017 research paper, built entirely on something called "attention".

[Pause]

[On-Screen Text: The Transformer (2017): "based solely on attention mechanisms"]

Attention means the model weighs every other word to understand each one. Google's example is this sentence: "The animal didn't cross the street because it was too tired." The model works out that "it" means the animal. Change "tired" to "wide", and "it" should mean the street.

[Pause]

The paper's authors said this design was faster to train, because more of the work runs in parallel.

Now the catch. A predictor is built to sound plausible, not to be right. Google lists the problems plainly. LLMs hallucinate, meaning they confidently state things that are false. They consume enormous computing power and electricity. And they can show bias.

[Pause]

Trendyol, a Turkish e-commerce company, says it on its own model's card. The model is "primarily designed to predict the next token" and may produce inaccurate information.

[Section: Tokens, the unit you pay for]

Next: tokens, the unit every AI bill is counted in.

A token is the small chunk of text a model reads and writes. OpenAI, the company behind the GPT models, says a token can be a single character. It can also be part of a word, a whole word, or punctuation.

[Pause]

Google calls the full set of tokens a model knows its "vocabulary". Splitting text into tokens is called tokenization. The tool that does it is a tokenizer.

[On-Screen Text: 1 token ≈ 4 characters ≈ ¾ of an English word]

OpenAI and Google share a rule of thumb. [Pause] One token is about four characters. That is roughly three-quarters of a word in English. Their exact figures differ slightly, and both say it varies by model and language.

Images count too. Google says pictures and other non-text inputs are also turned into tokens.

[Pause]

Language matters a great deal. A paper at NeurIPS 2023, a major AI research conference, tested the same text in many languages. [Pause] The token counts differed by up to fifteen times in some cases. That held even for tokenizers built for many languages.

The authors say this makes commercial AI more expensive and slower for some language communities. Less of their text fits into the model at once.

[Pause]

That is why builders adapt tokenizers. Türkiye's Turkcell built a Turkish model on top of an open model called Mistral 7B. Its tokenizer was "specifically extended for Turkish", according to the model card. [Pause] The model was trained on five billion Turkish tokens.

Different models can also count the same text differently. Anthropic, the maker of the Claude models, has a newer tokenizer. [Pause] The company says it produces about 30 per cent more tokens for the same text.

[On-Screen Text: Same text, different models: ~30% more tokens (Anthropic)]

So a price per token only means something once you know how many tokens your own documents become.

[Pause]

Arabic tokenization gets its own episode in our series on Arabic AI models.

[Section: Parameters, and why bigger isn't better]

Now the number every vendor pitch leads with: parameters.

AGBI, a Gulf business news outlet, defines parameters as "learnable variables" that a model adjusts during training. Picture billions of tiny dials, each one turned a little by every wrong guess.

[Pause] In 2020, OpenAI's GPT-3 had 175 billion parameters. Its authors said that was ten times more than any previous model of its kind.

[On-Screen Text: GPT-3 (2020): 175 billion parameters]

Google says research shows Transformers with more parameters consistently beat those with fewer. But size is only half the story.

[Pause]

In 2022, researchers trained over 400 models. They found the big models of the time were "significantly undertrained". Their rule was simple: when you double the model's size, double its training data too.

[Pause] Their model, Chinchilla, had 70 billion parameters and four times more data. It beat GPT-3. It also beat rivals with 280 and 530 billion parameters. And it was cheaper to run.

[On-Screen Text: Chinchilla 70B beat Gopher 280B, GPT-3 175B, Megatron-Turing NLG 530B (2022)]

Meta went further in 2024. [Pause] It said a small Llama 3 model kept improving on about 75 times the data that rule suggested. That is not a contradiction. One approach saves training effort. The other spends extra training to get a smaller model that is cheaper to run.

[Pause]

In the Gulf, the headline number came from Saudi Aramco. It launched Metabrain AI at the LEAP technology event in Riyadh, in March 2024. [Pause] Gulf News and AGBI report it has 250 billion parameters. It was trained on 7 trillion data points from the company's history.

Then the momentum shifted toward small models. [Pause] The authors of phi-3-mini, a research model, say it has 3.8 billion parameters. They say it rivals much larger models while being "small enough to be deployed on a phone".

[Pause]

Abu Dhabi's Technology Innovation Institute, or TII, is a government research body. In December 2024 it released Falcon 3. The largest size has 10 billion parameters. TII says they run on laptops and a single graphics chip.

In Türkiye, Trendyol built an 8-billion-parameter model for tasks like summarising reviews and enriching product catalogues.

[Pause] In Africa, Lelapa AI's InkubaLM has just 400 million parameters. It covers isiZulu, Yoruba, Hausa, Swahili and isiXhosa, and runs on laptops. Lelapa says it beat a Llama 3 model on one African-language reasoning test. Larger models did better on another.

[Pause]

Two techniques make models leaner. "Quantized" versions are compressed models. Google says they cut size and computing needs while keeping high accuracy.

The second technique is called Mixture-of-Experts. The model is split into specialist parts, and each token wakes only a few. [Pause] DeepSeek-V3 has 671 billion parameters in total. But only 37 billion are used for each token, its authors say.

[On-Screen Text: DeepSeek-V3: 671B total, 37B active per token]

[Section: The context window, the model's radar]

Parameters are what a model knows. The context window is what it can see while answering.

Anthropic defines the context window as everything the model can refer to while answering, including its own reply. It calls it a "working memory", separate from training.

[Pause]

Picture a seasoned air-traffic controller. Years of training built their instincts. Those are the parameters, fixed before the shift starts. The radar screen shows only the flights in range right now. That is the context window.

[Pause]

Everything you send lands on that screen. Your instructions, the conversation, attached documents and images all count. So does the model's own answer.

[On-Screen Text: Context windows, as of late 2026: 32K · 128K · 1M tokens]

[Pause] As of late 2026, Trendyol's model holds about 32,000 tokens. Google's Gemma 3 holds 128,000. Several Claude models hold one million.

For a Turkish retailer summarising product reviews, a smaller window may be enough. A Gulf bank reading long contracts may need far more room on the screen.

[Pause]

Bigger is not automatically better. Put too many blips on the screen, and even a great controller misses one. Anthropic says accuracy and recall degrade as the token count grows. It calls this "context rot".

And notice: the airport pays per flight handled, not per controller. That brings us to the bill.

[Section: How per-token pricing works]

Finally, how the bill is actually built.

Google says the cost of a call depends partly on input and output tokens. Input is what you send. Output is what the model writes back. Vendors price them separately, per million tokens, and output costs more.

[On-Screen Text: Per million tokens, as of late 2026. Claude Haiku 4.5: $1 in / $5 out · Claude Opus 4.1: $15 in / $75 out]

Anthropic's prices, as of late 2026, are a good example. [Pause] Its small Haiku model costs one dollar per million input tokens. Output costs five. [Pause] Its larger Opus model costs fifteen dollars in, and seventy-five out.

OpenAI's list shows an even wider gap. [Pause] Its most capable model costs 80 times more per input token than its most efficient one.

[Pause]

There are hidden costs too. Some models "reason" before answering. OpenAI and Google say those thinking tokens are not shown, but are billed as output. So a short answer can cost more than it looks.

There are also discounts. Reusing the same long instructions is called prompt caching. Anthropic charges cached reads at one-tenth the normal input price on most models. [Pause] Google advertises its batch service, for non-urgent work, at a 50 per cent cost reduction.

Prices move. Google's own price page showed its flagship model's prices doubling from 1 December 2026. Location matters as well. Anthropic charges 1.1 times the price for US-only processing on its newer models.

[Pause]

That brings us to the region. Running a model to get answers is called inference. On 19 October 2026, Emirates NBD and OpenAI made an announcement. The bank would be the first in the Middle East and North Africa to run GPT models on inference infrastructure inside the UAE.

[Pause]

[On-Screen Text: Emirates NBD: OpenAI GPT models on in-country inference in the UAE (Oct 2026)]

The bank plans to use them for customer service, risk and compliance, workflow automation and staff productivity. It says running inside the UAE supports data residency, privacy and operational resilience.

[Pause]

In November 2026, CNBC reported OpenAI signed four Abu Dhabi agreements. They include deploying its technology across the energy company ADNOC's operations. They also include a government initiative to turn policies and regulations into machine-readable form.

So the questions a CIO asks have changed. Which size? Where does it run? And what does it cost per million tokens?

[On-Screen Text: Wissam's view]
[DRAFT VIEW: founder to confirm]

This next part is my personal view, not my employer's, and nothing here is investment advice.

I feel proud seeing Falcon from Abu Dhabi, Turkish models from Turkcell and Trendyol, and InkubaLM for African languages. To me, they show builders here thinking about their own languages and their own costs.

[Pause]

In my view, the token count of your own documents tells you more than any price list. Teams I've seen compare their Arabic, Turkish, Swahili and English samples across models, and try smaller models first. And where the model runs is now part of the conversation.

[Pause]

My question for you: in your organisation, who actually owns the token bill?

[Section: The bottom line]

Three things to remember.

One: a language model predicts the next token. It can sound right and still be wrong.

Two: tokens are the unit you pay for. The same text becomes different token counts on different models and in different languages. So the price per token only means something once you know your own token count.

Three: parameters are a specification, not a score. Smaller, well-trained models can beat giants. The context window is working memory, and filling it has a cost.

[Pause 2s]

Next in AI Explained: training versus inference, and why running AI costs so much. If this helped, please like the video, then subscribe and tell me in the comments what you want explained next.
