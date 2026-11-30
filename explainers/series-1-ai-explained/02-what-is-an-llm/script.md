[On-Screen Text: "Essentially autocomplete" (Google)]

Gemini, Claude, GPT: Google calls these systems "essentially autocomplete". [Pause] So why can the same text cost fifteen times more in one language? By the end, you'll know what tokens, parameters and model size really mean.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: What a language model actually learns]

Google describes a large language model, or LLM, as a system that predicts the next piece of text. Sometimes that is one word. Sometimes it is many paragraphs.

[On-Screen Text: LLM = large language model]

How does it learn? Google says it reads an enormous amount of text. Some pieces are hidden, and the model tries to guess them. [Pause] Every wrong guess nudges its internal settings. Slowly, it picks up the patterns and structures of language. Think of the autocomplete on your phone, scaled up enormously.

[Pause] Then comes an optional step called instruction tuning: extra training that teaches the model to follow instructions. It turns a text predictor into something that behaves like an assistant.

The design behind these models is called the Transformer, proposed in a 2017 research paper and built on something called "attention".

[On-Screen Text: The Transformer (2017): "based solely on attention mechanisms"]

[Pause] Attention means the model weighs every other word to understand each one. Google's example is this sentence: "The animal didn't cross the street because it was too tired." The model works out that "it" means the animal. [Pause] Change "tired" to "wide", and "it" should mean the street.

Now the catch. A predictor is built to sound plausible, not to be right. [Pause] Google lists the problems plainly. LLMs hallucinate, meaning they confidently state things that are false. They consume enormous computing power and electricity. And they can show bias.

[Pause] Trendyol, a Turkish e-commerce company, says so on its own model's card. The model is "primarily designed to predict the next token" and may produce inaccurate information.

[Section: Tokens, the unit you pay for]

Next: tokens, the unit every AI bill is counted in.

A token is the small chunk of text a model reads and writes. OpenAI, the company behind the GPT models, says a token can be a single character, part of a word, a whole word, or punctuation.

[On-Screen Text: 1 token ≈ 4 characters ≈ ¾ of an English word]

[Pause] OpenAI and Google share a rule of thumb. One token is about four characters, roughly three-quarters of a word in English. Both say it varies by model and language. Images count too: Google says pictures are also turned into tokens.

[Pause] And language matters a great deal. A paper at NeurIPS 2023, a major AI research conference, tested the same text in many languages. The token counts differed by up to fifteen times in some cases. [Pause] The authors say this makes commercial AI more expensive and slower for some language communities. Less of their text fits into the model at once.

So is your language one of the expensive ones? [Pause] That fifteen-times figure is the widest gap across many languages, not an Arabic number. The honest answer is to test your own documents. Our episode on Arabic AI models goes deeper.

That is also why builders adapt tokenizers, the tools that split text into tokens. Türkiye's Turkcell built a Turkish model on top of an open model called Mistral Seven-B. According to its public fact sheet, the model card, its tokenizer was "specifically extended for Turkish".

[Pause] Different models can also count the same text differently. Anthropic, the maker of the Claude models, says its newer tokenizer produces about 30 per cent more tokens for the same text.

[On-Screen Text: Same text, different models: ~30% more tokens (Anthropic)]

So a price per token only means something once you know how many tokens your own documents become.

