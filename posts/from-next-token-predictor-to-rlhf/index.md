---
title: "Reinforcement Learning in Language Models"
date: "2026-12-25"
tags: [llm, rlhf, reinforcement-learning, ppo]
---

<style>
.post-body figure svg{max-width:100%;height:auto}
.post-body figcaption{text-align:center;color:var(--muted);font-size:.9rem;margin-top:8px}
.post-body table.num td,.post-body table.num th{text-align:right;font-family:var(--mono);font-size:.82rem}
.post-body table.num td:first-child,.post-body table.num th:first-child{text-align:left}
</style>

**Language modeling is the task of learning how likely words are to appear together in a particular order.**

Let's assume we have built a good language model. Let's say it is slightly different from a next-word predictor: our language model can tell us how likely it is that a given sentence is a correct sentence.

- I drink coffee every morning.
- I drink furniture every morning.
- Morning every coffee drink I.

A good language model will give a high probability to the first sentence and a low probability to the second and third. The second sentence is grammatically correct, but it does not make sense, or we can say that it is very unlikely to appear in the training data we take from the internet. The third one is not even grammatical.

So a good language model has some understanding of which words appear together, and in which order.

## From sentences to next tokens

If we define language modeling as the ability to tell whether a sentence is likely to come from the language or not, we can frame the problem a little differently.

Suppose we want to test how likely the sentence "I love coffee" is. We can break this into three smaller questions:

1. How likely is a sentence to start with "I"?
2. Given "I", how likely is "love" to come next?
3. Given "I love", how likely is "coffee" to come next?

Using the chain rule of probability,

\[
P(\text{I love coffee}) = P(\text{I}) \times P(\text{love} \mid \text{I}) \times P(\text{coffee} \mid \text{I love})
\]

Each term on the right is a next-token prediction, while the left side is the probability of the entire sequence. So if we know the probability of the next token, we can model the probability of entire sequences of text.

