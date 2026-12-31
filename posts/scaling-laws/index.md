---
title: "Scaling Laws"
date: "2026-12-30"
tags: [llm, scaling-laws, pre-training, chinchilla]
---

<style>
.post-body figure svg{max-width:100%;height:auto}
.post-body figcaption{text-align:center;color:var(--muted);font-size:.9rem;margin-top:8px}
</style>

Suppose I start an AI company and raise <span>$</span>1 billion. My goal is simple: train the best large language model I can with this money.

To keep things simple, here are my assumptions: I will use a Transformer architecture, and I have as much high-quality training data as I need. So data is not my limit, compute is.

Now I have a few questions:

- How big should my model be?
- How many tokens should I train it on?
- Should I train a smaller model for longer, or a bigger model for a shorter time?
- How do I answer these questions *without* spending my <span>$</span>1 billion on trial and error?

Scaling laws try to answer these questions. These are my notes on how I understand them.

## How much compute do I have?

We rent GPUs by the hour, and each GPU-hour gives a fixed number of floating-point operations (FLOPs). So my <span>$</span>1 billion becomes a fixed compute budget \(C\). It does not matter if I rent a few GPUs for a long time or many GPUs for a short time. The total number of FLOPs I can buy is the same:

\[
C = \text{Budget} \times \text{FLOPs per dollar}
\]

Now I need to connect this compute budget \(C\) to the model. Let's say the model has \(N\) parameters and we train it on \(D\) tokens. For a standard Transformer, where every parameter is used for every token, the training compute is roughly:

\[
\boxed{C \approx 6ND}
\]

Where does the 6 come from? When the model processes one token, that token goes through every parameter in the model.

- **Forward pass (about 2 operations per parameter):** to make a prediction, each weight does about 1 multiplication and 1 addition.
- **Backward pass (about 4 operations per parameter):** to learn from the error, the model does about twice as much work. It calculates the gradient for each weight and sends the error back to earlier layers.

So one token needs about 6 FLOPs per parameter, or \(6N\) FLOPs for the whole model. We do this for all \(D\) tokens, so we get \(C \approx 6ND\).

## How should I spend a fixed budget?

Suppose my compute budget is \(C = 6 \times 10^{21}\) FLOPs. If I rearrange the formula:

\[
D = \frac{C}{6N}
\]

With the same budget, I can make very different choices. In the table below, each row is one option. If I pick a model size \(N\), the formula tells me how many tokens \(D\) I can afford. The last column is the same for every row, because every option uses the full \(6 \times 10^{21}\) FLOPs:

| Model parameters (\(N\)) | Training tokens (\(D\)) | Compute (\(C\)) |
|---|---|---|
| 1B | 1T | Same |
| 2B | 500B | Same |
| 5B | 200B | Same |
| 10B | 100B | Same |
| 20B | 50B | Same |
| 50B | 20B | Same |

Going down the table, the model gets bigger and the number of tokens gets smaller. When \(N\) doubles, \(D\) is cut in half, so \(N \times D\) stays the same.

This is the trade-off:

- A **smaller model** is cheap for each token, so I can train it on much more data.
- A **larger model** can learn more complex patterns, but each token costs more, so it sees much less data.

Which one gets the lowest validation loss? (Validation loss is how wrong the model is on text it did not see during training. Lower is better.) I could train all six and compare them, but each one uses my whole budget. I can only do it once.

## What did the OpenAI scaling law paper find?

