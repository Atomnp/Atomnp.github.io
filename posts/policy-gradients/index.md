---
title: "Policy Gradients"
date: "2026-12-26"
tags: [reinforcement-learning, policy-gradient, reinforce, llm]
---

<style>
.post-body figure svg{max-width:100%;height:auto}
.post-body figcaption{text-align:center;color:var(--muted);font-size:.9rem;margin-top:8px}
</style>

In my [previous blog](post.html?p=reinforcement-learning-in-language-models), we discussed how we can train a language model to follow instructions. We also discussed how we can train another neural network, called a reward model, to mimic human preferences.

Let's assume we already have these two models.

- A **language model** that takes a prompt and generates a response.
- A **reward model** that takes a prompt and a generated response and gives a numerical reward.

Our goal now is to improve our language model so that it generates responses that humans are more likely to prefer.

Suppose we give our language model a question. It generates a response, and our reward model gives that response a reward of 5.3.

**What exactly do we do with this reward?**

How do we use a single number, received at the end of generation, to update the billions of parameters in our language model?

In this blog, we will try to answer this question both intuitively and mathematically. We will build up the basic idea behind policy gradients and derive the simplest policy gradient algorithm, **REINFORCE**. In the [next blog](post.html?p=from-reinforce-to-ppo), we will build on it to understand Proximal Policy Optimization (PPO).

## Why not just backpropagate?

Let's say our language model generates a response and our reward model gives it a reward of 5.3.

Since we want to maximize this reward, can't we simply take its negative, use it as our loss, and do backpropagation?

```python
response = language_model.generate(prompt)
reward = reward_model(prompt, response)

loss = -reward
loss.backward()
optimizer.step()
```

This doesn't work. Even though both our language model and our reward model are differentiable neural networks, there is a **sampling** step between them. Let's look at how a response is generated.

<figure><svg viewBox="0 0 680 630" width="680" height="630" role="img" aria-label="Generation loop: prompt goes into the language model, which gives a probability distribution over tokens. A token is sampled and appended. If generation is not complete, loop back to the language model. If complete, the reward model gives the reward. Gradients cannot flow through the sampling step." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><g style="font:600 13px var(--sans)"><rect x="140" y="20" width="240" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="260" y="48" text-anchor="middle" style="fill:var(--ink)">Prompt</text><rect x="140" y="95" width="240" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="260" y="123" text-anchor="middle" style="fill:var(--ink)">Language model</text><rect x="140" y="170" width="240" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="260" y="198" text-anchor="middle" style="fill:var(--ink)">Probability distribution over tokens</text><rect x="140" y="245" width="240" height="46" rx="8" style="fill:var(--accent-soft);stroke:#33409E;stroke-width:2"/><text x="260" y="273" text-anchor="middle" style="fill:#33409E;font-weight:700">Sample a token</text><rect x="140" y="320" width="240" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="260" y="348" text-anchor="middle" style="fill:var(--ink)">Append token to sequence</text><rect x="140" y="395" width="240" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2;stroke-dasharray:5 4"/><text x="260" y="423" text-anchor="middle" style="fill:var(--ink)">Generation complete?</text><rect x="140" y="490" width="240" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="260" y="518" text-anchor="middle" style="fill:var(--ink)">Reward model</text><rect x="140" y="565" width="240" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="260" y="593" text-anchor="middle" style="fill:var(--ink)">Reward</text></g><g style="stroke:var(--muted);stroke-width:1.4"><line x1="260" y1="66" x2="260" y2="90"/><line x1="260" y1="141" x2="260" y2="165"/><line x1="260" y1="216" x2="260" y2="240"/><line x1="260" y1="291" x2="260" y2="315"/><line x1="260" y1="366" x2="260" y2="390"/><line x1="260" y1="441" x2="260" y2="485"/><line x1="260" y1="536" x2="260" y2="560"/><polyline points="380,418 450,418 450,118 385,118" style="fill:none"/></g><g style="fill:var(--muted)"><path d="M260,94 L256.5,86.8 L263.5,86.8 Z"/><path d="M260,169 L256.5,161.8 L263.5,161.8 Z"/><path d="M260,244 L256.5,236.8 L263.5,236.8 Z"/><path d="M260,319 L256.5,311.8 L263.5,311.8 Z"/><path d="M260,394 L256.5,386.8 L263.5,386.8 Z"/><path d="M260,489 L256.5,481.8 L263.5,481.8 Z"/><path d="M260,564 L256.5,556.8 L263.5,556.8 Z"/><path d="M381,118 L388.2,114.5 L388.2,121.5 Z"/></g><text x="462" y="272" style="fill:var(--muted);font:600 12px var(--sans)">No</text><text x="272" y="468" style="fill:var(--muted);font:600 12px var(--sans)">Yes</text><text x="128" y="264" text-anchor="end" style="fill:#33409E;font:400 12px var(--sans)">gradient can't</text><text x="128" y="280" text-anchor="end" style="fill:#33409E;font:400 12px var(--sans)">flow through here</text></svg><figcaption>The language model gives probabilities, but the response is made of sampled tokens. The reward only sees the sampled tokens.</figcaption></figure>