[Section: Parameters, and why bigger isn't better]

Now the number every vendor pitch leads with: parameters.

AGBI, a Gulf business news outlet, defines parameters as "learnable variables" that a model adjusts during training. Picture billions of tiny dials, each one turned a little by every wrong guess.

[Pause] In 2020, OpenAI's GPT-3 had 175 billion parameters. Its authors said that was ten times more than any previous model of its kind.

[On-Screen Text: GPT-3 (2020): 175 billion parameters]

But size is only half the story. [Pause] In 2022, researchers trained over 400 models. They found the big models of the time were "significantly undertrained". Their rule was simple: when you double the model's size, double its training data too.

[Pause] Their model, Chinchilla, had 70 billion parameters and four times more data. It beat GPT-3, and it was cheaper to run.

[On-Screen Text: Chinchilla 70B beat GPT-3 175B (2022)]

In the Gulf, the headline number came from Saudi Aramco. It launched METABRAIN at the LEAP technology event in Riyadh, in March 2024. [Pause] At launch, Gulf News and AGBI reported 250 billion parameters, trained on 7 trillion data points from the company's history.

Then the momentum shifted toward small models. [Pause] Abu Dhabi's Technology Innovation Institute, or TII, released Falcon 3 in December 2024. The largest size has 10 billion parameters, and TII says they run on laptops and a single graphics chip.

[Pause] In Africa, Lelapa AI's InkubaLM has just 400 million parameters. It covers isiZulu, Yoruba, Hausa, Swahili and isiXhosa, and runs on laptops. Lelapa says it beat a Llama 3 model on one African-language reasoning test, while larger models did better on another.

One technique makes big models leaner. It's called Mixture-of-Experts: the model is split into specialist parts, and each token wakes only a few. [Pause] DeepSeek-V3 has 671 billion parameters in total. But only 37 billion are used for each token, its authors say.

[On-Screen Text: DeepSeek-V3: 671B total, 37B active per token]

[Section: The context window, the model's radar]

Parameters are what a model knows. The context window is what it can see while answering.

Anthropic defines the context window as everything the model can refer to while answering, including its own reply. It calls it a "working memory", separate from training.

[Pause] Picture a seasoned air-traffic controller. Years of training built their instincts. Those are the parameters, fixed before the shift starts. [Pause] The radar screen shows only the flights in range right now. That is the context window.

Everything you send lands on that screen. Your instructions, the conversation, attached documents and images all count. So does the model's own answer.

[On-Screen Text: Context windows, as of late 2026: 32K · 128K · 1M tokens]

[Pause] As of late 2026, Trendyol's model holds about 32,000 tokens. Google's Gemma 3 holds 128,000. Several Claude models hold one million.

For a Turkish retailer summarising product reviews, a smaller window may be enough. A Gulf bank reading long contracts may need far more room on the screen.

[Pause] Bigger is not automatically better. Put too many blips on the screen, and even a great controller misses one. Anthropic says accuracy and recall degrade as the token count grows. It calls this "context rot".

[Section: How per-token pricing works]

Finally, how the bill is actually built.

Google says the cost of a call depends partly on input and output tokens. Input is what you send. Output is what the model writes back. [Pause] Vendors price them separately, per million tokens, and output costs more.

[On-Screen Text: Per million tokens, as of November 2026. Claude Haiku 4.5: $1 in / $5 out · Claude Opus 4.1: $15 in / $75 out]

Take one vendor's published list, Anthropic's, as of November 2026. [Pause] Its small Haiku model costs one dollar per million input tokens, and five for output. Its older Opus 4.1 model costs fifteen dollars in, and seventy-five out.

[Pause] OpenAI's list, as of the same month, shows an even wider gap. Its most capable model costs 80 times more per input token than its most efficient one.

[Pause] Some costs hide. Models that "reason" produce thinking tokens you never see, and OpenAI and Google bill them as output. [Pause] Some costs shrink. Reusing long instructions and sending non-urgent work in batches both cut the bill.

And prices move. Vendors change them often: one Google list price doubled on 1 December 2026.

[Pause] That brings us to the region. Running a model to get answers is called inference. On 19 October 2026, Emirates NBD and OpenAI made an announcement. [Pause] The bank says it will be the first in the Middle East and North Africa to run GPT models on inference infrastructure inside the UAE.

[On-Screen Text: Emirates NBD: OpenAI GPT models on in-country inference in the UAE (Oct 2026)]

The bank plans to use them for customer service, risk and compliance, workflow automation and staff productivity. It says running inside the UAE supports data residency, privacy and operational resilience.

So the questions a CIO asks have changed. Which size? Where does it run? And what does it cost per million tokens?

[On-Screen Text: Wissam's view]

[DRAFT VIEW: founder to confirm]

This next part is my personal view, not my employer's, and nothing here is investment advice. [Pause] Falcon from Abu Dhabi. Turkish models from Turkcell and Trendyol. InkubaLM for African languages. [Pause] I'm proud of that list, because it shows builders here thinking about their own languages and their own costs. [Pause] In my view, the token count of your own documents tells you more than any price list. A useful test is simple: the same page in Arabic, Turkish and English, through each model you're considering. [Pause] And where the model runs is now part of the conversation. [Pause] So my question for you: has anyone in your team counted how many tokens your own documents become?

[Section: The bottom line]

Three things to remember.

One: a language model predicts the next token. It can sound right and still be wrong.

[Pause] Two: tokens are the unit you pay for. The same text becomes different token counts on different models and in different languages. So know your own token count before you compare prices.

[Pause] Three: parameters are a specification, not a score. Smaller, well-trained models can beat giants. And the context window is working memory, and filling it has a cost.

[Pause 2s]

Next in AI Explained: training versus inference, and why running AI costs so much. If this helped, please like the video, then subscribe and tell me in the comments what you want explained next.