This is the fundamental idea behind modern large language models: they are all next-token predictors. The idea goes back well before GPT. In 2003, [Bengio and colleagues](https://www.jmlr.org/papers/volume3/bengio03a/bengio03a.pdf) trained a neural network to predict the next word from a fixed number of previous words.

Your favourite GPT 6.3 is also a next-token predictor. But now we have two questions. How can we build our own next-token predictor? And how can we make a next-token predictor helpful?

## First question: how do we build a next-token predictor?

We can train a next-token predictor using **self-supervised learning**. Let's say we collect a large amount of text from the internet. For simplicity, let's assume we download all the English articles from Wikipedia.

We then tokenize the text and use it to create training examples for next-token prediction. The nice thing about this approach is that we don't need anyone to manually label our data. The next token in the text itself serves as the correct label.

We can now take a Transformer-based model and train it to assign a high probability to the actual next token that appears in our training data, given all the preceding tokens within its context window. The loss we use is the **cross-entropy loss**: for each position \(t\), we look at the probability the model gave to the true next token \(x_t\), and take its negative log.

\[
\mathcal{L}_{\text{LM}} = -\frac{1}{T}\sum_{t=1}^{T} \log P_\theta(x_t \mid x_1, \dots, x_{t-1})
\]

By minimizing this loss, we gradually improve the model's ability to predict the next token. Given enough data, model capacity and computation, we get a good next-token predictor.

This is called **pre-training**.

## Second question: how do we make it do useful things?

Let's say it's early 2018. The first GPT paper hasn't come out yet, and I have a very ambitious name for a very simple website.

You go to **answereverything.com**, type in a factual question, and get an answer.

> What is the capital of Croatia?

I already have a language model, so the backend should be pretty simple. I send it the question, pick a token from the probabilities it gives me, append that token to the question, and repeat.

I'll stop when the model generates a special end-of-sequence token, `<eos>`. Just in case it keeps going, I'll also stop once I've generated 100 words. My website can live with a 100-word limit. For this question, I only need one.

Here's how I imagine the first request going.

| Step | What the model sees | Next token |
|---|---|---|
| 1 | What is the capital of Croatia? | Zagreb |
| 2 | What is the capital of Croatia? **Zagreb** | . |
| 3 | What is the capital of Croatia? **Zagreb.** | `<eos>` |

I return "Zagreb." to the user. Easy enough.

Except when I try it, imagine I get this instead.

> What is the capital of France?

Great. Now I have two questions.

I try again and get this.

> A. Zagreb<br>
> B. Split<br>
> C. Dubrovnik<br>
> D. Rijeka

The answer is right there. Why is my website asking me to pick it?

## Did I ever tell the model to answer?

Think about where you might see "What is the capital of Croatia?" on the internet. On a geography worksheet, the next line might be another question. On a multiple-choice quiz, it might be four cities. On an answer sheet, it might be "Zagreb."

All three are reasonable ways to continue the text. I know which one I want because I know I'm building a question-answering website. **The model only sees the question.**

I don't know how often each format appeared in the training data. But I can test the idea by changing just a few words in my backend.

## What if I start the answer myself?

The user still types the same question. Before I send it to the model, I add one line.

```text
What is the capital of Croatia?
The answer to the above question is
```

Now "Zagreb" fits quite naturally. Another geography question would sound a little odd here.

I haven't taught the model anything new about Croatia. I've given it a better clue about what kind of text should come next. Of course, it could still confidently give me the wrong city.

When [GPT-2 (Language Models Are Unsupervised Multitask Learners, 2019)](https://cdn.openai.com/better-language-models/language_models_are_unsupervised_multitask_learners.pdf) came out, the authors used a similar trick for summarization. They added `TL;DR:` after an article to encourage the model to continue with a summary.

## What if I show it a few examples?

I can also change my backend to send something like this.

```text
Q: What is the capital of Nepal?
A: Kathmandu

Q: How many sides does a triangle have?
A: Three

Q: What is the capital of Croatia?
A:
```

Notice that my second example has nothing to do with geography. I'm trying to show the model a pattern: when I ask a question, give me a short, direct answer.

This is called **few-shot prompting**. The examples are part of the input. I haven't updated a single model parameter.

In 2020, the [GPT-3 paper (Language Models Are Few-Shot Learners)](https://arxiv.org/abs/2005.14165) showed how much this could help. On a question-answering benchmark called TriviaQA, GPT-3 answered 64.3% of questions correctly with no demonstrations, 68.0% with one, and 71.2% with a few.

A language model on its own is useful even without any of these tricks. It can make existing systems better by scoring their candidate outputs. A speech recognizer might not be able to tell "recognize speech" from "wreck a nice beach" by sound alone, but a language model knows which one people actually say. An OCR system might confuse "modern" with "rnodern", and the language model can tell which one is a real word in context.

That's encouraging for my website. But suppose the next user asks, "Why do we have seasons?" My examples have just encouraged the model to answer in as few words as possible. This user might appreciate a paragraph.

## Can we teach our model to follow instructions?

We have tried modifying our prompts to make our language model generate the response we want. We tried starting part of the answer ourselves, and we also tried putting a few examples in the prompt.

But can we do something better? Instead of modifying the prompt every time a user asks a question, can we modify the model itself so that it learns to follow our instructions? This is what all the models after GPT-3 that we know and talk to do, in different ways.

Let's recall how we trained our language model in the first place. We collected a large amount of text from the internet and trained our model to predict the next token.

What if we do exactly the same thing again, but this time we are more selective about the data we use for training?

Instead of collecting random text from the internet, let's create a dataset like this.

| Instruction | Desired response |
|---|---|
| What is the capital of Nepal? | Kathmandu. |
| Translate "Good morning" into French. | Bonjour. |
| What is 2 + 2? | 4 |
| Explain gravity in simple words. | Gravity is the force that pulls objects toward each other. |
| Is "I loved this movie" positive or negative? | Positive. |

We take our already pretrained language model and continue training it on this dataset.

Let's take one training example.

- **Instruction:** What is the capital of Nepal?
- **Desired response:** The capital of Nepal is Kathmandu.

Our training examples would look something like this, assuming each word is a single token for simplicity.

| Input to the model | Target next token |
|---|---|
| What is the capital of Nepal? | The |
| What is the capital of Nepal? The | capital |
| What is the capital of Nepal? The capital | of |
| What is the capital of Nepal? The capital of | Nepal |
| What is the capital of Nepal? The capital of Nepal | is |
| What is the capital of Nepal? The capital of Nepal is | Kathmandu |
| What is the capital of Nepal? The capital of Nepal is Kathmandu | . |
| What is the capital of Nepal? The capital of Nepal is Kathmandu. | `<eos>` |

Does this look familiar? We are still training a next-token predictor, with the same cross-entropy loss. In practice, we usually compute the loss only on the response tokens, because we want the model to learn how to answer, not how to write questions.

This is called **Supervised Fine-Tuning (SFT)**. When we fine-tune a model on a diverse collection of instructions and their responses, we call it **instruction tuning**.

## But did our model actually learn to follow instructions?

Suppose I train my model on thousands of question-answer pairs, and it becomes good at answering questions. How do I know whether it has learned to follow instructions, or has simply become good at answering questions?

There is an interesting paper that tries to answer exactly this question: [Finetuned Language Models Are Zero-Shot Learners (FLAN), 2021](https://arxiv.org/abs/2109.01652).

They collected 62 existing NLP datasets and grouped them into 12 task categories. They converted these datasets into natural language instructions and corresponding responses.

The interesting thing they did is that during training, they deliberately left out entire categories of tasks. Then they checked how the model performs on a task it has never seen before, given only a natural language instruction describing it. For example:

| Task | Used for instruction tuning | Used for evaluation |
|---|:---:|:---:|
| Translation | ✓ | |
| Summarization | ✓ | |
| Question answering | ✓ | |
| Sentiment classification | ✓ | |
| Natural language inference | | ✓ |

In the paper, they showed that their instruction-tuned model outperformed zero-shot GPT-3 on most of the unseen tasks they evaluated.

This suggests that the ability to follow instructions can generalize beyond the specific tasks used during instruction tuning.

## Isn't this already ChatGPT?

So at this point we have an LLM that is not just a next-token predictor, it can also follow our instructions, and we don't need any prompt tricks to make it work. Awesome. Isn't it already ChatGPT?

The answer is no. There is one more step.

Let's go back to our website, where we have replaced the old model with the instruction-tuned model described above.

Suppose a user asks:

> Explain gravity to a five-year-old.

Our instruction-tuned model could generate any of the following responses.

| Response | Generated text |
|---|---|
| A | Gravity is a fundamental interaction that causes mutual attraction between objects possessing mass. |
| B | Have you ever thrown a ball into the air? It always comes back down. That's because the Earth pulls it toward itself. We call that gravity! |
| C | Gravity is a force that attracts objects toward each other. |

All three responses are reasonably correct. However, I would prefer response B, because the user explicitly asked for an explanation suitable for a five-year-old.

Now, how do I teach my model that I prefer response B over responses A and C?

I could write thousands of ideal responses myself and continue supervised fine-tuning. But writing a good response is much harder and slower than simply recognizing which of two existing responses is better.

What if, instead of asking humans to write the ideal response, we let the model generate multiple responses and ask humans which one they prefer?

At this point, you might have noticed a problem with this approach. What if none of the responses generated by my model are good enough? I could still select the best one, but the best of five bad responses is still a bad response.

One way to address this is to first train our model on high-quality human-written responses through supervised fine-tuning. This increases the chance that at least some of the responses generated by our model will be good enough to choose from.

But what if, even after supervised fine-tuning, none of the generated responses are satisfactory? We can also include human-written responses alongside model-generated responses when collecting human preferences. This way, even if the model fails to generate a good response, the human evaluator still has a chance to pick a better, human-written one. This approach was used in the OpenAI paper [Learning to Summarize from Human Feedback (2020)](https://arxiv.org/abs/2009.01325).

## How do we turn human preferences into a training signal?

Now we ask the most interesting question.

Suppose I now have a dataset containing thousands of human preferences. How do I use this information to update the weights of my language model so that it becomes more likely to generate responses that I prefer?

There are multiple ways to do this. One approach, used in InstructGPT, is to train another neural network to predict human preferences. We call this network a **reward model**.

Once we have a reward model, we can let our language model generate responses, score those responses with the reward model, and use the scores to improve our language model through reinforcement learning.

<figure><svg viewBox="0 0 680 150" width="680" height="150" role="img" aria-label="Training pipeline: pre-training, then supervised fine-tuning, then reward modeling, then reinforcement learning." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><rect x="10" y="40" width="140" height="62" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="80" y="67" text-anchor="middle" style="fill:var(--ink);font:700 14px var(--sans)">Pre-training</text><text x="80" y="87" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">internet text</text><rect x="183" y="40" width="140" height="62" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="253" y="67" text-anchor="middle" style="fill:var(--ink);font:700 14px var(--sans)">SFT</text><text x="253" y="87" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">instruction, response</text><rect x="356" y="40" width="140" height="62" rx="8" style="fill:var(--surface);stroke:#33409E;stroke-width:1.6"/><text x="426" y="67" text-anchor="middle" style="fill:#33409E;font:700 14px var(--sans)">Reward model</text><text x="426" y="87" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">chosen vs rejected</text><rect x="529" y="40" width="140" height="62" rx="8" style="fill:var(--surface);stroke:#33409E;stroke-width:1.6"/><text x="599" y="67" text-anchor="middle" style="fill:#33409E;font:700 14px var(--sans)">RL (PPO)</text><text x="599" y="87" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">prompts only</text><line x1="150" y1="71" x2="178" y2="71" style="stroke:var(--muted);stroke-width:1.4"/><path d="M182,71 L174.8,74.5 L174.8,67.5 Z" style="fill:var(--muted)"/><line x1="323" y1="71" x2="351" y2="71" style="stroke:var(--muted);stroke-width:1.4"/><path d="M355,71 L347.8,74.5 L347.8,67.5 Z" style="fill:var(--muted)"/><line x1="496" y1="71" x2="524" y2="71" style="stroke:var(--muted);stroke-width:1.4"/><path d="M528,71 L520.8,74.5 L520.8,67.5 Z" style="fill:var(--muted)"/><text x="512" y="132" text-anchor="middle" style="fill:#33409E;font:400 12px var(--sans)">these two steps together are RLHF</text></svg><figcaption>The full pipeline. We have covered the first two boxes; the rest of this post is about the last two.</figcaption></figure>

## What do I mean by "train another neural network to predict human preferences"?

Let's say we have a neural network that takes a sequence of words as input and outputs a single number. We call this number the reward. For now, let's treat this neural network as a black box.

We have one simple requirement for this black box. Suppose we have two responses, A and B, to the same question, and a human prefers response A over response B. We want our black box to reflect this preference by assigning a higher reward to response A than to response B.

For example, let's say we have collected the following preference dataset.

| Prompt | Response A (chosen) | Response B (rejected) |
|---|---|---|
| What is the capital of Nepal? | Kathmandu. | New Delhi. |
| What is 2 + 2? | 4 | 5 |
| Translate "Hello" into French. | Bonjour. | Hola. |

Notice that humans never assign numerical scores to these responses. They simply tell us which one they prefer.

After training, we would expect our black box to behave something like this.

| Prompt | Response | Reward |
|---|---|---:|
| What is the capital of Nepal? | Kathmandu. | 5.2 |
| What is the capital of Nepal? | New Delhi. | −1.3 |
| What is 2 + 2? | 4 | 4.8 |
| What is 2 + 2? | 5 | −2.1 |
| Translate "Hello" into French. | Bonjour. | 3.7 |
| Translate "Hello" into French. | Hola. | 0.5 |

Notice that we pass only one response at a time to our reward model. We need two responses during training because we want to compare their rewards, but once the model is trained, we can use it to score a single response.

Now, why is this useful?

Imagine having to ask a human to evaluate every response our language model generates during reinforcement learning. This would be extremely expensive and slow.

Instead, we can collect human preferences beforehand and use them to train a neural network to mimic those preferences. Later, during reinforcement learning, whenever our language model generates a response, we can simply ask this neural network how good the response is.

## How do we train a reward model?

First, what is inside the black box? In InstructGPT, the reward model starts as a copy of our supervised fine-tuned (SFT) language model. We remove its language modeling head, the last layer that outputs a probability for every token in the vocabulary, and replace it with a linear layer that outputs a single number.

<figure><svg viewBox="0 0 680 200" width="680" height="200" role="img" aria-label="Reward model: prompt and response go into the Transformer copied from the SFT model, then a linear layer outputs one number, the reward." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><rect x="10" y="60" width="140" height="62" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="80" y="87" text-anchor="middle" style="fill:var(--ink);font:600 13px var(--sans)">prompt +</text><text x="80" y="105" text-anchor="middle" style="fill:var(--ink);font:600 13px var(--sans)">response</text><rect x="195" y="45" width="190" height="92" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="290" y="85" text-anchor="middle" style="fill:var(--ink);font:700 14px var(--sans)">Transformer</text><text x="290" y="105" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">copied from the SFT model</text><rect x="430" y="60" width="110" height="62" rx="8" style="fill:var(--surface);stroke:#33409E;stroke-width:1.6"/><text x="485" y="87" text-anchor="middle" style="fill:#33409E;font:700 13px var(--sans)">linear</text><text x="485" y="105" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">d → 1</text><text x="620" y="97" text-anchor="middle" style="fill:#33409E;font:700 18px var(--serif)">r</text><text x="620" y="117" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">one number</text><line x1="150" y1="91" x2="190" y2="91" style="stroke:var(--muted);stroke-width:1.4"/><path d="M194,91 L186.8,94.5 L186.8,87.5 Z" style="fill:var(--muted)"/><line x1="385" y1="91" x2="425" y2="91" style="stroke:var(--muted);stroke-width:1.4"/><path d="M429,91 L421.8,94.5 L421.8,87.5 Z" style="fill:var(--muted)"/><line x1="540" y1="91" x2="598" y2="91" style="stroke:var(--muted);stroke-width:1.4"/><path d="M602,91 L594.8,94.5 L594.8,87.5 Z" style="fill:var(--muted)"/><text x="485" y="165" text-anchor="middle" style="fill:var(--muted);font:400 12px var(--sans)">replaces the LM head (d → vocabulary size)</text><line x1="485" y1="128" x2="485" y2="150" style="stroke:var(--muted);stroke-width:1;stroke-dasharray:3 3"/></svg><figcaption>Same network as the language model, except the last layer outputs one score instead of a probability for every token.</figcaption></figure>

The idea behind training it is quite intuitive.

Let's take one example from our preference dataset. We pass the prompt along with response A to our reward model and get a reward \(r_A\). We then repeat the same process with response B and get a reward \(r_B\).

Since we already know that a human prefers A over B, we want:

\[
r_A > r_B \quad\text{or equivalently}\quad r_A - r_B > 0
\]

However, our reward model hasn't been trained yet. It might assign a higher reward to B than to A.

So, how do we design a loss function that encourages our model to assign higher rewards to responses that humans prefer?

Let's start by looking at the difference between the two rewards.

\[
d = r_A - r_B
\]

The larger this difference, the more strongly our model favors response A over response B. Can we express this preference as a probability?

We can do this by passing the reward difference through a sigmoid function.

\[
P(A \succ B) = \sigma(r_A - r_B) = \frac{1}{1 + e^{-(r_A - r_B)}}
\]

We interpret this as the predicted probability that a human would prefer response A over response B.

Let's see why this makes sense.

<table class="num">
<tr><th>r_A</th><th>r_B</th><th>r_A − r_B</th><th>P(A preferred)</th></tr>
<tr><td>1</td><td>5</td><td>−4</td><td>1.8%</td></tr>
<tr><td>1</td><td>3</td><td>−2</td><td>11.9%</td></tr>
<tr><td>2</td><td>2</td><td>0</td><td>50.0%</td></tr>
<tr><td>3</td><td>1</td><td>2</td><td>88.1%</td></tr>
<tr><td>5</td><td>1</td><td>4</td><td>98.2%</td></tr>
</table>

When both responses receive the same reward, our model predicts that a human is equally likely to prefer either response. As the reward for A increases relative to B, the predicted probability of preferring A approaches 1.

Now, remember that we already know from our training dataset that a human preferred A over B. So, naturally, we want our model to assign a high probability to that preference.

Our training objective becomes:

\[
\max_\theta \; \sigma(r_A - r_B)
\]

Instead of directly maximizing the raw probability, we maximize the log of the probability, like we do in other classification problems. One reason is that the log punishes the model much more when it is badly wrong. Look at what happens as the probability given to the human's choice goes toward 0.

<figure><svg viewBox="0 0 680 400" width="680" height="400" role="img" aria-label="Loss versus probability given to the human's choice. Minus log p shoots up as p goes to 0, while 1 minus p stays at most 1." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><line x1="80" y1="330" x2="630" y2="330" style="stroke:var(--muted);stroke-width:1.2"/><line x1="80" y1="40" x2="80" y2="330" style="stroke:var(--muted);stroke-width:1.2"/><g style="fill:var(--muted);font:400 11px var(--sans)"><text x="70" y="334" text-anchor="end">0</text><text x="70" y="274" text-anchor="end">1</text><text x="70" y="214" text-anchor="end">2</text><text x="70" y="154" text-anchor="end">3</text><text x="70" y="94" text-anchor="end">4</text><text x="80" y="348" text-anchor="middle">0</text><text x="215" y="348" text-anchor="middle">0.25</text><text x="350" y="348" text-anchor="middle">0.5</text><text x="485" y="348" text-anchor="middle">0.75</text><text x="620" y="348" text-anchor="middle">1</text></g><g style="stroke:var(--hair);stroke-width:1"><line x1="80" y1="270" x2="630" y2="270"/><line x1="80" y1="210" x2="630" y2="210"/><line x1="80" y1="150" x2="630" y2="150"/><line x1="80" y1="90" x2="630" y2="90"/></g><text x="355" y="376" text-anchor="middle" style="fill:var(--ink);font:400 12px var(--sans)">probability the model gives to the response the human chose</text><text x="30" y="185" text-anchor="middle" transform="rotate(-90 30 185)" style="fill:var(--ink);font:400 12px var(--sans)">loss</text><path d="M80,270 L620,330" style="fill:none;stroke:var(--muted);stroke-width:2;stroke-dasharray:6 4"/><path d="M85.4,53.7 L90.8,95.3 L96.2,119.6 L101.6,136.9 L107.0,150.3 L112.4,161.2 L117.8,170.4 L123.2,178.5 L128.6,185.5 L134.0,191.8 L139.4,197.6 L144.8,202.8 L150.2,207.6 L155.6,212.0 L161.0,216.2 L166.4,220.0 L171.8,223.7 L177.2,227.1 L182.6,230.4 L188.0,233.4 L193.4,236.4 L198.8,239.2 L204.2,241.8 L209.6,244.4 L215.0,246.8 L220.4,249.2 L225.8,251.4 L231.2,253.6 L236.6,255.7 L242.0,257.8 L247.4,259.7 L252.8,261.6 L258.2,263.5 L263.6,265.3 L269.0,267.0 L274.4,268.7 L279.8,270.3 L285.2,271.9 L290.6,273.5 L296.0,275.0 L301.4,276.5 L306.8,277.9 L312.2,279.4 L317.6,280.7 L323.0,282.1 L328.4,283.4 L333.8,284.7 L339.2,286.0 L344.6,287.2 L350.0,288.4 L355.4,289.6 L360.8,290.8 L366.2,291.9 L371.6,293.0 L377.0,294.1 L382.4,295.2 L387.8,296.3 L393.2,297.3 L398.6,298.3 L404.0,299.4 L409.4,300.3 L414.8,301.3 L420.2,302.3 L425.6,303.2 L431.0,304.2 L436.4,305.1 L441.8,306.0 L447.2,306.9 L452.6,307.7 L458.0,308.6 L463.4,309.5 L468.8,310.3 L474.2,311.1 L479.6,311.9 L485.0,312.7 L490.4,313.5 L495.8,314.3 L501.2,315.1 L506.6,315.9 L512.0,316.6 L517.4,317.4 L522.8,318.1 L528.2,318.8 L533.6,319.5 L539.0,320.2 L544.4,321.0 L549.8,321.6 L555.2,322.3 L560.6,323.0 L566.0,323.7 L571.4,324.3 L576.8,325.0 L582.2,325.6 L587.6,326.3 L593.0,326.9 L598.4,327.6 L603.8,328.2 L609.2,328.8 L614.6,329.4 L620.0,330.0" style="fill:none;stroke:#33409E;stroke-width:2.4"/><text x="128" y="70" style="fill:#33409E;font:600 13px var(--sans)">−log p : very wrong, very large loss</text><text x="100" y="298" style="fill:var(--muted);font:600 13px var(--sans)">1 − p : never more than 1</text></svg><figcaption>Both losses are 0 when the model is right. When the model is confidently wrong, 1 − p barely cares, but −log p grows without limit, so the gradient pushes hard exactly where the mistake is worst.</figcaption></figure>

\[
\max_\theta \; \log \sigma(r_A - r_B)
\]

Since maximizing a quantity is the same as minimizing its negative, we get our final loss function.

\[
\boxed{\mathcal{L} = -\log \sigma(r_A - r_B)}
\]

Let's check whether this loss function behaves the way we intended, by following one preference pair over a few training iterations.

<table class="num">
<tr><th>Iteration</th><th>Chosen reward</th><th>Rejected reward</th><th>Preference probability</th><th>Loss</th></tr>
<tr><td>1</td><td>−2</td><td>2</td><td>1.8%</td><td>4.018</td></tr>
<tr><td>2</td><td>−1</td><td>1</td><td>11.9%</td><td>2.127</td></tr>
<tr><td>3</td><td>0</td><td>0</td><td>50.0%</td><td>0.693</td></tr>
<tr><td>4</td><td>1</td><td>−1</td><td>88.1%</td><td>0.127</td></tr>
<tr><td>5</td><td>2</td><td>−2</td><td>98.2%</td><td>0.018</td></tr>
</table>

When our model strongly disagrees with the human preference, the loss is high. As its prediction becomes more consistent with the human preference, the loss approaches zero.

This is exactly the behavior we wanted.

<figure><svg viewBox="0 0 680 210" width="680" height="210" role="img" aria-label="Reward model training: prompt plus chosen and prompt plus rejected go through the same reward model, giving r chosen and r rejected, which go into the loss minus log sigma of their difference." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><rect x="10" y="30" width="160" height="54" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="90" y="62" text-anchor="middle" style="fill:var(--ink);font:600 13px var(--sans)">prompt + chosen</text><rect x="10" y="126" width="160" height="54" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="90" y="158" text-anchor="middle" style="fill:var(--ink);font:600 13px var(--sans)">prompt + rejected</text><rect x="215" y="30" width="140" height="150" rx="8" style="fill:var(--surface);stroke:#33409E;stroke-width:1.6"/><text x="285" y="100" text-anchor="middle" style="fill:#33409E;font:700 14px var(--sans)">reward model</text><text x="285" y="118" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">same weights</text><line x1="170" y1="57" x2="210" y2="57" style="stroke:var(--muted);stroke-width:1.4"/><path d="M214,57 L206.8,60.5 L206.8,53.5 Z" style="fill:var(--muted)"/><line x1="170" y1="153" x2="210" y2="153" style="stroke:var(--muted);stroke-width:1.4"/><path d="M214,153 L206.8,156.5 L206.8,149.5 Z" style="fill:var(--muted)"/><line x1="355" y1="57" x2="440" y2="57" style="stroke:var(--muted);stroke-width:1.4"/><path d="M444,57 L436.8,60.5 L436.8,53.5 Z" style="fill:var(--muted)"/><line x1="355" y1="153" x2="440" y2="153" style="stroke:var(--muted);stroke-width:1.4"/><path d="M444,153 L436.8,156.5 L436.8,149.5 Z" style="fill:var(--muted)"/><text x="398" y="49" text-anchor="middle" style="fill:var(--ink);font:400 12px var(--serif)">r_chosen</text><text x="398" y="145" text-anchor="middle" style="fill:var(--ink);font:400 12px var(--serif)">r_rejected</text><rect x="448" y="30" width="222" height="150" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="559" y="101" text-anchor="middle" style="fill:var(--ink);font:600 14px var(--serif)">−log σ(r_chosen − r_rejected)</text><text x="559" y="122" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">loss</text></svg><figcaption>One training step. Both responses go through the same network; only the difference of their scores matters.</figcaption></figure>

Here is what the training loop would look like in Python pseudocode.

```python
for batch in preference_dataset:
    prompt = batch["prompt"]
    chosen = batch["chosen"]
    rejected = batch["rejected"]

    # Score both responses with the same reward model
    r_chosen = reward_model(prompt, chosen)
    r_rejected = reward_model(prompt, rejected)

    # Preference loss
    loss = -log(sigmoid(r_chosen - r_rejected)).mean()

    # Update the reward model's weights
    optimizer.zero_grad()
    loss.backward()
    optimizer.step()
```

One interesting thing to notice here is that we have trained a neural network to assign numerical rewards to responses without ever telling it what those numbers should be. All we told it was which response we preferred. And we haven't used reinforcement learning yet. Everything we have done so far is supervised learning.

## Using the reward model

Let's come back to our website, answereverything.com. We now have two models working for us. One generates an answer to the user's question, and the other evaluates how good that answer is.

Suppose our website has been running for a few months, and we have collected thousands of questions from our users. We can use these questions as our prompt dataset for reinforcement learning.

Interestingly, we don't need answers to any of these questions in our dataset.

Let's take one question from our dataset.

> **User:** I am learning Python. What is the difference between a list and a tuple? Explain with a simple example.

### Step 1. Generate a response

We pass this question to our supervised fine-tuned language model. Suppose it generates the following response.

> Lists are mutable, whereas tuples are immutable. Both are ordered collections of heterogeneous objects.

### Step 2. Evaluate the response

We pass the original question along with the generated response to our reward model. Suppose our reward model gives it a reward of **3.2**.

The answer is technically correct. However, the user is a beginner, and the model hasn't given the simple example the user explicitly asked for.

Now, let's imagine some other responses our language model could have generated through sampling.

| Generated response | Reward |
|---|---|
| Lists are mutable, whereas tuples are immutable. Both are ordered collections of heterogeneous objects. | 3.2 |
| Lists use square brackets, and tuples use parentheses. | 2.5 |
| You can change a list after creating it, but you cannot change the elements of a tuple. For example, if `a = [1, 2]`, then `a[0] = 5` works. However, if `a = (1, 2)`, the same operation raises an error. | 8.9 |
| Lists and tuples are essentially the same thing. | 0.7 |

*The rewards are hypothetical and illustrate what a well-trained reward model might predict.*

### Step 3. Improve the language model

Intuitively, we want to update the weights of our language model so that, the next time it sees a similar question, it becomes more likely to generate responses like the third one.

Notice that we never provided the correct answer to this question during reinforcement learning. Our language model generated the responses itself, and our reward model provided the feedback.

But now we have an interesting problem.

Suppose our language model generates the first response and receives a reward of 3.2. **What exactly are we supposed to do with this number?**

- Is 3.2 a good reward or a bad reward?
- Should we increase or decrease the probability of generating this response?
- If the response contains 30 tokens, which of those tokens should receive credit or blame?
- Can we simply define our loss as the negative of the reward and do backpropagation?

This is where reinforcement learning comes in.

## Is 3.2 a good reward or a bad reward?

Let's take the first question and use an even simpler example.

> What is the capital of Nepal?

Our language model generates the following response.

> The capital of Nepal is London.

We pass this response along with the original question to our reward model and, again, receive a reward of 3.2.

Intuitively, we want to increase the probability of generating responses that receive high rewards and decrease the probability of generating responses that receive low rewards. But how do we know whether 3.2 is high or low?

Remember that when we trained our reward model, we never told it to give positive rewards to good responses and negative rewards to bad responses. We only trained it to give higher rewards to responses that humans preferred. Only the difference between two rewards was ever used.

So, it is entirely possible that our reward model behaves something like this.

| Generated response | Reward |
|---|---|
| The capital of Nepal is Kathmandu. | 9.5 |
| The capital of Nepal is Pokhara. | 5.5 |
| The capital of Nepal is Delhi. | 4.3 |
| The capital of Nepal is London. | 3.2 |
| I don't know. | 2.5 |

Notice that all the responses receive positive rewards, even though most of them are incorrect.

What if, instead of looking at the reward alone, we compare it with the reward we would normally expect from our language model for this particular question?

Suppose we expect our language model to receive a reward of 5 on average.

<table class="num">
<tr><th>Generated answer</th><th>Actual reward</th><th>Expected reward</th><th>Difference</th></tr>
<tr><td>Kathmandu</td><td>9.5</td><td>5</td><td>+4.5</td></tr>
<tr><td>Pokhara</td><td>5.5</td><td>5</td><td>+0.5</td></tr>
<tr><td>Delhi</td><td>4.3</td><td>5</td><td>−0.7</td></tr>
<tr><td>London</td><td>3.2</td><td>5</td><td>−1.8</td></tr>
<tr><td>I don't know</td><td>2.5</td><td>5</td><td>−2.5</td></tr>
</table>

Now we have something more useful. We know whether our language model did better or worse than expected.

In reinforcement learning, we call this difference an **advantage estimate**.

\[
\text{Advantage} = \text{Actual return} - \text{Expected return}
\]

We can use it to encourage actions that did better than expected and discourage those that did worse than expected.

You might have noticed that Pokhara still gets a positive advantage despite being wrong. This shows an important limitation of our approach. We are optimizing for the reward given by our reward model, and how useful that is depends on how well our reward model captures what we actually want.

## But where do we get the expected reward from?

We could generate multiple responses to the same question, score each of them with our reward model, and take their average.

But we can also train another neural network to predict this expected reward. This is exactly what a **value model**, also known as a **critic**, does.

Let's say our language model is in the middle of generating a response. Given everything it has generated so far, we want our critic to answer the following question.

> If our language model continues generating from this point, how much reward can we expect to receive?

For example, let's look at some hypothetical predictions from our critic.

| Input to the critic | Predicted expected return |
|---|---|
| What is the capital of Nepal? | 5.0 |
| What is the capital of Nepal? The | 5.1 |
| What is the capital of Nepal? The capital | 5.2 |
| What is the capital of Nepal? The capital of Nepal is | 5.5 |
| What is the capital of Nepal? The capital of Nepal is Kathmandu | 9.3 |
| What is the capital of Nepal? The capital of Nepal is London | 3.1 |

Notice how the expected reward changes as the model generates more tokens. Once the model generates "Kathmandu", the critic can be much more confident that the completed response will receive a high reward. This also answers our credit question from earlier: the token where the prediction jumps up or down is the token that deserves the credit or the blame.

## How do we train the critic?

Just like our reward model, a critic is a neural network that takes a sequence of tokens as input and outputs a single number. The difference lies in what this number means.

| | Reward model | Critic (value model) |
|---|---|---|
| Input | Prompt + completed response | Prompt + tokens generated so far |
| Output | Reward | Expected future return |
| Question it answers | How good was the response? | Given what we have generated so far, how much reward can we expect? |

Let's say we ask our language model, "What is the capital of Nepal?"

Before our language model generates a response, our critic predicts that we will receive a reward of 5. Our language model then generates "The capital of Nepal is Kathmandu," and our reward model gives it a reward of 9.5.

We can now compare what our critic predicted with what we actually received, and use this difference to update its weights.

For simplicity, let's assume we use the final reward as the training target for every intermediate state.

<table class="num">
<tr><th>Input to critic</th><th>Predicted reward</th><th>Training target</th></tr>
<tr><td>Prompt</td><td>5.0</td><td>9.5</td></tr>
<tr><td>Prompt + The</td><td>5.1</td><td>9.5</td></tr>
<tr><td>Prompt + The capital</td><td>5.2</td><td>9.5</td></tr>
<tr><td>Prompt + The capital of Nepal is</td><td>5.5</td><td>9.5</td></tr>
<tr><td>Prompt + The capital of Nepal is Kathmandu</td><td>9.3</td><td>9.5</td></tr>
</table>

We can train our critic by minimizing the mean squared error between its predictions \(V_\phi(s_t)\) and the observed returns \(G_t\).

\[
\mathcal{L}_{\text{critic}} = \frac{1}{T}\sum_{t=1}^{T}\left(V_\phi(s_t) - G_t\right)^2
\]

As we repeat this process over many generated responses, our critic learns to estimate how much reward we can expect at different stages of generation.

*In practice, PPO usually combines observed rewards with the critic's own predictions to build the training targets.*

## Putting everything together using PPO

We now have almost everything we need to understand how reinforcement learning was used in the original ChatGPT training pipeline.

OpenAI used an algorithm called **Proximal Policy Optimization (PPO)**, introduced by Schulman et al. in 2017. The original ChatGPT was trained with an RLHF approach similar to InstructGPT, with some differences in how the training data was collected ([OpenAI](https://openai.com/index/chatgpt/)).

Before we continue, let's introduce a few terms from reinforcement learning. You will notice that we already know most of them.

| Reinforcement learning term | What it means in our case |
|---|---|
| Agent | Our language model |
| State | Prompt and previously generated tokens |
| Action | Selecting the next token |
| Policy | Probability distribution over the next token |
| Reward | Score given by our reward model |
| Value function | Expected future return predicted by our critic |
| Advantage | How much better or worse we did than expected |

Interestingly, the language model we have been calling a next-token predictor throughout this blog is what we call a **policy** in reinforcement learning.

In the PPO-based RLHF setup described in the InstructGPT paper, four models are involved during reinforcement learning.

| Model | Responsibility | Updated during training? |
|---|---|---|
| Policy model | Generates responses | Yes |
| Reward model | Scores generated responses | No |
| Value model | Predicts expected future returns | Yes |
| Reference model | Remembers how the original SFT model behaved | No |

We haven't discussed the reference model yet. It is simply a frozen copy of our supervised fine-tuned language model. We use it to penalize our policy if it starts drifting too far from its original behavior while trying to maximize the reward. Without it, the policy can find strange text that the reward model happens to love but no human would. This is done with a KL divergence penalty ([Ziegler et al., 2019](https://arxiv.org/abs/1909.08593)).

Here is one round of training:

1. Take a batch of prompts from our prompt dataset.
2. The **policy** generates a response for each prompt.
3. The **reward model** scores each full response.
4. The **reference model** looks at the same response. If the policy now gives its tokens a very different probability than the SFT model would, we subtract a small KL penalty from the reward.
5. The **critic** predicts the expected return at every token. Comparing these predictions with the reward gives an advantage for every token.
6. Update the **policy** so that tokens with positive advantage become more likely and tokens with negative advantage become less likely, using PPO's clipped objective (below).
7. Update the **critic** with the mean squared error loss from the previous section.

<figure><svg viewBox="0 0 680 330" width="680" height="330" role="img" aria-label="One PPO round: prompts go to the policy, which generates a response. The reward model, reference model and critic all look at the response. Reward minus KL penalty and the critic's values give advantages, which update the policy and critic." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><rect x="10" y="40" width="110" height="54" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="65" y="72" text-anchor="middle" style="fill:var(--ink);font:600 13px var(--sans)">prompts</text><rect x="160" y="40" width="130" height="54" rx="8" style="fill:var(--surface);stroke:#33409E;stroke-width:1.6"/><text x="225" y="64" text-anchor="middle" style="fill:#33409E;font:700 14px var(--sans)">policy</text><text x="225" y="81" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">trained</text><rect x="330" y="40" width="110" height="54" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="385" y="72" text-anchor="middle" style="fill:var(--ink);font:600 13px var(--sans)">response</text><line x1="120" y1="67" x2="155" y2="67" style="stroke:var(--muted);stroke-width:1.4"/><path d="M159,67 L151.8,70.5 L151.8,63.5 Z" style="fill:var(--muted)"/><line x1="290" y1="67" x2="325" y2="67" style="stroke:var(--muted);stroke-width:1.4"/><path d="M329,67 L321.8,70.5 L321.8,63.5 Z" style="fill:var(--muted)"/><rect x="500" y="10" width="170" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="585" y="31" text-anchor="middle" style="fill:var(--ink);font:700 13px var(--sans)">reward model</text><text x="585" y="47" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">frozen · gives r</text><rect x="500" y="72" width="170" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="585" y="93" text-anchor="middle" style="fill:var(--ink);font:700 13px var(--sans)">reference model</text><text x="585" y="109" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">frozen · gives KL penalty</text><rect x="500" y="134" width="170" height="46" rx="8" style="fill:var(--surface);stroke:#33409E;stroke-width:1.6"/><text x="585" y="155" text-anchor="middle" style="fill:#33409E;font:700 13px var(--sans)">critic</text><text x="585" y="171" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">trained · gives V(s_t)</text><line x1="440" y1="67" x2="495" y2="33" style="stroke:var(--muted);stroke-width:1.4"/><path d="M499,31 L494.6,37.6 L491.0,31.6 Z" style="fill:var(--muted)"/><line x1="440" y1="67" x2="495" y2="93" style="stroke:var(--muted);stroke-width:1.4"/><path d="M499,95 L491.0,95.1 L494.0,88.7 Z" style="fill:var(--muted)"/><line x1="440" y1="67" x2="495" y2="155" style="stroke:var(--muted);stroke-width:1.4"/><path d="M497,159 L490.3,154.6 L496.2,150.9 Z" style="fill:var(--muted)"/><rect x="420" y="236" width="250" height="60" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="545" y="261" text-anchor="middle" style="fill:var(--ink);font:700 13px var(--sans)">advantage per token</text><text x="545" y="280" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">(reward − KL penalty) vs critic's prediction</text><line x1="585" y1="180" x2="585" y2="231" style="stroke:var(--muted);stroke-width:1.4"/><path d="M585,235 L581.5,227.8 L588.5,227.8 Z" style="fill:var(--muted)"/><rect x="130" y="236" width="220" height="60" rx="8" style="fill:var(--surface);stroke:#33409E;stroke-width:1.6"/><text x="240" y="261" text-anchor="middle" style="fill:#33409E;font:700 13px var(--sans)">PPO update</text><text x="240" y="280" text-anchor="middle" style="fill:var(--muted);font:400 11px var(--sans)">policy (clipped) + critic (MSE)</text><line x1="420" y1="266" x2="355" y2="266" style="stroke:var(--muted);stroke-width:1.4"/><path d="M351,266 L358.2,262.5 L358.2,269.5 Z" style="fill:var(--muted)"/><line x1="225" y1="236" x2="225" y2="99" style="stroke:#33409E;stroke-width:1.6;stroke-dasharray:5 4"/><path d="M225,95 L228.5,102.2 L221.5,102.2 Z" style="fill:#33409E"/><text x="232" y="170" style="fill:#33409E;font:400 12px var(--sans)">new weights,</text><text x="232" y="186" style="fill:#33409E;font:400 12px var(--sans)">next batch</text></svg><figcaption>One round of PPO-based RLHF. Only the policy and the critic are trained; the reward and reference models stay frozen.</figcaption></figure>

We repeat this process over many batches of prompts.

While our language model learns to generate responses that receive higher rewards, our critic at the same time learns to make better predictions about how much reward we should expect.

For those interested in the mathematics, the clipped policy objective that PPO maximizes is:

\[
\boxed{L^{\text{CLIP}}(\theta) = \mathbb{E}_t\left[\min\left(r_t(\theta)\hat{A}_t,\ \operatorname{clip}\left(r_t(\theta), 1-\epsilon, 1+\epsilon\right)\hat{A}_t\right)\right]}
\]

where

\[
r_t(\theta) = \frac{\pi_\theta(a_t \mid s_t)}{\pi_{\theta_{\text{old}}}(a_t \mid s_t)}
\]

| Term | Meaning |
|---|---|
| \(\pi_\theta\) | Current policy |
| \(\pi_{\theta_{\text{old}}}\) | Policy that generated the training responses |
| \(r_t(\theta)\) | Ratio of the new and old probabilities of the sampled token |
| \(\hat{A}_t\) | Estimated advantage of selecting that token |
| \(\epsilon\) | Hyperparameter controlling the clipping (often 0.2) |

The intuition behind this equation is fairly simple. We want to increase the probability of actions with positive advantages and decrease the probability of actions with negative advantages. However, we also want to avoid making very large changes to our policy in a single update. PPO's clipping limits the incentive for such changes: once the new probability has moved more than \(\epsilon\) away from the old one, there is no extra reward for pushing it further.

I will leave the mathematical derivation of PPO and the details of advantage estimation for another blog.

## Coming back to our original question

We started this blog with a simple question: how do we turn a next-token predictor into a helpful assistant?

Let's summarize what we have done.

| Training stage | What we are trying to learn |
|---|---|
| Pre-training | What token is likely to come next? |
| Supervised fine-tuning | Given an instruction, how should I respond? |
| Reward modeling | Given two responses, which one would a human prefer? |
| Reinforcement learning | How can I generate responses that humans are more likely to prefer? |

This entire process of learning a reward function from human feedback and using reinforcement learning to improve our language model is called **Reinforcement Learning from Human Feedback (RLHF)**.

One thing I find particularly interesting about this whole process is that, even after going through all these stages of training, our language model is still doing exactly what we discussed at the beginning of this blog.

It predicts the next token, appends it to the existing sequence, and repeats the process.

**What has changed is the probability distribution it has learned over which token should come next.**

## References

- Yoshua Bengio, Réjean Ducharme, Pascal Vincent, Christian Jauvin. [A Neural Probabilistic Language Model](https://www.jmlr.org/papers/volume3/bengio03a/bengio03a.pdf), 2003.
- Alec Radford et al. [Language Models Are Unsupervised Multitask Learners](https://cdn.openai.com/better-language-models/language_models_are_unsupervised_multitask_learners.pdf), 2019.
- Tom Brown et al. [Language Models Are Few-Shot Learners](https://arxiv.org/abs/2005.14165), 2020.
- Jason Wei et al. [Finetuned Language Models Are Zero-Shot Learners](https://arxiv.org/abs/2109.01652), 2021.
- Daniel Ziegler et al. [Fine-Tuning Language Models from Human Preferences](https://arxiv.org/abs/1909.08593), 2019.
- Nisan Stiennon et al. [Learning to Summarize from Human Feedback](https://arxiv.org/abs/2009.01325), 2020.
- John Schulman et al. [Proximal Policy Optimization Algorithms](https://arxiv.org/abs/1707.06347), 2017.
- Long Ouyang et al. [Training Language Models to Follow Instructions with Human Feedback](https://arxiv.org/abs/2203.02155), 2022.