To see why sampling is a problem, let's recall how parameter updates work in automatic differentiation frameworks like PyTorch. We design a neural network and calculate a loss at the end. The loss is a function of the parameters, maybe a very complex one, but still a function. So PyTorch can use the chain rule to calculate the gradient of the loss with respect to each parameter, which tells us how the loss reacts when we change that parameter a little.

Now imagine there is a sampling step in the middle. There is randomness involved, so the loss is no longer a fixed function of the parameters. Run the same parameters twice and you can get a different token, and a different loss. We cannot ask "how does the loss change if I change this parameter a little?" the usual way, because the answer depends on the random draw. This is why we cannot simply update the parameters with backprop.

## What does a tiny example look like?

Let's assume we have a very simple model with only one trainable parameter, \(x\), whose value lies between 0 and 1.

```python
def model(x):
    probabilities = [x, 1 - x]
    return sample(["A", "B"], probabilities)

def reward_function(output):
    if output == "A":
        return 10
    else:
        return 0

output = model(x)
reward = reward_function(output)
```

Our model can generate either A or B. The probability of generating A is \(x\), and the probability of generating B is \(1 - x\).

Whenever our model generates A, it gets a reward of 10, and whenever it generates B, it gets a reward of 0.

| \(x\) | Probability of A | Probability of B | Expected reward |
|---|---|---|---|
| 0.1 | 10% | 90% | 1 |
| 0.3 | 30% | 70% | 3 |
| 0.5 | 50% | 50% | 5 |
| 0.9 | 90% | 10% | 9 |

Looking at this example, we can easily tell that if we want our model to get higher rewards on average, we should increase \(x\). The expected reward is just \(10x\).

But can automatic differentiation figure this out?

Let's say \(x = 0.5\), and our model happens to generate A. We get a reward of 10.

Now, if we slightly increase \(x\) to 0.51 and run our model again, we might still get a reward of 10, or we might get a reward of 0, because we are sampling.

What we can tell is this: increasing \(x\) changes the **probability** of getting each reward, but it doesn't change the reward of either outcome. A is always worth 10 and B is always worth 0. So the reward of one sampled output, looked at on its own, does not depend on \(x\) at all.

**We want to understand how changing \(x\) affects the expected reward, and ordinary backpropagation through a sampled outcome cannot tell us that. We care about the expected reward, not a single reward. This expected reward is the core of policy gradients.**

## What are we trying to maximize?

Let's introduce some notation first, and see how the reinforcement learning terms map to language models.

| Symbol | Meaning |
|---|---|
| \(x\) | Input prompt |
| \(y\) | Generated response |
| \(\theta\) | Parameters of our language model |
| \(\pi_\theta(y \mid x)\) | Probability of generating response \(y\) given prompt \(x\) |
| \(R(x, y)\) | Reward given to the generated response |
| \(J(\theta)\) | Expected reward |

(From here on \(x\) is the prompt, not the parameter of our tiny example.)

Given a prompt \(x\), our language model, with parameters \(\theta\), generates a response \(y\) with probability \(\pi_\theta(y \mid x)\). Our reward model then gives this response a reward \(R(x, y)\). Since our language model can generate many different responses to the same prompt, each with a different probability and reward, we use \(J(\theta)\) to represent the average reward we would expect if we repeated this process many times.

Mathematically, we can write what we just said like this:

\[
\boxed{J(\theta) = \mathbb{E}_{y \sim \pi_\theta(\cdot \mid x)}\left[R(x, y)\right]}
\]

Our goal is to find the parameters \(\theta\) that maximize this expected reward.

\[
\max_\theta J(\theta)
\]

We can do this using the gradient \(\nabla_\theta J(\theta)\). If we somehow manage to calculate it, we can update our parameters using gradient ascent (ascent, because we want to go up, not down).