Before 2020, a lot of research focused on small changes to the architecture: wider layers, more layers, different numbers of attention heads. Then OpenAI published [Scaling Laws for Neural Language Models](https://arxiv.org/abs/2001.08361).

Their main finding: if the model is a normal Transformer, details like the number of layers or the width of each layer do not matter much. What matters most is **model size, dataset size, and compute**. When we increase these, the loss goes down in a smooth and predictable way. This kind of pattern is called a power law, and I explain it below with our own numbers. (You can see it in Figure 1 of [their paper](https://arxiv.org/abs/2001.08361): on a log-log plot, loss against compute, data, or model size is almost a straight line.)

They also gave a rule for how to split a bigger compute budget between parameters and tokens:

\[
N_{\text{optimal}} \propto C^{0.73}, \qquad D_{\text{optimal}} \propto C^{0.27}
\]

Here \(\propto\) means "grows in proportion to". So if I multiply my compute budget \(C\) by some number \(k\), my best model size should grow by \(k^{0.73}\), and my best number of tokens should grow by \(k^{0.27}\).

For example, if I have 10× more compute, I should make my model \(10^{0.73} \approx 5.37\times\) bigger and train it on \(10^{0.27} \approx 1.86\times\) more tokens (and \(5.37 \times 1.86 \approx 10\)). So when my compute budget grows, this scaling law says: put most of the extra compute into a bigger model, and a smaller part into more data.

This gave AI labs a clear rule to follow, so they did not have to guess.

But my setup (my dataset, tokenizer, and training code) is not the same as OpenAI's. If I am going to spend <span>$</span>1 billion, I don't want to blindly trust someone else's numbers. I want to check them on my own setup first. From what I understand, many companies also use these results directly, or use them as a starting guess for which models to try in their experiments.

## How do I split the budget?

I don't spend everything at once. I keep a small part of the budget for small experiments. The table shows how I split the <span>$</span>1 billion: <span>$</span>5 million (0.5%) for experiments, and the rest for the one big training run:

| Purpose | Budget |
|---|---|
| Scaling law experiments | <span>$</span>5 million |
| Final model training | <span>$</span>995 million |
| **Total** | **<span>$</span>1 billion** |

My goal with the first <span>$</span>5 million is to find two things, \(N_{\text{optimal}}(C)\) and \(D_{\text{optimal}}(C)\): for any compute budget, what is the best model size and the best number of tokens? If I know how the best choice changes with small budgets, I can extend it to my <span>$</span>995 million run.

## How do I run the small experiments?

Let's start with a very small budget of just **<span>$</span>90** to train a model. (The price of compute here is made up, so the numbers stay round. Real GPUs are much cheaper per FLOP, so a real <span>$</span>1 billion buys much more compute than in this example. But the method is the same.)

Even with <span>$</span>90, I have the same trade-off as with <span>$</span>1 billion. I can spend the <span>$</span>90 in different ways:

- **A tiny model trained for longer:** a 1M-parameter model is so small that each token is very cheap, so with <span>$</span>90 I can train it on 10 billion tokens.
- **A bigger model trained for a short time:** a 100M-parameter model is 100× bigger, so the same <span>$</span>90 runs out quickly. It only sees 100 million tokens.
- **Some sizes in between** (for example 3M, 10M, and 30M), each one also using <span>$</span>90.

All these models are tiny compared to today's LLMs, so training them is fast and cheap. Training all 5 sizes at <span>$</span>90 each costs only <span>$</span>450. Then I check which one has the **lowest validation loss**. That is the best model size for a <span>$</span>90 budget.

Then I do the same experiment with bigger budgets:

1. Train 5 model sizes with <span>$</span>90 each → find the best model size.
2. Train 5 model sizes with <span>$</span>900 each → find the best model size.
3. Do the same with <span>$</span>9,000, <span>$</span>90,000, and <span>$</span>900,000 per model.
4. Plot the five best results (budget vs. best model size), fit a curve through them, and extend the curve to <span>$</span>995 million. This tells me which model size should give the best loss at full scale.

I'll call these five compute budgets \(C_1\) to \(C_5\). In the table below, each row is one budget level. "Budget per model" is how much one training run costs, "Model sizes tested" is the range of the 5 models I train at that level, and "Total cost" is 5 × the budget per model:

| Budget level | Budget per model | Model sizes tested | Total cost |
|---|---|---|---|
| \(C_1\) | <span>$</span>90 | 5 sizes (1M to 100M) | <span>$</span>450 |
| \(C_2\) | <span>$</span>900 | 5 sizes (5M to 500M) | <span>$</span>4,500 |
| \(C_3\) | <span>$</span>9,000 | 5 sizes (25M to 2.5B) | <span>$</span>45,000 |
| \(C_4\) | <span>$</span>90,000 | 5 sizes (125M to 12.5B) | <span>$</span>450,000 |
| \(C_5\) | <span>$</span>900,000 | 5 sizes (625M to 62.5B) | <span>$</span>4,500,000 |
| **Total** | | **25 small models** | **<span>$</span>4,999,950** |

Each level costs 10× more than the one before, so the last level (\(C_5\)) uses about 90% of the experiment budget. Altogether, 25 small models cost just under <span>$</span>5 million.

## How did I choose the model sizes?

Let's assume this scaling law is roughly true. Each budget level has 10× more compute than the one before. It says the best model size then grows by about \(10^{0.73} \approx 5\times\). So I move the whole range of sizes up by 5× at every level.

At each level, I don't know exactly which size is best. So I pick 5 sizes that cover a 100× range, each about 3× bigger than the one before. This way, even if my guess is a bit wrong, the best size should still be somewhere inside the range, not at the edge.

The table below shows all 25 models. Each row is one budget level, and each column is one model size at that level. Inside a row, every model gets the same money, so going from left to right the models get bigger but train on fewer tokens. Going down a column, each size is 5× bigger than the one above it.

| Budget level | Model 1 (smallest, longest training) | Model 2 | Model 3 | Model 4 | Model 5 (largest, shortest training) |
|---|---|---|---|---|---|
| \(C_1\) (<span>$</span>90 each) | 1M | 3M | 10M | 30M | 100M |
| \(C_2\) (<span>$</span>900 each) | 5M | 15M | 50M | 150M | 500M |
| \(C_3\) (<span>$</span>9k each) | 25M | 75M | 250M | 750M | 2.5B |
| \(C_4\) (<span>$</span>90k each) | 125M | 375M | 1.25B | 3.75B | 12.5B |
| \(C_5\) (<span>$</span>900k each) | 625M | 1.875B | 6.25B | 18.75B | 62.5B |

## What happens at one budget?

Let's look at the third budget, \(C_3 = 6 \times 10^{18}\) FLOPs (<span>$</span>9,000 per model). \(C\) and \(N\) are fixed for each run, so \(D = C/(6N)\) gives the number of tokens each model is trained on.

Suppose I train all five and get the validation losses below. Each row is one model: its size, the number of tokens it could afford with <span>$</span>9,000, and its validation loss at the end of training. The best one (lowest loss) is in bold:

| Parameters (\(N\)) | Training tokens (\(D\)) | Validation loss |
|---|---|---|
| 25M | 40B | 3.60 |
| 75M | 13.33B | 3.20 |
| **250M** | **4B** | **2.80** |
| 750M | 1.33B | 3.10 |
| 2.5B | 400M | 3.50 |

<figure><svg viewBox="0 0 640 330" width="640" height="330" role="img" aria-label="Validation loss against model size at a fixed compute budget. 25M parameters gets 3.60, 75M gets 3.20, 250M gets the lowest loss 2.80, 750M gets 3.10, and 2.5B gets 3.50, forming a U shape." style="display:block;max-width:640px;width:100%;height:auto;margin:0 auto"><g style="stroke:var(--hair);stroke-width:1"><line x1="60" y1="206.7" x2="580" y2="206.7"/><line x1="60" y1="140" x2="580" y2="140"/><line x1="60" y1="73.3" x2="580" y2="73.3"/></g><g style="stroke:var(--muted);stroke-width:1.2;fill:none"><line x1="60" y1="255" x2="580" y2="255"/><line x1="60" y1="255" x2="60" y2="30"/></g><polyline points="101.6,73.3 206.5,140 321.6,206.7 426.5,156.7 541.6,90" style="fill:none;stroke:var(--muted);stroke-width:1.6;stroke-dasharray:5 4"/><g style="fill:var(--muted)"><circle cx="101.6" cy="73.3" r="5"/><circle cx="206.5" cy="140" r="5"/><circle cx="426.5" cy="156.7" r="5"/><circle cx="541.6" cy="90" r="5"/></g><circle cx="321.6" cy="206.7" r="6.5" style="fill:#33409E"/><g style="font:400 12px var(--sans);fill:var(--muted)"><text x="52" y="210.7" text-anchor="end">2.8</text><text x="52" y="144" text-anchor="end">3.2</text><text x="52" y="77.3" text-anchor="end">3.6</text><text x="22" y="150" text-anchor="middle" transform="rotate(-90 22 150)">validation loss</text></g><g style="font:400 12px var(--sans);fill:var(--muted)" text-anchor="middle"><text x="101.6" y="273">25M</text><text x="206.5" y="273">75M</text><text x="321.6" y="273" style="fill:#33409E;font-weight:700">250M</text><text x="426.5" y="273">750M</text><text x="541.6" y="273">2.5B</text><text x="101.6" y="289">40B tokens</text><text x="206.5" y="289">13.3B</text><text x="321.6" y="289" style="fill:#33409E">4B</text><text x="426.5" y="289">1.33B</text><text x="541.6" y="289">400M</text><text x="320" y="318">model size (log scale), same compute for every point</text></g><g style="font:400 12px var(--sans)"><text x="101.6" y="58" text-anchor="middle" style="fill:var(--muted)">too small</text><text x="541.6" y="75" text-anchor="middle" style="fill:var(--muted)">too large</text><text x="321.6" y="232" text-anchor="middle" style="fill:#33409E">lowest loss</text></g></svg><figcaption>All five runs cost the same compute at \(C_3\), but the loss forms a U shape.</figcaption></figure>

All five runs use the same compute, but the loss makes a U shape:

- **Too small (25M):** it sees a lot of data, but it is too small to learn from all of it.
- **Too large (2.5B):** it is big enough, but the compute runs out before it sees enough data.
- **Just right (250M):** the best balance between model size and data.

So at \(C_3\), the best choice is about \(N_{\text{optimal}} \approx 250\text{M}\) and \(D_{\text{optimal}} \approx 4\text{B}\). (In a real experiment, I would fit a smooth curve through these five points to find the minimum more exactly.)

## How do I get the scaling law from all five budgets?

I do the same thing for \(C_1\) to \(C_5\). The table below keeps only the winner from each level: the compute budget, the size and number of tokens of the best model at that budget, and its loss:

| Compute (\(C\)) | Optimal parameters (\(N_{\text{optimal}}\)) | Optimal tokens (\(D_{\text{optimal}}\)) | Best loss |
|---|---|---|---|
| \(6 \times 10^{16}\) | 10M | 1B | 4.30 |
| \(6 \times 10^{17}\) | 50M | 2B | 3.50 |
| \(6 \times 10^{18}\) | 250M | 4B | 2.80 |
| \(6 \times 10^{19}\) | 1.25B | 8B | 2.50 |
| \(6 \times 10^{20}\) | 6.25B | 16B | 2.20 |

Each time compute goes up 10×, the best model gets 5× bigger, but the best number of tokens only gets 2× bigger. So most of the extra compute goes into a bigger model. The best loss also keeps going down as compute grows.

Now, how do I turn these five rows into a scaling law that I can extend to bigger budgets?

1. **Assume a power law.** Like the OpenAI paper, I assume the best model size and the best number of tokens are power laws of compute:

    \[
    N_{\text{optimal}} = k_1 C^a, \qquad D_{\text{optimal}} = k_2 C^b
    \]

    Here \(k_1\) and \(k_2\) are just constants. I want to find the exponents \(a\) and \(b\).

    What does a power law mean in simple words? Every time \(C\) gets 10× bigger, \(N_{\text{optimal}}\) is multiplied by the same number, \(10^a\). We can see this in our table: every time compute goes up 10×, the best model gets 5× bigger (10M → 50M → 250M → 1.25B → 6.25B). And \(10^a = 5\) gives \(a = \log_{10} 5 \approx 0.70\).

2. **Take the log of both sides.** On a normal graph, a power law is a curve, which is hard to read and hard to extend. After taking the log of both sides, it becomes a straight line:

    \[
    \log N_{\text{optimal}} = a \log C + \log k_1
    \]

    \[
    \log D_{\text{optimal}} = b \log C + \log k_2
    \]

3. **Fit a line through the five points.** I plot the five best results on a log-log graph and fit a straight line with simple linear regression (this also helps with noise in real experiments). The slopes of the two lines are my exponents:

    \[
    \boxed{N_{\text{optimal}} \propto C^{0.70}}, \qquad \boxed{D_{\text{optimal}} \propto C^{0.30}}
    \]

<figure><svg viewBox="0 0 640 320" width="640" height="320" role="img" aria-label="Log-log plot of optimal model size against compute. The five winners, 10M, 50M, 250M, 1.25B and 6.25B parameters, lie on a straight line with slope about 0.70. A dashed extension of the line reaches about 844B parameters at the final compute budget." style="display:block;max-width:640px;width:100%;height:auto;margin:0 auto"><g style="stroke:var(--hair);stroke-width:1"><line x1="70" y1="251.5" x2="610" y2="251.5"/><line x1="70" y1="208.9" x2="610" y2="208.9"/><line x1="70" y1="166.3" x2="610" y2="166.3"/><line x1="70" y1="123.7" x2="610" y2="123.7"/><line x1="70" y1="81.1" x2="610" y2="81.1"/><line x1="70" y1="38.5" x2="610" y2="38.5"/></g><g style="stroke:var(--muted);stroke-width:1.2;fill:none"><line x1="70" y1="270" x2="610" y2="270"/><line x1="70" y1="270" x2="70" y2="25"/></g><line x1="89.5" y1="251.5" x2="369.5" y2="132.4" style="stroke:#33409E;stroke-width:2"/><line x1="369.5" y1="132.4" x2="582.4" y2="41.7" style="stroke:#33409E;stroke-width:2;stroke-dasharray:6 5"/><g style="fill:var(--muted)"><circle cx="89.5" cy="251.5" r="5"/><circle cx="159.5" cy="221.7" r="5"/><circle cx="229.5" cy="191.9" r="5"/><circle cx="299.5" cy="162.2" r="5"/></g><rect x="364" y="126.9" width="11" height="11" style="fill:var(--surface);stroke:var(--muted);stroke-width:2"/><circle cx="582.4" cy="41.7" r="6.5" style="fill:#33409E"/><g style="font:400 12px var(--sans);fill:var(--muted)"><text x="62" y="255.5" text-anchor="end">10M</text><text x="62" y="212.9" text-anchor="end">100M</text><text x="62" y="170.3" text-anchor="end">1B</text><text x="62" y="127.7" text-anchor="end">10B</text><text x="62" y="85.1" text-anchor="end">100B</text><text x="62" y="42.5" text-anchor="end">1T</text><text x="16" y="148" text-anchor="middle" transform="rotate(-90 16 148)">best model size (log scale)</text></g><g style="font:400 12px var(--sans);fill:var(--muted)" text-anchor="middle"><text x="105" y="288">10<tspan dy="-5" font-size="9">17</tspan></text><text x="175" y="288">10<tspan dy="-5" font-size="9">18</tspan></text><text x="245" y="288">10<tspan dy="-5" font-size="9">19</tspan></text><text x="315" y="288">10<tspan dy="-5" font-size="9">20</tspan></text><text x="385" y="288">10<tspan dy="-5" font-size="9">21</tspan></text><text x="455" y="288">10<tspan dy="-5" font-size="9">22</tspan></text><text x="525" y="288">10<tspan dy="-5" font-size="9">23</tspan></text><text x="595" y="288">10<tspan dy="-5" font-size="9">24</tspan></text><text x="340" y="312">compute C in FLOPs (log scale)</text></g><g style="font:400 12px var(--sans)"><text x="180" y="168" style="fill:#33409E">slope ≈ 0.70</text><text x="384" y="151" style="fill:var(--muted)">C₅ (held out)</text><text x="572" y="26" text-anchor="end" style="fill:#33409E">final run: ~844B</text></g></svg><figcaption>The five winners lie on a straight line on a log-log plot. The dashed part is the extrapolation to the <span>$</span>995 million run. The same plot for \(D_{\text{optimal}}\) gives a line with slope 0.30.</figcaption></figure>

Here is how my exponents compare with the OpenAI scaling law. Each row is one exponent: \(a\) for model size and \(b\) for tokens. Mine are very close to theirs:

| Relationship | OpenAI scaling law | Our experiments |
|---|---|---|
| \(N_{\text{optimal}} \propto C^a\) | 0.73 | 0.70 |
| \(D_{\text{optimal}} \propto C^b\) | 0.27 | 0.30 |

In both cases, \(a + b = 1\). This has to be true, because \(C \approx 6ND\): if compute grows by \(k\), then \(N \times D\) must also grow by \(k\).

## Can I trust the extrapolation?

Before I spend <span>$</span>995 million, I want to check that my scaling law can predict a budget it has not seen.

So I keep \(C_5\) aside:

1. Fit the scaling law using only \(C_1\) to \(C_4\).
2. Use it to predict the best model size and number of tokens at \(C_5\).
3. Run the real \(C_5\) experiments and check if the prediction is correct.

In our example, the law fitted on \(C_1\) to \(C_4\) predicts 6.25B parameters and 16B tokens at \(C_5\), which is what the \(C_5\) experiments found. After the check passes, I fit the line again using all five budgets, and I use that line for the final run.

## What should the final run look like?

My biggest experiment (\(C_5\)) cost <span>$</span>900,000. The best model there had 6.25B parameters and 16B tokens (\(6 \times 10^{20}\) FLOPs).

Now I go to <span>$</span>995 million. If the price of compute is the same, my budget is bigger by:

\[
r = \frac{995{,}000{,}000}{900{,}000} \approx 1{,}105.56
\]

\(N_{\text{optimal}}\) grows as \(C^{0.70}\), so if compute is \(r\) times bigger, the best model size is \(r^{0.70}\) times bigger. In the same way, the best number of tokens is \(r^{0.30}\) times bigger:

- **Best model size:**

    \[
    N_{\text{final}} = 6.25\text{B} \times 1{,}105.56^{0.70} \approx 844\text{B parameters}
    \]

- **Best number of training tokens:**

    \[
    D_{\text{final}} = 16\text{B} \times 1{,}105.56^{0.30} \approx 131\text{B tokens}
    \]

So my scaling law gives me a plan for the final run. The table puts the predictions together:

| Variable | Final prediction |
|---|---|
| Training budget | <span>$</span>995 million |
| Model parameters | ~844 billion |
| Training tokens | ~131 billion |
| Total compute | \(6.63 \times 10^{23}\) FLOPs |

The last row is a check: \(6 \times 844\text{B} \times 131\text{B} \approx 6.63 \times 10^{23}\) FLOPs, which is about <span>$</span>995 million of compute at our price.

## What happened after the OpenAI paper?

Look at our final prediction again: 844B parameters trained on only 131B tokens. That is about 0.15 tokens per parameter.

Today, people would say this model is very undertrained: it has too many parameters for the amount of data it sees. So if every team can fit its own scaling law, why is the OpenAI scaling law (0.73 and 0.27) so famous?

Because fitting a scaling law from scratch is expensive. So between 2020 and 2022, many labs simply used the OpenAI scaling law as a rule. This led to very big models trained on not much data, like [GPT-3](https://arxiv.org/abs/2005.14165) (175B parameters, 300B tokens) and DeepMind's [Gopher](https://arxiv.org/abs/2112.11446) (280B parameters, 300B tokens). That is only about 1 to 2 tokens per parameter.

Then in 2022, DeepMind published [Training Compute-Optimal Large Language Models](https://arxiv.org/abs/2203.15556). It did the same kind of experiment we did (many model sizes at each fixed compute budget), and got a very different answer: model size and data should grow **equally**.

\[
N_{\text{optimal}} = k_1 C^{0.50}, \qquad D_{\text{optimal}} = k_2 C^{0.50}
\]

Why are the results different? From what I have read, two things explain a lot of it:

1. **Learning rate schedule:** during training, the learning rate usually goes down step by step, and the model gets much better near the end, when the learning rate is small. The OpenAI paper's runs used one schedule that did not match how long each run actually trained. So many runs were measured before the learning rate had gone down, and they looked worse than they really were. The DeepMind paper gave each run its own schedule, so the learning rate reaches its smallest value exactly at the end of training.
2. **Embedding parameters:** the OpenAI paper did not count the embedding weights (the table that turns each token into a vector) in \(N\). In a huge model, embeddings are a very small part of the parameters, but in a tiny model they are a big part. Not counting them made the best small models look smaller than they were, so it looked like the best model size grows faster with compute than it really does. This was pointed out later, in a 2024 paper, [Reconciling Kaplan and Chinchilla Scaling Laws](https://arxiv.org/abs/2406.12907).

When both exponents are equal, something nice happens. If we divide the best number of tokens by the best model size, \(C^{0.50}\) cancels and only the constants are left:

\[
\frac{D_{\text{optimal}}}{N_{\text{optimal}}} = \frac{k_2 C^{0.50}}{k_1 C^{0.50}} = \frac{k_2}{k_1} \approx 20
\]

With the constants from their experiments, this ratio is about 20. In simple words: for every 1 parameter in the model, we should train on about 20 tokens, for any compute budget. To test this, DeepMind trained Chinchilla with the same compute as Gopher, but following the new rule: 70B parameters on 1.4T tokens (exactly 20 tokens per parameter). Chinchilla is 4× smaller than Gopher, but it was better on almost every task they tested. For example, on MMLU (a test with multiple-choice questions on 57 subjects), Chinchilla got 67.5% and Gopher got 60.0%.

The table below puts these models side by side. Each row is one model, with its size, how many tokens it was trained on, and tokens per parameter (tokens divided by parameters):

| Model | Parameters | Training tokens | Tokens per parameter |
|---|---|---|---|
| GPT-3 (2020) | 175B | 300B | ~1.7 |
| Gopher (2021) | 280B | 300B | ~1.1 |
| Chinchilla (2022) | 70B | 1.4T | 20 |

GPT-3 and Gopher followed the OpenAI scaling law (big model, little data). Chinchilla used the same compute as Gopher, but split it more evenly, and did better.

The exact number (~20) can change with the dataset and tokenizer. That is why small experiments are still useful.

## What does this mean for my own experiment?

My example got 0.70 and 0.30, very close to the OpenAI scaling law. That is because I made up the numbers to follow it. In real life, if I ran my experiments the same way the OpenAI paper did (one learning rate schedule for all runs, and not counting embeddings), I could get numbers like these too. So the method was fine, but the way the small runs were set up was not. This is why the details of the small experiments matter so much.

If I follow the DeepMind scaling law instead, the same final budget gives a very different model. With 20 tokens per parameter, \(D = 20N\), so:

\[
C = 6ND = 6N(20N) = 120N^2 \quad\Rightarrow\quad N = \sqrt{\frac{C}{120}} = \sqrt{\frac{6.63 \times 10^{23}}{120}} \approx 74\text{B}
\]

and \(D = 20N \approx 1.5\text{T}\) tokens. The table below compares the two plans. Both use the same compute, \(6.63 \times 10^{23}\) FLOPs:

| Plan | Parameters | Training tokens | Tokens per parameter |
|---|---|---|---|
| My example (OpenAI scaling law) | ~844B | ~131B | ~0.15 |
| DeepMind scaling law | ~74B | ~1.5T | 20 |

The DeepMind plan has an 11× smaller model, but it sees 11× more data. Based on the DeepMind paper, this smaller model should reach a lower loss. It is also much cheaper to run after training.

## What has changed since?

Both the OpenAI paper and the DeepMind paper are about pre-training: getting the lowest validation loss for a fixed training budget. A few things have changed since then.

- **Inference cost also matters:** the DeepMind paper only looks at training cost, not at what happens *after* training. After training, the model is used by millions of people, and running it (inference) costs money every day. For a popular model, this can cost much more than training it. A smaller model is much cheaper and faster to run. So modern models are often trained on far more than 20 tokens per parameter (sometimes 100+). They spend more compute during training to get a smaller model that is cheaper to use. For example, [Llama 2 7B](https://arxiv.org/abs/2307.09288) was trained on 2T tokens, which is about 286 tokens per parameter.
- **Test-time compute:** pre-training is not the only place to spend compute anymore. Newer reasoning models also spend extra compute *while answering a question* (thinking through more steps, checking their work, trying different solutions), instead of only using a bigger pre-trained model. For example, [one study](https://arxiv.org/abs/2408.03314) found that on some math problems, a smaller model using extra compute at test time could beat a model 14× bigger that used the same total compute.
- **Data is becoming a limit too:** at the start, I assumed I have as much data as I need. This is becoming less true. [One estimate](https://arxiv.org/abs/2211.04325) says that if things keep going this way, models will be trained on all the public human-written text available sometime between 2026 and 2032. So what happens if we run out of new data and repeat old data? [Another study](https://arxiv.org/abs/2305.16264) found that repeating the same data up to about 4 times is almost as good as new data. After that, each repeat helps less and less, and at some point adding more compute stops helping. So when data is limited, the best split between model size and data changes again, and we need scaling laws that take this into account.

The main idea is still the same. Whether we split compute between model size, training data, or thinking at test time, we don't want to guess at a huge scale. We run small experiments, measure how performance changes as we scale, and use that to decide how to spend the compute.

## What is the takeaway?

- With a fixed compute budget, there is a trade-off: a bigger model or more data, not both.
- Don't guess with the big money. Train small models at a few small budgets, find the best one at each budget, check the trend on a budget kept aside, then extend it to the big run.
- The setup of the small runs matters a lot. The OpenAI scaling law said "make the model bigger". The DeepMind paper fixed the setup and got about 20 tokens per parameter. Same method, very different model.
- Training is not the main cost. A popular model is used by millions of people every day, so most of the money goes into running it, not training it. That's why today's models are smaller and trained on much more data than the DeepMind scaling law says.
- Compute now also goes into thinking at test time, and good data is starting to run out. But the idea stays the same: small experiments first, then spend the big money.

## References

- Jared Kaplan, Sam McCandlish, Tom Henighan, Tom B. Brown, Benjamin Chess, Rewon Child, Scott Gray, Alec Radford, Jeffrey Wu, Dario Amodei. [Scaling Laws for Neural Language Models](https://arxiv.org/abs/2001.08361), 2020.
- Jordan Hoffmann et al. [Training Compute-Optimal Large Language Models](https://arxiv.org/abs/2203.15556), 2022.
- Tim Pearce, Jinyeop Song. [Reconciling Kaplan and Chinchilla Scaling Laws](https://arxiv.org/abs/2406.12907), 2024.
- Tom B. Brown et al. [Language Models are Few-Shot Learners](https://arxiv.org/abs/2005.14165) (GPT-3), 2020.
- Jack W. Rae et al. [Scaling Language Models: Methods, Analysis & Insights from Training Gopher](https://arxiv.org/abs/2112.11446), 2021.
- Hugo Touvron et al. [Llama 2: Open Foundation and Fine-Tuned Chat Models](https://arxiv.org/abs/2307.09288), 2023.
- Pablo Villalobos et al. [Will we run out of data? Limits of LLM scaling based on human-generated data](https://arxiv.org/abs/2211.04325), 2022.
- Niklas Muennighoff et al. [Scaling Data-Constrained Language Models](https://arxiv.org/abs/2305.16264), 2023.
- Charlie Snell et al. [Scaling LLM Test-Time Compute Optimally can be More Effective than Scaling Model Parameters](https://arxiv.org/abs/2408.03314), 2024.
- Tomer Porian et al. [Resolving Discrepancies in Compute-Optimal Scaling of Language Models](https://arxiv.org/abs/2406.19146), 2024.
