# Source map

181 spoken sentences · 127 claims · 113 sourced · 11 partial · **3 unsourced claims**

## Partial support — check the wording

- (30) LLMs hallucinate, meaning they confidently state things that are false.
- (33) Trendyol, a Turkish e-commerce company, says it on its own model's card.
- (41) The tool that does it is a tokenizer.
- (45) Their exact figures differ slightly, and both say it varies by model and language.
- (49) A paper at NeurIPS 2023, a major AI research conference, tested the same text in many languages.
- (62) Arabic tokenization gets its own episode in our series on Arabic AI models.
- (82) In the Gulf, the headline number came from Saudi Aramco.
- (89) Abu Dhabi's Technology Innovation Institute, or TII, is a government research body.
- (99) "Quantized" versions are compressed models.
- (102) The model is split into specialist parts, and each token wakes only a few.
- (179) The context window is working memory, and filling it has a cost.

## ⚠️ Unsourced claims — fix before recording

- (6) I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.
- (152) Running a model to get answers is called inference.
- (168) Teams I've seen compare their Arabic, Turkish, Swahili and English samples across models, and try smaller models first.

| # | sentence | kind | support | sources |
|---|---|---|---|---|
| 1 | The same text, translated, can take up to fifteen times more tokens in one language than another, a 2023 study found. | claim | direct | [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 2 | Tokens are what AI services bill by. | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens); [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 3 | By the end, you'll know what tokens and parameters mean, and why bigger isn't always better. | transition | none |  |
| 4 | Hi everyone, welcome to AI This Week. | greeting | none |  |
| 5 | I'm Wissam Kishek. | greeting | none |  |
| 6 | I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa. | claim | none |  |
| 7 | First, what a language model actually does. | transition | none |  |
| 8 | Google describes a large language model, or LLM, as a system that predicts the next piece of text. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 9 | Sometimes that is one word. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 10 | Sometimes it is many paragraphs. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 11 | How does it learn? | transition | none |  |
| 12 | Google says it reads an enormous amount of text. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 13 | Some pieces are hidden, and the model tries to guess them. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 14 | Every wrong guess nudges its internal settings. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 15 | Slowly, it picks up the patterns and structures of language. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 16 | Google calls LLMs "essentially autocomplete mechanisms" that can predict thousands of tokens. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 17 | Think of the autocomplete on your phone, scaled up enormously. | analysis | partial | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 18 | Then comes an optional step called instruction tuning. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 19 | That is extra training that teaches the model to follow instructions. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 20 | It turns a text predictor into something that behaves like an assistant. | analysis | partial | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 21 | The design behind these models is called the Transformer. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers); [arXiv (Vaswani et al.)](https://arxiv.org/abs/1706.03762) |
| 22 | It was proposed in a 2017 research paper, built entirely on something called "attention". | claim | direct | [arXiv (Vaswani et al.)](https://arxiv.org/abs/1706.03762) |
| 23 | Attention means the model weighs every other word to understand each one. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 24 | Google's example is this sentence: "The animal didn't cross the street because it was too tired." The model works out that "it" means the animal. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 25 | Change "tired" to "wide", and "it" should mean the street. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 26 | The paper's authors said this design was faster to train, because more of the work runs in parallel. | claim | direct | [arXiv (Vaswani et al.)](https://arxiv.org/abs/1706.03762) |
| 27 | Now the catch. | transition | none |  |
| 28 | A predictor is built to sound plausible, not to be right. | analysis | partial | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 29 | Google lists the problems plainly. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 30 | LLMs hallucinate, meaning they confidently state things that are false. | claim | partial | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 31 | They consume enormous computing power and electricity. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 32 | And they can show bias. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 33 | Trendyol, a Turkish e-commerce company, says it on its own model's card. | claim | partial | [Trendyol (Hugging Face)](https://huggingface.co/Trendyol/Trendyol-LLM-8B-T1/raw/main/README.md) |
| 34 | The model is "primarily designed to predict the next token" and may produce inaccurate information. | claim | direct | [Trendyol (Hugging Face)](https://huggingface.co/Trendyol/Trendyol-LLM-8B-T1/raw/main/README.md) |
| 35 | Next: tokens, the unit every AI bill is counted in. | transition | none |  |
| 36 | A token is the small chunk of text a model reads and writes. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them) |
| 37 | OpenAI, the company behind the GPT models, says a token can be a single character. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them) |
| 38 | It can also be part of a word, a whole word, or punctuation. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them) |
| 39 | Google calls the full set of tokens a model knows its "vocabulary". | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 40 | Splitting text into tokens is called tokenization. | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 41 | The tool that does it is a tokenizer. | claim | partial | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 42 | OpenAI and Google share a rule of thumb. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them); [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 43 | One token is about four characters. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them); [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 44 | That is roughly three-quarters of a word in English. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them); [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 45 | Their exact figures differ slightly, and both say it varies by model and language. | claim | partial | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them); [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 46 | Images count too. | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 47 | Google says pictures and other non-text inputs are also turned into tokens. | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 48 | Language matters a great deal. | analysis | partial | [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 49 | A paper at NeurIPS 2023, a major AI research conference, tested the same text in many languages. | claim | partial | [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 50 | The token counts differed by up to fifteen times in some cases. | claim | direct | [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 51 | That held even for tokenizers built for many languages. | claim | direct | [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 52 | The authors say this makes commercial AI more expensive and slower for some language communities. | claim | direct | [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 53 | Less of their text fits into the model at once. | claim | direct | [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 54 | That is why builders adapt tokenizers. | analysis | partial | [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425); [Turkcell (Hugging Face)](https://huggingface.co/TURKCELL/Turkcell-LLM-7b-v1) |
| 55 | Türkiye's Turkcell built a Turkish model on top of an open model called Mistral 7B. | claim | direct | [Turkcell (Hugging Face)](https://huggingface.co/TURKCELL/Turkcell-LLM-7b-v1) |
| 56 | Its tokenizer was "specifically extended for Turkish", according to the model card. | claim | direct | [Turkcell (Hugging Face)](https://huggingface.co/TURKCELL/Turkcell-LLM-7b-v1) |
| 57 | The model was trained on five billion Turkish tokens. | claim | direct | [Turkcell (Hugging Face)](https://huggingface.co/TURKCELL/Turkcell-LLM-7b-v1) |
| 58 | Different models can also count the same text differently. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing); [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them) |
| 59 | Anthropic, the maker of the Claude models, has a newer tokenizer. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 60 | The company says it produces about 30 per cent more tokens for the same text. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 61 | So a price per token only means something once you know how many tokens your own documents become. | analysis | partial | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing); [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 62 | Arabic tokenization gets its own episode in our series on Arabic AI models. | claim | partial | [arXiv (Sengupta et al.)](https://arxiv.org/abs/2308.16149) |
| 63 | Now the number every vendor pitch leads with: parameters. | transition | none |  |
| 64 | AGBI, a Gulf business news outlet, defines parameters as "learnable variables" that a model adjusts during training. | claim | direct | [AGBI (Arabian Gulf Business Insight)](https://agbi.com/ai/2024/03/aramco-launches-world-first-industrial-ai-model) |
| 65 | Picture billions of tiny dials, each one turned a little by every wrong guess. | analysis | partial | [AGBI (Arabian Gulf Business Insight)](https://agbi.com/ai/2024/03/aramco-launches-world-first-industrial-ai-model) |
| 66 | In 2020, OpenAI's GPT-3 had 175 billion parameters. | claim | direct | [arXiv (Brown et al.)](https://arxiv.org/abs/2005.14165) |
| 67 | Its authors said that was ten times more than any previous model of its kind. | claim | direct | [arXiv (Brown et al.)](https://arxiv.org/abs/2005.14165) |
| 68 | Google says research shows Transformers with more parameters consistently beat those with fewer. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 69 | But size is only half the story. | transition | none |  |
| 70 | In 2022, researchers trained over 400 models. | claim | direct | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 71 | They found the big models of the time were "significantly undertrained". | claim | direct | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 72 | Their rule was simple: when you double the model's size, double its training data too. | claim | direct | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 73 | Their model, Chinchilla, had 70 billion parameters and four times more data. | claim | direct | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 74 | It beat GPT-3. | claim | direct | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 75 | It also beat rivals with 280 and 530 billion parameters. | claim | direct | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 76 | And it was cheaper to run. | claim | direct | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 77 | Meta went further in 2024. | claim | direct | [Meta AI](https://ai.meta.com/blog/meta-llama-3/) |
| 78 | It said a small Llama 3 model kept improving on about 75 times the data that rule suggested. | claim | direct | [Meta AI](https://ai.meta.com/blog/meta-llama-3/) |
| 79 | That is not a contradiction. | analysis | partial | [Meta AI](https://ai.meta.com/blog/meta-llama-3/); [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 80 | One approach saves training effort. | analysis | partial | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 81 | The other spends extra training to get a smaller model that is cheaper to run. | analysis | partial | [Meta AI](https://ai.meta.com/blog/meta-llama-3/) |
| 82 | In the Gulf, the headline number came from Saudi Aramco. | claim | partial | [Gulf News](https://gulfnews.com/business/markets/saudi-aramco-introduces-worlds-first-industrial-ai-model-1.1709801947071); [AGBI (Arabian Gulf Business Insight)](https://agbi.com/ai/2024/03/aramco-launches-world-first-industrial-ai-model) |
| 83 | It launched Metabrain AI at the LEAP technology event in Riyadh, in March 2024. | claim | direct | [Gulf News](https://gulfnews.com/business/markets/saudi-aramco-introduces-worlds-first-industrial-ai-model-1.1709801947071); [AGBI (Arabian Gulf Business Insight)](https://agbi.com/ai/2024/03/aramco-launches-world-first-industrial-ai-model) |
| 84 | Gulf News and AGBI report it has 250 billion parameters. | claim | direct | [Gulf News](https://gulfnews.com/business/markets/saudi-aramco-introduces-worlds-first-industrial-ai-model-1.1709801947071); [AGBI (Arabian Gulf Business Insight)](https://agbi.com/ai/2024/03/aramco-launches-world-first-industrial-ai-model) |
| 85 | It was trained on 7 trillion data points from the company's history. | claim | direct | [Gulf News](https://gulfnews.com/business/markets/saudi-aramco-introduces-worlds-first-industrial-ai-model-1.1709801947071); [AGBI (Arabian Gulf Business Insight)](https://agbi.com/ai/2024/03/aramco-launches-world-first-industrial-ai-model) |
| 86 | Then the momentum shifted toward small models. | analysis | none |  |
| 87 | The authors of phi-3-mini, a research model, say it has 3.8 billion parameters. | claim | direct | [arXiv (Abdin et al.)](https://arxiv.org/abs/2404.14219) |
| 88 | They say it rivals much larger models while being "small enough to be deployed on a phone". | claim | direct | [arXiv (Abdin et al.)](https://arxiv.org/abs/2404.14219) |
| 89 | Abu Dhabi's Technology Innovation Institute, or TII, is a government research body. | claim | partial | [Technology Innovation Institute (TII), Abu Dhabi](https://tii.ae/news/falcon-3-uaes-technology-innovation-institute-launches-worlds-most-powerful-small-ai-models) |
| 90 | In December 2024 it released Falcon 3. | claim | direct | [Technology Innovation Institute (TII), Abu Dhabi](https://tii.ae/news/falcon-3-uaes-technology-innovation-institute-launches-worlds-most-powerful-small-ai-models) |
| 91 | The largest size has 10 billion parameters. | claim | direct | [Technology Innovation Institute (TII), Abu Dhabi](https://tii.ae/news/falcon-3-uaes-technology-innovation-institute-launches-worlds-most-powerful-small-ai-models) |
| 92 | TII says they run on laptops and a single graphics chip. | claim | direct | [Technology Innovation Institute (TII), Abu Dhabi](https://tii.ae/news/falcon-3-uaes-technology-innovation-institute-launches-worlds-most-powerful-small-ai-models) |
| 93 | In Türkiye, Trendyol built an 8-billion-parameter model for tasks like summarising reviews and enriching product catalogues. | claim | direct | [Trendyol (Hugging Face)](https://huggingface.co/Trendyol/Trendyol-LLM-8B-T1/raw/main/README.md) |
| 94 | In Africa, Lelapa AI's InkubaLM has just 400 million parameters. | claim | direct | [Lelapa AI](http://lelapa.ai/blog/inkubalm-small-language-model) |
| 95 | It covers isiZulu, Yoruba, Hausa, Swahili and isiXhosa, and runs on laptops. | claim | direct | [Lelapa AI](http://lelapa.ai/blog/inkubalm-small-language-model) |
| 96 | Lelapa says it beat a Llama 3 model on one African-language reasoning test. | claim | direct | [Lelapa AI](http://lelapa.ai/blog/inkubalm-small-language-model) |
| 97 | Larger models did better on another. | claim | direct | [Lelapa AI](http://lelapa.ai/blog/inkubalm-small-language-model) |
| 98 | Two techniques make models leaner. | analysis | partial | [Google (The Keyword blog)](https://blog.google/technology/developers/gemma-3/); [DeepSeek-AI, arXiv](https://arxiv.org/abs/2412.19437) |
| 99 | "Quantized" versions are compressed models. | claim | partial | [Google (The Keyword blog)](https://blog.google/technology/developers/gemma-3/) |
| 100 | Google says they cut size and computing needs while keeping high accuracy. | claim | direct | [Google (The Keyword blog)](https://blog.google/technology/developers/gemma-3/) |
| 101 | The second technique is called Mixture-of-Experts. | claim | direct | [DeepSeek-AI, arXiv](https://arxiv.org/abs/2412.19437) |
| 102 | The model is split into specialist parts, and each token wakes only a few. | claim | partial | [DeepSeek-AI, arXiv](https://arxiv.org/abs/2412.19437) |
| 103 | DeepSeek-V3 has 671 billion parameters in total. | claim | direct | [DeepSeek-AI, arXiv](https://arxiv.org/abs/2412.19437) |
| 104 | But only 37 billion are used for each token, its authors say. | claim | direct | [DeepSeek-AI, arXiv](https://arxiv.org/abs/2412.19437) |
| 105 | Parameters are what a model knows. | analysis | partial | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers); [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 106 | The context window is what it can see while answering. | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 107 | Anthropic defines the context window as everything the model can refer to while answering, including its own reply. | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 108 | It calls it a "working memory", separate from training. | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 109 | Picture a seasoned air-traffic controller. | transition | none |  |
| 110 | Years of training built their instincts. | analysis | partial | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 111 | Those are the parameters, fixed before the shift starts. | analysis | partial | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers); [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 112 | The radar screen shows only the flights in range right now. | analysis | partial | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 113 | That is the context window. | analysis | partial | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 114 | Everything you send lands on that screen. | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 115 | Your instructions, the conversation, attached documents and images all count. | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 116 | So does the model's own answer. | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 117 | As of late 2026, Trendyol's model holds about 32,000 tokens. | claim | direct | [Trendyol (Hugging Face)](https://huggingface.co/Trendyol/Trendyol-LLM-8B-T1/raw/main/README.md); [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 118 | Google's Gemma 3 holds 128,000. | claim | direct | [Google (The Keyword blog)](https://blog.google/technology/developers/gemma-3/) |
| 119 | Several Claude models hold one million. | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 120 | For a Turkish retailer summarising product reviews, a smaller window may be enough. | analysis | partial | [Trendyol (Hugging Face)](https://huggingface.co/Trendyol/Trendyol-LLM-8B-T1/raw/main/README.md) |
| 121 | A Gulf bank reading long contracts may need far more room on the screen. | analysis | none |  |
| 122 | Bigger is not automatically better. | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 123 | Put too many blips on the screen, and even a great controller misses one. | analysis | partial | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 124 | Anthropic says accuracy and recall degrade as the token count grows. | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 125 | It calls this "context rot". | claim | direct | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows) |
| 126 | And notice: the airport pays per flight handled, not per controller. | analysis | partial | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 127 | That brings us to the bill. | transition | none |  |
| 128 | Finally, how the bill is actually built. | transition | none |  |
| 129 | Google says the cost of a call depends partly on input and output tokens. | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens) |
| 130 | Input is what you send. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them) |
| 131 | Output is what the model writes back. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them) |
| 132 | Vendors price them separately, per million tokens, and output costs more. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 133 | Anthropic's prices, as of late 2026, are a good example. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 134 | Its small Haiku model costs one dollar per million input tokens. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 135 | Output costs five. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 136 | Its larger Opus model costs fifteen dollars in, and seventy-five out. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 137 | OpenAI's list shows an even wider gap. | analysis | partial | [OpenAI](https://openai.com/api/pricing/); [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 138 | Its most capable model costs 80 times more per input token than its most efficient one. | claim | direct | [OpenAI](https://openai.com/api/pricing/) |
| 139 | There are hidden costs too. | transition | partial | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them) |
| 140 | Some models "reason" before answering. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them) |
| 141 | OpenAI and Google say those thinking tokens are not shown, but are billed as output. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them); [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens); [Google AI for Developers](https://ai.google.dev/gemini-api/docs/pricing) |
| 142 | So a short answer can cost more than it looks. | claim | direct | [OpenAI Help Center](https://help.openai.com/en/articles/4936856-what-are-tokens-and-how-to-count-them); [Google AI for Developers](https://ai.google.dev/gemini-api/docs/pricing) |
| 143 | There are also discounts. | transition | none |  |
| 144 | Reusing the same long instructions is called prompt caching. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 145 | Anthropic charges cached reads at one-tenth the normal input price on most models. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 146 | Google advertises its batch service, for non-urgent work, at a 50 per cent cost reduction. | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/pricing) |
| 147 | Prices move. | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/pricing) |
| 148 | Google's own price page showed its flagship model's prices doubling from 1 December 2026. | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/pricing) |
| 149 | Location matters as well. | transition | none |  |
| 150 | Anthropic charges 1.1 times the price for US-only processing on its newer models. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 151 | That brings us to the region. | transition | none |  |
| 152 | Running a model to get answers is called inference. | claim | none |  |
| 153 | On 19 October 2026, Emirates NBD and OpenAI made an announcement. | claim | direct | [Emirates NBD](https://emiratesnbd.com/en/media-center/emirates-nbd-becomes-first-mena-bank-to-harness) |
| 154 | The bank would be the first in the Middle East and North Africa to run GPT models on inference infrastructure inside the UAE. | claim | direct | [Emirates NBD](https://emiratesnbd.com/en/media-center/emirates-nbd-becomes-first-mena-bank-to-harness) |
| 155 | The bank plans to use them for customer service, risk and compliance, workflow automation and staff productivity. | claim | direct | [Emirates NBD](https://emiratesnbd.com/en/media-center/emirates-nbd-becomes-first-mena-bank-to-harness) |
| 156 | It says running inside the UAE supports data residency, privacy and operational resilience. | claim | direct | [Emirates NBD](https://emiratesnbd.com/en/media-center/emirates-nbd-becomes-first-mena-bank-to-harness) |
| 157 | In November 2026, CNBC reported OpenAI signed four Abu Dhabi agreements. | claim | direct | [CNBC](https://www.cnbc.com/2026/11/02/openai-abu-dhabi-ai-deals.html) |
| 158 | They include deploying its technology across the energy company ADNOC's operations. | claim | direct | [CNBC](https://www.cnbc.com/2026/11/02/openai-abu-dhabi-ai-deals.html) |
| 159 | They also include a government initiative to turn policies and regulations into machine-readable form. | claim | direct | [CNBC](https://www.cnbc.com/2026/11/02/openai-abu-dhabi-ai-deals.html) |
| 160 | So the questions a CIO asks have changed. | analysis | none |  |
| 161 | Which size? | transition | none |  |
| 162 | Where does it run? | transition | none |  |
| 163 | And what does it cost per million tokens? | transition | none |  |
| 164 | This next part is my personal view, not my employer's, and nothing here is investment advice. | transition | none |  |
| 165 | I feel proud seeing Falcon from Abu Dhabi, Turkish models from Turkcell and Trendyol, and InkubaLM for African languages. | analysis | partial | [Technology Innovation Institute (TII), Abu Dhabi](https://tii.ae/news/falcon-3-uaes-technology-innovation-institute-launches-worlds-most-powerful-small-ai-models); [Turkcell (Hugging Face)](https://huggingface.co/TURKCELL/Turkcell-LLM-7b-v1); [Trendyol (Hugging Face)](https://huggingface.co/Trendyol/Trendyol-LLM-8B-T1/raw/main/README.md); [Lelapa AI](http://lelapa.ai/blog/inkubalm-small-language-model) |
| 166 | To me, they show builders here thinking about their own languages and their own costs. | analysis | partial | [Technology Innovation Institute (TII), Abu Dhabi](https://tii.ae/news/falcon-3-uaes-technology-innovation-institute-launches-worlds-most-powerful-small-ai-models); [Turkcell (Hugging Face)](https://huggingface.co/TURKCELL/Turkcell-LLM-7b-v1); [Trendyol (Hugging Face)](https://huggingface.co/Trendyol/Trendyol-LLM-8B-T1/raw/main/README.md); [Lelapa AI](http://lelapa.ai/blog/inkubalm-small-language-model); [Lelapa AI](https://lelapa.ai/blog/africas-first-slm-gets-even-smaller) |
| 167 | In my view, the token count of your own documents tells you more than any price list. | analysis | partial | [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 168 | Teams I've seen compare their Arabic, Turkish, Swahili and English samples across models, and try smaller models first. | claim | none |  |
| 169 | And where the model runs is now part of the conversation. | analysis | partial | [Emirates NBD](https://emiratesnbd.com/en/media-center/emirates-nbd-becomes-first-mena-bank-to-harness); [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 170 | My question for you: in your organisation, who actually owns the token bill? | transition | none |  |
| 171 | Three things to remember. | transition | none |  |
| 172 | One: a language model predicts the next token. | claim | direct | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 173 | It can sound right and still be wrong. | analysis | partial | [Google for Developers](https://developers.google.com/machine-learning/crash-course/llm/transformers) |
| 174 | Two: tokens are the unit you pay for. | claim | direct | [Google AI for Developers](https://ai.google.dev/gemini-api/docs/tokens); [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 175 | The same text becomes different token counts on different models and in different languages. | claim | direct | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing); [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 176 | So the price per token only means something once you know your own token count. | analysis | partial | [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing); [arXiv (Petrov et al.), NeurIPS 2023](https://arxiv.org/abs/2305.15425) |
| 177 | Three: parameters are a specification, not a score. | analysis | partial | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 178 | Smaller, well-trained models can beat giants. | claim | direct | [arXiv (Hoffmann et al.)](https://arxiv.org/abs/2203.15556) |
| 179 | The context window is working memory, and filling it has a cost. | claim | partial | [Anthropic (Claude API docs)](https://docs.anthropic.com/en/docs/build-with-claude/context-windows); [Anthropic](https://docs.anthropic.com/en/docs/about-claude/pricing) |
| 180 | Next in AI Explained: training versus inference, and why running AI costs so much. | transition | none |  |
| 181 | If this helped, please like the video, then subscribe and tell me in the comments what you want explained next. | greeting | none |  |