\[
\theta \leftarrow \theta + \alpha \nabla_\theta J(\theta)
\]

## What does this expectation actually mean?

It is really important to fully understand this equation, especially the expectation part, before we move forward.

Personally, I don't like this compact version very much, because it hides one important detail. I prefer to write the expectation as an explicit sum:

\[
J(\theta) = \sum_{y} \underbrace{\pi_\theta(y \mid x)}_{\text{depends on } \theta}\;\underbrace{R(x, y)}_{\text{independent of } \theta}
\]

In plain English: for a given prompt \(x\), take every possible response \(y\), calculate the probability of generating it and the reward for it, multiply the two, and add this up over all the responses that are possible with our vocabulary.

Now the important detail is visible. The only place where \(\theta\) appears is the probability. The reward model is frozen, so the reward for a fixed prompt and response does not depend on our language model's parameters. This is exactly what we saw in our tiny example.

Let's see what calculating this sum would mean in practice. Let's say our vocabulary has 10,000 tokens, the maximum response length is 100 tokens, and the prompt is:

> Explain gravity like I'm 8 years old.

**Step 1. List every possible response.** This includes responses of every length from 1 to 100.

- How many responses of length 1 are possible? \(10{,}000\)
- How many responses of length 2 are possible? \(10{,}000 \times 10{,}000 = 10^8\)
- How many responses of length 100 are possible? \(10{,}000^{100} = 10^{400}\)

And so on.

**Step 2. Calculate the probability of each response.** This part is actually easy for one response. If we have an LLM and a response, we pass prompt + response through the LLM in one forward pass. At every position, the LLM gives us a probability distribution over the next token, and we read off the probability of the token that actually comes next. Using the chain rule of probability, the probability of the whole response is the product of these token probabilities (including the final `<eos>`).

Let's say we want the probability of the response "Gravity is a force".

| Input to the LLM | Next token | Probability |
|---|---|---|
| prompt | Gravity | 0.40 |
| prompt + Gravity | is | 0.60 |
| prompt + Gravity is | a | 0.70 |
| prompt + Gravity is a | force | 0.50 |
| prompt + Gravity is a force | `<eos>` | 0.30 |

\[
\pi_\theta(\text{Gravity is a force} \mid x) = 0.40 \times 0.60 \times 0.70 \times 0.50 \times 0.30 \approx 0.025
\]

We can do the same for a response like "Apple is red". For this prompt, the very first token "Apple" would already get a tiny probability, so the product would be much smaller. *(These numbers are made up for illustration.)*

In practice we add log probabilities instead of multiplying probabilities, because multiplying many small numbers quickly underflows to 0:

\[
\log \pi_\theta(y \mid x) = \sum_{t} \log \pi_\theta(y_t \mid x, y_{<t})
\]

**Step 3. Calculate the reward of each response.** This is straightforward, we already have a reward model for it.

> "Explain gravity like I'm 8 years old." + "Gravity is a force" → reward model → score

**Step 4. Multiply and add.** Multiply each response's probability by its reward and add everything up.

Here is how it would look in pseudocode.

```python
expected_reward = 0

for response in all_possible_responses:      # about 10^400 of them
    probability = language_model.probability(prompt, response)
    reward = reward_model(prompt, response)
    expected_reward += probability * reward

loss = -expected_reward
loss.backward()
optimizer.step()
```

This would actually work, because there is no sampling here: everything is a fixed function of \(\theta\). The problem is the loop. With around \(10^{400}\) possible responses, we can never realistically calculate it.

## Can we estimate an expectation without the full sum?

Yes, using **Monte Carlo approximation**. Monte Carlo approximation is a way of estimating an expected value by taking random samples and averaging their results.

Imagine you want to find the average height of all 30 million people in Nepal. You have two options.

**Option 1: exact calculation.** Measure the height of every single person and calculate the average. This would be extremely expensive and slow.

**Option 2: Monte Carlo approximation.** Randomly select some people, measure their heights, and calculate their average.

You might get something like this.

| Number of randomly sampled people | Estimated average height |
|---|---|
| 10 | 168.5 cm |
| 100 | 164.2 cm |
| 1,000 | 163.7 cm |
| 10,000 | 163.2 cm |
| 100,000 | 163.1 cm |

*These are hypothetical numbers.*

As you sample more people, your estimate generally becomes more reliable.

**This is the fundamental idea behind Monte Carlo approximation. We use random samples to estimate something that would otherwise be too expensive to calculate exactly.**

## Why does random sampling work?

Suppose a village has 100 people.

| Height | Number of people | Probability of selection |
|---|---|---|
| 150 cm | 20 | 0.2 |
| 160 cm | 50 | 0.5 |
| 170 cm | 30 | 0.3 |

The exact average height is

\[
150(0.2) + 160(0.5) + 170(0.3) = 161 \text{ cm}
\]

Now suppose we randomly sample 10 people and get these heights:

\[
160,\ 170,\ 150,\ 160,\ 160,\ 170,\ 160,\ 150,\ 170,\ 170
\]

Their average is

\[
\frac{1620}{10} = 162 \text{ cm}
\]

Our approximation is already close to the true average of 161 cm.

Notice something interesting. **We didn't explicitly multiply each height by its probability.**

Why? Because people who are 160 cm tall are naturally more likely to show up in our random sample. The sampling process itself takes care of the probabilities.

In general, the exact expected value is

\[
\mathbb{E}_{x \sim p(x)}[f(x)] = \sum_x p(x) f(x)
\]

Instead of going through every possible outcome, we independently sample

\[
x_1, x_2, \dots, x_N \sim p(x)
\]

and then calculate

\[
\boxed{\mathbb{E}_{x \sim p(x)}[f(x)] \approx \frac{1}{N}\sum_{i=1}^{N} f(x_i)}
\]

The key requirement is that the sum has the form **probability × something**. That is what lets us replace the sum by sampling and averaging.

## Can we just sample and average then?

Our expected reward \(J(\theta) = \sum_y \pi_\theta(y \mid x) R(x, y)\) has exactly the form probability × something. So we can estimate \(J(\theta)\) by generating a few responses and averaging their rewards.

But we don't need \(J(\theta)\). We need its **gradient**. And here we have to be careful.

Suppose we first estimate \(J(\theta)\) by sampling, and then take the gradient:

\[
\nabla_\theta J(\theta) \approx \nabla_\theta \frac{1}{N}\sum_{i=1}^{N} R(x, y_i) = 0
\]

Once the responses \(y_i\) are sampled, they are just fixed tokens, and their rewards do not depend on \(\theta\). So this gradient is zero. This is the same problem as our tiny example: \(\theta\) only affects **which** responses we sample, and that information disappears once we have sampled them.

So let's take the gradient first, using the explicit sum.

\[
\nabla_\theta J(\theta) = \nabla_\theta \sum_y \pi_\theta(y \mid x) R(x, y)
\]

Since our reward model is frozen, the reward does not depend on \(\theta\), and the gradient only acts on the probability:

\[
\boxed{\nabla_\theta J(\theta) = \sum_y R(x, y)\, \nabla_\theta \pi_\theta(y \mid x)}
\]

Now we have a new problem. This is still a sum over all \(10^{400}\) responses, but it is no longer of the form probability × something. Each term has the **gradient** of the probability, \(\nabla_\theta \pi_\theta(y \mid x)\), not the probability itself. So we cannot replace it with sampling.

If we could somehow rewrite it so that \(\pi_\theta(y \mid x)\) appears in front again, it would become an expectation, and we could use Monte Carlo. This is exactly what the next trick does.

## What is the log-derivative trick?

We know that

\[
\frac{d}{dx} \log x = \frac{1}{x}
\]

Using the chain rule,

\[
\frac{d}{dx} \log f(x) = \frac{f'(x)}{f(x)}
\]

Equivalently, in gradient notation,

\[
\nabla_\theta \log f(\theta) = \frac{\nabla_\theta f(\theta)}{f(\theta)}
\]

Multiplying both sides by \(f(\theta)\):

\[
\boxed{\nabla_\theta f(\theta) = f(\theta)\, \nabla_\theta \log f(\theta)}
\]

We can apply this identity to the probability of generating a response.

\[
\nabla_\theta \pi_\theta(y \mid x) = \pi_\theta(y \mid x)\, \nabla_\theta \log \pi_\theta(y \mid x)
\]

Let's substitute this into our previous equation

\[
\nabla_\theta J(\theta) = \sum_y R(x, y)\, \nabla_\theta \pi_\theta(y \mid x)
\]

and we get

\[
\nabla_\theta J(\theta) = \sum_y \pi_\theta(y \mid x)\, R(x, y)\, \nabla_\theta \log \pi_\theta(y \mid x)
\]

The probability is back in front. This sum over all \(y\), with the probability of \(y\) multiplied by some term, is exactly an expectation:

\[
\boxed{\nabla_\theta J(\theta) = \mathbb{E}_{y \sim \pi_\theta(\cdot \mid x)}\left[R(x, y)\, \nabla_\theta \log \pi_\theta(y \mid x)\right]}
\]

This is the **policy gradient**.

## Why is the second form better?

Let's put the two side by side.

**Before:**

\[
\nabla_\theta J(\theta) = \nabla_\theta\, \mathbb{E}_{y \sim \pi_\theta}\left[R(x, y)\right] = \nabla_\theta \sum_y \pi_\theta(y \mid x) R(x, y)
\]

**After:**

\[
\nabla_\theta J(\theta) = \mathbb{E}_{y \sim \pi_\theta}\left[R(x, y)\, \nabla_\theta \log \pi_\theta(y \mid x)\right]
\]

In the first one, the gradient is **outside** the expectation. The expectation hides a probability that depends on \(\theta\), and if we sample first, that dependence is lost and the gradient becomes zero.

In the second one, the gradient is **inside** the expectation. Everything that depends on \(\theta\) is now inside the term we average, in \(\nabla_\theta \log \pi_\theta(y \mid x)\), and the probability \(\pi_\theta\) only decides how we sample. So we can do exactly what we did with heights: for each prompt, sample a few responses, calculate the term inside the expectation, and take the average.

\[
\boxed{\nabla_\theta J(\theta) \approx \frac{1}{N}\sum_{i=1}^{N} R(x, y_i)\, \nabla_\theta \log \pi_\theta(y_i \mid x)}
\]

And \(\nabla_\theta \log \pi_\theta(y_i \mid x)\) is something PyTorch can calculate. We showed above that \(\log \pi_\theta(y_i \mid x)\) is just a sum of token log probabilities from one forward pass, with no sampling inside it.

## What is the intuition?

Look at the term inside the expectation again: \(R(x, y)\, \nabla_\theta \log \pi_\theta(y \mid x)\).

\(\nabla_\theta \log \pi_\theta(y \mid x)\) is the direction in parameter space that makes response \(y\) more likely. The reward \(R(x, y)\) decides how big a step we take in that direction. So for each sampled response, we push its probability up, and we push harder when the reward is higher.

Notice that this is very similar to supervised fine-tuning. In SFT, we increase the log probability of a response a human wrote. Here, we increase the log probability of a response **our own model generated**, weighted by how much the reward model liked it.

## What does REINFORCE look like in code?

Optimizers minimize a loss, so we put a minus sign in front: minimizing \(-R \log \pi\) is the same as maximizing \(R \log \pi\). The reward is just a number here, we don't backpropagate through it. The gradient flows only through the log probability.

```python
for prompt in dataset:
    # Generate a response (sampling, no gradient)
    response = language_model.generate(prompt)

    # Evaluate the generated response
    reward = reward_model(prompt, response)

    # Log probability of each token (one forward pass)
    token_log_probs = language_model.get_log_probs(prompt, response)

    # Log probability of the entire response
    response_log_prob = sum(token_log_probs)

    # Policy gradient loss
    loss = -reward * response_log_prob

    # Update the language model's parameters
    optimizer.zero_grad()
    loss.backward()
    optimizer.step()
```

Compare this with our first attempt, `loss = -reward`. That loss had no path back to the parameters. This one does: the gradient of `response_log_prob` is exactly \(\nabla_\theta \log \pi_\theta(y \mid x)\). In practice, we generate a batch of \(N\) responses and average their losses, which is exactly the Monte Carlo average from the formula above.

## Is this enough?

REINFORCE works, but it has a problem. Suppose our language model generates two responses, one getting a reward of 10 and the other a reward of 8. Since both rewards are positive, REINFORCE pushes both responses up, even though we prefer the first one. Depending on which responses we happen to sample, we get very different updates. This is what we mean by **high variance**, and it can make training unstable.

In the [next blog](post.html?p=from-reinforce-to-ppo), we will fix this step by step with a baseline, a critic, and finally PPO.

## References

- Richard S. Sutton, David McAllester, Satinder Singh, Yishay Mansour. [Policy Gradient Methods for Reinforcement Learning with Function Approximation](https://papers.nips.cc/paper/1713-policy-gradient-methods-for-reinforcement-learning-with-function-approximation), 1999.
- Long Ouyang et al. [Training Language Models to Follow Instructions with Human Feedback](https://arxiv.org/abs/2203.02155), 2022.
