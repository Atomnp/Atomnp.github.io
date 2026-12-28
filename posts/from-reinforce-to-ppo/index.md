---
title: "From REINFORCE to PPO"
date: "2026-12-27"
tags: [reinforcement-learning, policy-gradient, reinforce, ppo, gae, llm]
---

<style>
.post-body figure svg{max-width:100%;height:auto}
.post-body figcaption{text-align:center;color:var(--muted);font-size:.9rem;margin-top:8px}
</style>

In this blog, we will start from the REINFORCE gradient and build our way, one problem at a time, to **PPO (Proximal Policy Optimization)**, the algorithm OpenAI used when they initially released ChatGPT. Along the way we will meet baselines, the advantage, the critic, TD errors, GAE, importance sampling, clipping and the KL penalty.

## What did REINFORCE give us?

Here is the gradient of our objective that we derived for the REINFORCE algorithm (see the [Policy Gradients](post.html?p=policy-gradients) blog for the derivation):

\[
\boxed{\nabla_\theta J(\theta) = \mathbb{E}_{y \sim \pi_\theta(\cdot \mid x)}\left[R(x, y)\, \nabla_\theta \log \pi_\theta(y \mid x)\right]}
\]

Here is the update rule for one sample.

We give a prompt to the LLM and get a response. We calculate the gradient of the log probability (using PyTorch autodiff), and we also calculate the reward using the reward model. Then we update the LLM parameters like this. In the expression below, \(a\) is the generated sequence and \(\pi_\theta(a)\) is the probability of generating that sequence.

\[
\theta \leftarrow \theta + \alpha\, \underbrace{\nabla_\theta \log \pi_\theta(a)}_{\text{push } a \text{ UP}} \cdot \underbrace{R}_{\text{size \& sign}}
\]

1. **What \(\nabla_\theta \log \pi_\theta(a)\) means:** it is the direction in \(\theta\) that makes \(a\) **more likely**.
2. **What multiplying by \(R\) does:**
    - If \(R > 0\): you step **in** that direction, which makes \(a\) more likely.
    - If \(R < 0\): the minus sign **flips** the direction, which makes \(a\) less likely.
    - If \(R = 0\): you take a zero step, no change.

## What is the problem with REINFORCE?

Imagine a simple game where our model either wins or loses. Let's play three versions of it. The only thing that changes is the reward numbers. In every version, winning is worth exactly 2 more points than losing.

- **-1 vs +1**
    - Win → +1 ("Do this more!")
    - Lose → -1 ("Do this less!")
    - Both outcomes teach the right lesson immediately.
- **8 vs 10**
    - Win → +10 ("Give it 10 points! Do this more!")
    - Lose → +8 ("Give it 8 points! Do this more!")
    - REINFORCE doesn't know 10 exists. It just sees \(+8 > 0\) and **rewards you for losing**.
- **1000 vs 1002**
    - Win → +1002 ("HUGE win, do this way more!")
    - Lose → +1000 ("HUGE win, do this way more!")
    - Suppose you play 3 times and by normal luck you **lose twice and win once**:
        - Losing gets boosted by +2000
        - Winning gets boosted by +1002
        - The agent now thinks **losing is better than winning**, purely because it happened to try losing one extra time.

## What is the obvious fix?

Stop comparing rewards to 0. Subtract the **average reward (baseline)** first:

- \(1000 - 1001 = -1\) (worse than average → do less)
- \(1002 - 1001 = +1\) (better than average → do more)

The same works for the second game: the average is 9, so we get \(10 - 9 = +1\) and \(8 - 9 = -1\). Now all three games behave identically.

**Before baseline**

\[
\theta \leftarrow \theta + \alpha\, \underbrace{\nabla_\theta \log \pi_\theta(a)}_{\text{push } a \text{ UP}} \cdot \underbrace{R}_{\text{raw reward (compared to 0)}}
\]

**After baseline**

\[
\theta \leftarrow \theta + \alpha\, \underbrace{\nabla_\theta \log \pi_\theta(a)}_{\text{push } a \text{ UP}} \cdot \underbrace{(R - b)}_{\text{better or worse than expected?}}
\]

Now the dividing line is \(b\) instead of 0:

- \(R > b \implies\) positive → push \(a\) UP
- \(R < b \implies\) negative → push \(a\) DOWN

(The only rule is that \(b\) may depend on the state/prompt, but **not** on the sampled action \(a\).)

## What is the simplest baseline?

The simplest possible baseline is just one number: the **average reward across your batch**, \(b = \bar{R}\):

\[
\theta \leftarrow \theta + \alpha\, \nabla_\theta \log \pi_\theta(a \mid s) \cdot (R - \bar{R})
\]

**What it fixes right away:** in the 1000 vs 1002 game, the average is \(\bar{R} \approx 1001\):

- Win: \(1002 - 1001 = +1\) → do more
- Lose: \(1000 - 1001 = -1\) → do less

With one line of math, the reward shift problem disappears.

**How training actually works with a batch baseline:** in each training step, we run the current (frozen) policy multiple times *before* updating the weights.

1. **Rollout \(N\) times:** e.g., 4 runs produce rewards [999, 1001, 1001, 999].
2. **Compute \(b\):** take their average, \(b = 1000\).
3. **Center the rewards (\(R - b\)):** [-1, +1, +1, -1].
4. **Update \(\theta\) once** using those centered rewards, throw the batch away, and repeat.

## What is the advantage?

That is really all we are after with a baseline. We still want to use the REINFORCE update, but instead of multiplying by the raw reward \(R\), we want a single number that tells us: **how much better or worse was this response compared to what we expected for this same prompt?** (In RL, this number is called the **advantage**.)

Generating multiple responses for the same prompt and averaging their rewards is one way to estimate that expectation, and we will come back to this idea in a later blog when we look at **GRPO**.

But generating many rollouts per prompt isn't always cheap or possible, and it still can't tell us which *specific tokens* inside a long answer helped or hurt.

There is another way, the approach OpenAI used when they initially released ChatGPT. The approach is called **Actor-Critic** (specifically an algorithm called **PPO**).

Instead of *sampling* multiple responses to measure the average reward, we train a second neural network to **predict** it. To understand how this works, we only need to understand two ideas:

1. **The value function \(V_\phi(s)\) (the critic):** a model that looks at the prompt (and the tokens generated so far) and predicts the expected reward from that point.
2. **The advantage \(A_t\):** the score we actually multiply in the policy update, measuring how much better or worse our action turned out than the critic predicted.

## How does the critic fit in?

If we replace the raw reward \(R\) in REINFORCE with the advantage \(A_t\):

\[
\theta \leftarrow \theta + \alpha\, \nabla_\theta \log \pi_\theta(a_t \mid s_t) \cdot A_t
\]

And if we replace our simple average baseline \(b\) with a learned value function \(V_\phi(s_t)\), the simplest form of the advantage is \(A_t = R - V_\phi(s_t)\), so the equation becomes:

\[
\theta \leftarrow \theta + \alpha\, \underbrace{\nabla_\theta \log \pi_\theta(a_t \mid s_t)}_{\text{push } a_t \text{ UP}} \cdot \underbrace{\left(R - V_\phi(s_t)\right)}_{\text{advantage } A_t}
\]

The intuition is identical to before. \(V_\phi(s_t)\) plays the exact same role as the average baseline \(b\), telling us **what reward we expect on average from state \(s_t\)**:

- \(R > V_\phi(s_t) \implies\) positive advantage → better than expected, push \(a_t\) UP
- \(R < V_\phi(s_t) \implies\) negative advantage → worse than expected, push \(a_t\) DOWN

The only difference is **how we get that number**: instead of generating multiple responses to the same prompt and averaging them, a neural network \(V_\phi\) reads the prompt (plus the tokens generated so far, \(s_t\)) and *predicts* the expected final reward directly.

## What does training with a critic look like?

Now let's see what LLM post-training looks like with this setup. Assume we have already been training for a little while, so our critic has some ability to predict how well our LLM usually performs on average on a given prompt. The critic can do this without the response, just by looking at the prompt, because we have trained it that way.

We have three models:

1. **Actor (the LLM, \(\pi_\theta\)):** given a prompt, it generates a response sequence.
2. **Reward model:** looks at that *specific* response and assigns a score \(R\). Because sampling is random, sometimes the LLM produces a great answer (high \(R\)) and sometimes a poor one (low \(R\)).
3. **Critic / value model (\(V_\phi\)):** looks at the prompt (and in practice, updates its estimate as each token is generated) and predicts the **expected (average) reward** our LLM normally gets here.

We compare the actual reward \(R\) against the critic's prediction \(V_\phi\) to get the advantage (\(A = R - V_\phi\)).

**Example:**

- Prompt: "Explain recursion in two sentences."
- Critic predicts: \(V = 6.0\) (what our LLM usually scores on prompts like this)
- Actor generates a response → reward model scores it: \(R = 8.5\)
- Advantage: \(8.5 - 6.0 = +2.5\) → "Better than average! Push these tokens UP." (If the response had scored 4.0, the advantage would be \(-2.0\) → push them DOWN.)

## How do we train the critic?

At first glance, the critic feels almost magical. How can it predict how good the response will be *before* seeing it?

The trick is surprisingly simple. During training, every rollout already hands us a labeled training pair: **(prompt, actual reward \(R\))**. So we train the critic with plain supervised regression, just pushing its prediction to match the reward we observed:

\[
\mathcal{L}(\phi) = \left(V_\phi(s) - R\right)^2
\]

Because the same (or similar) prompts sometimes produce high rewards and sometimes low rewards, the single number that minimizes squared error over many noisy observations is the **average (expected) reward**.

At the start of training, the critic's predictions are terrible. But we **train the actor and critic together in a loop**:

- As the critic sees more rollouts, it learns to accurately track the actor's current skill level.
- As the critic gets more accurate, the advantage signal \(R - V_\phi(s)\) gets much cleaner, helping the actor improve faster.

## What about individual tokens?

So far, we treated an LLM response as a single action: prompt → whole response → reward \(R\).

In reality, an LLM generates a response **one token at a time** \((a_1, a_2, \dots, a_T)\), where the state \(s_t\) at step \(t\) is the **prompt plus all tokens generated so far**, and \(\pi_\theta(a_t \mid s_t)\) is simply the LLM's next-token probability.

We still generate the full response first and do **one** parameter update at the end, by summing the contribution of every token:

\[
\theta \leftarrow \theta + \alpha \sum_{t=1}^{T} \underbrace{\nabla_\theta \log \pi_\theta(a_t \mid s_t)}_{\text{direction vector}} \cdot \underbrace{A_t}_{\text{scalar}}
\]

Notice the geometry here, it makes everything click:

- \(\theta\) is the vector of all model weights.
- \(\nabla_\theta \log \pi_\theta(a_t \mid s_t)\) is a **direction vector** telling us how to move \(\theta\) to *increase* the probability of sampling token \(a_t\) given the prompt and past tokens.
- \(A_t\) is just a **scalar** multiplying that vector: positive keeps the direction (push token UP), negative flips the direction (push token DOWN), and 0 erases that token's vector completely.

Let's say we use one response-level advantage for every token, \(A_t = -0.9\). Unrolling the sum completely for "The capital of France is London":

\[
\small
\begin{aligned}
\theta \leftarrow \theta + \alpha \Big[\, &(-0.9)\, \nabla_\theta \log \pi_\theta(\text{"The"} \mid x) \\
+\, &(-0.9)\, \nabla_\theta \log \pi_\theta(\text{"capital"} \mid x, \text{"The"}) \\
+\, &(-0.9)\, \nabla_\theta \log \pi_\theta(\text{"of"} \mid x, \text{"The capital"}) \\
+\, &(-0.9)\, \nabla_\theta \log \pi_\theta(\text{"France"} \mid x, \text{"The capital of"}) \\
+\, &(-0.9)\, \nabla_\theta \log \pi_\theta(\text{"is"} \mid x, \text{"The capital of France"}) \\
+\, &(-0.9)\, \nabla_\theta \log \pi_\theta(\text{"London"} \mid x, \text{"The capital of France is"}) \,\Big]
\end{aligned}
\]

Notice the problem: "The capital of France is" was perfectly fine, but every token gets pushed DOWN by the same amount. Only "London" was the mistake. Can we give each token its own score?

## Can we score each token?

So far, we've thought of the value function \(V_\phi\) as predicting the expected reward for a given prompt.

Because an LLM generates text one token at a time, we can keep asking the value function *"what do you expect now?"* after **every single token**, passing `prompt + tokens generated so far`. (Since the critic is a causal transformer, in practice we get all of these predictions in one single forward pass after the response finishes.)

This acts like a live monitor trying to spot the exact token where our model goes wrong.

Suppose we ask: "What is (2 + 2) - 1?" The desired response is:

> "First we add two numbers, 2 + 2 is 4, if we subtract 1 from it we get 3. Answer: 3"

Watch the value function as the model generates:

- At the prompt alone: \(V = 6.4\)
- After "First": \(V = 6.5\) (right on track)
- After "First we add two numbers, 2 + 2 is": \(V = 6.9\) (looking great)
- Now suppose the model mistakenly generates "5" instead of "4" → \(V\) suddenly crashes to **0.3**!

Instantly, we know "5" was the mistake. Given the prompt and "First we add two numbers, 2 + 2 is", we want to lower the probability of generating "5". And notice what happens for the tokens *after* "5" ("if", "we", "subtract", ...): the critic stays stuck near 0.3 because the answer is already off track, so those later tokens don't take the blame.

## How do we turn that into an equation?

At step \(t\) (state \(s_t\)), before generating token \(a_t\), the critic expects \(V_\phi(s_t)\). After generating token \(a_t\), we receive an immediate reward \(r_t\) and land in the next state \(s_{t+1}\), from which the critic expects \(V_\phi(s_{t+1})\).

So we now have an updated estimate of **what we actually got**, \(r_t + V_\phi(s_{t+1})\), compared to **what we expected**, \(V_\phi(s_t)\). The difference is:

- Close to 0 → performed as expected
- Large positive → better than expected (reinforce \(a_t\))
- Large negative → worse than expected (suppress \(a_t\))

In general RL, future rewards are multiplied by a **discount factor** \(\gamma \in [0, 1]\) (which makes immediate rewards slightly more valuable than distant ones), giving the **1-step Temporal Difference (TD) error**:

\[
\delta_t = r_t + \gamma V_\phi(s_{t+1}) - V_\phi(s_t)
\]

For LLM post-training, two things simplify this nicely:

1. We usually set \(\gamma = 1\) (no discounting, since a response has a finite length and the final answer matters just as much as early tokens).
2. The reward model only scores the finished response, so \(r_t = 0\) for every intermediate token and \(r_T = R\) at the very last token (`<EOS>`):
    - Mid-response (\(t < T\)): \(\delta_t = V_\phi(s_{t+1}) - V_\phi(s_t)\)
    - Final token (\(t = T\)): \(\delta_T = R - V_\phi(s_T)\)

In our math example, the TD error for the token "5" is \(\delta = 0.3 - 6.9 = -6.6\), a large negative, so we suppress "5". For the tokens after it, the critic stays near 0.3, so their \(\delta\) is close to 0.

## Is 1-step TD enough?

Using \(A_t = \delta_t\) replaces the entire rest of the response with a **single guess** from the critic, \(V_\phi(s_{t+1})\). That gives us **low variance**: our score doesn't swing wildly based on random tokens generated 50 steps later. The catch is **high bias**: because the critic is still learning, its guess can simply be wrong (e.g., still predicting 6.5 right after a subtle mistake that will doom the final answer to 0), sending a misleading signal to the LLM.

The opposite extreme is to stop guessing and wait all the way to the end for the real return \(G_t\) (the actual reward we got from step \(t\) onward, which for us is just \(R\)):

\[
A_t = G_t - V_\phi(s_t)
\]

Now there is **zero bias** (we use the actual final score, not a guess), **but high variance**, because \(G_t\) depends on every random future token sampled after step \(t\), blurring credit across the entire response.

**What if we meet in the middle?** Instead of looking 1 step ahead OR all the way to the end, look \(k\) steps ahead before trusting the critic:

\[
A_t^{(k)} = r_t + \gamma r_{t+1} + \dots + \gamma^{k-1} r_{t+k-1} + \gamma^k V_\phi(s_{t+k}) - V_\phi(s_t)
\]

- **Less bias** than 1-step TD (we gave the mistake \(k\) steps to become obvious to the critic), **more bias** than full \(G_t\).
- **Less variance** than full \(G_t\), **more variance** than 1-step TD.

## What is GAE?

**GAE (Generalized Advantage Estimation)** takes this one step further: instead of committing to a single fixed \(k\), it takes an **exponentially weighted average of ALL \(k\)-step estimates** (\(k = 1, 2, 3, \dots\)) controlled by a single knob \(\lambda \in [0, 1]\). Remarkably, that weighted average collapses into a clean sum of future TD errors:

\[
A_t^{\text{GAE}} = \delta_t + (\gamma\lambda)\,\delta_{t+1} + (\gamma\lambda)^2\,\delta_{t+2} + \dots = \sum_{l=0}^{T-t} (\gamma\lambda)^l\, \delta_{t+l}
\]

- \(\lambda = 0 \implies A_t = \delta_t\) (pure 1-step TD: low variance, high bias)
- \(\lambda = 1 \implies A_t = G_t - V_\phi(s_t)\) (pure Monte Carlo: zero bias, high variance)
- \(\lambda \approx 0.95\) (standard in PPO) \(\implies\) the sweet spot right between them!

## What does one full training step look like?

Let's put everything together for the prompt "What is the capital of France?".

<figure><svg viewBox="0 0 680 560" width="680" height="560" role="img" aria-label="One training step: the prompt goes to the actor, which generates a full response. The response goes to the frozen reward model, which gives R, and to the critic, which predicts V for every token. Both feed into computing TD errors and GAE, which is plain arithmetic. The advantages are used to update the actor and the critic. Then the batch is thrown away and we repeat with the next batch." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><g style="font:600 13px var(--sans)"><rect x="210" y="20" width="260" height="44" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="340" y="47" text-anchor="middle" style="fill:var(--ink)">Prompt x</text><rect x="210" y="100" width="260" height="56" rx="8" style="fill:var(--accent-soft);stroke:#33409E;stroke-width:2"/><text x="340" y="124" text-anchor="middle" style="fill:#33409E;font-weight:700">1. Actor (LLM π_θ)</text><rect x="60" y="200" width="260" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2;stroke-dasharray:5 4"/><text x="190" y="224" text-anchor="middle" style="fill:var(--ink)">2a. Reward model (frozen)</text><rect x="360" y="200" width="260" height="56" rx="8" style="fill:var(--accent-soft);stroke:#33409E;stroke-width:2"/><text x="490" y="224" text-anchor="middle" style="fill:#33409E;font-weight:700">2b. Critic (V_φ)</text><rect x="210" y="300" width="260" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="340" y="324" text-anchor="middle" style="fill:var(--ink)">3. Compute δ_t and GAE A_t</text><rect x="60" y="400" width="260" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="190" y="424" text-anchor="middle" style="fill:var(--ink)">4a. Update actor</text><rect x="360" y="400" width="260" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="490" y="424" text-anchor="middle" style="fill:var(--ink)">4b. Update critic</text><rect x="210" y="500" width="260" height="44" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="340" y="527" text-anchor="middle" style="fill:var(--ink)">5. Throw away the batch</text></g><g style="font:400 12px var(--sans);fill:var(--muted)"><text x="340" y="142" text-anchor="middle">generates the full response, saves log π_θ</text><text x="190" y="242" text-anchor="middle">scores the full answer: R</text><text x="490" y="242" text-anchor="middle">predicts V(s_t) before every token</text><text x="340" y="342" text-anchor="middle">plain arithmetic, no neural net</text><text x="190" y="442" text-anchor="middle">loss = −Σ A_t · log π_θ</text><text x="490" y="442" text-anchor="middle">loss = Σ (V_φ − target_t)²</text><text x="660" y="290" text-anchor="middle" transform="rotate(90 660 290)">next batch</text></g><g style="stroke:var(--muted);stroke-width:1.4;fill:none"><line x1="340" y1="64" x2="340" y2="96"/><polyline points="340,156 340,178 190,178 190,196"/><polyline points="340,178 490,178 490,196"/><polyline points="190,256 190,278 340,278 340,296"/><polyline points="490,256 490,278 340,278"/><polyline points="340,356 340,378 190,378 190,396"/><polyline points="340,378 490,378 490,396"/><polyline points="190,456 190,478 340,478 340,496"/><polyline points="490,456 490,478 340,478"/><polyline points="470,522 645,522 645,42 475,42"/></g><g style="fill:var(--muted)"><path d="M340,100 L336.5,92.8 L343.5,92.8 Z"/><path d="M190,200 L186.5,192.8 L193.5,192.8 Z"/><path d="M490,200 L486.5,192.8 L493.5,192.8 Z"/><path d="M340,300 L336.5,292.8 L343.5,292.8 Z"/><path d="M190,400 L186.5,392.8 L193.5,392.8 Z"/><path d="M490,400 L486.5,392.8 L493.5,392.8 Z"/><path d="M340,500 L336.5,492.8 L343.5,492.8 Z"/><path d="M471,42 L478.2,38.5 L478.2,45.5 Z"/></g></svg><figcaption>One training step. The blue boxes are the two models we train. The reward model stays frozen.</figcaption></figure>

Suppose the actor answers "The capital of France is London". The reward model gives \(R = 0.0\) (so \(r_t = 0\) mid-answer and \(r_T = 0.0\) at `<EOS>`). The critic looks at the prompt and the full response once, and predicts the value before each token. Notice how the value is high right up until "London" and crashes right after it. Here is what step 3 computes, with \(\gamma = 1\) and \(\lambda = 0.5\):

| Token \(a_t\) | \(V(s_t)\), before the token | \(\delta_t = r_t + V(s_{t+1}) - V(s_t)\) | \(A_t\) (GAE) |
|---|---|---|---|
| The | 0.9 | 0.0 | -0.03 |
| capital | 0.9 | 0.0 | -0.05 |
| of | 0.9 | 0.0 | -0.11 |
| France | 0.9 | 0.0 | -0.21 |
| is | 0.9 | 0.0 | -0.43 |
| London | 0.9 | -0.8 | -0.85 |
| `<EOS>` | 0.1 | -0.1 | -0.1 |

GAE blends the future \(\delta\)'s backward. "London" gets almost all the blame (-0.85), and the earlier tokens only get a small, fading share of it. Compare this with the -0.9 for every token we had before.

Here is the full loop:

```text
Repeat for each training step:
  1. Sample a batch of prompts

  2. Rollout (Actor):
     Generate a full response (t = 1 ... T) for each prompt

  3. Score (Reward Model + Critic):
     - Reward Model gives final score R for each finished response
       (set r_t = 0 for t < T, and r_T = R at the last token)
     - Critic runs once over (prompt + response)
       to predict V(s_1) ... V(s_T)

  4. Compute per-token Advantage (TD Error + GAE):
     gae = 0
     For t = T down to 1:
       delta_t = r_t + gamma * V(s_{t+1}) - V(s_t)
                 # with V(s_{T+1}) = 0
       gae     = delta_t + gamma * lambda * gae
       A_t     = gae

  5. Update Actor (1 step):
     Maximize sum_t [ A_t * log pi_theta(a_t | s_t) ]
     (A_t is a fixed number)

  6. Update Critic (1 step):
     Minimize sum_t [ (V_phi(s_t) - (A_t + V_old(s_t)))^2 ]

  7. Throw away the batch and repeat
```

The critic's target is \(A_t + V_\text{old}(s_t)\): what the critic expected plus how much better or worse things actually went.

## Why do we keep throwing away generated responses?

Look at the training loop we have right now. Generating responses from an LLM is slow and expensive, yet after just **one** weight update, we throw the whole batch away and generate again. That is a huge training inefficiency.

So the obvious question is: **since I already generated these responses, why can't I just reuse them for a few more updates?**

To see why, remember where our REINFORCE / Actor-Critic equation came from:

\[
\nabla_\theta J(\theta) = \mathbb{E}_{a \sim \pi_\theta}\left[\nabla_\theta \log \pi_\theta(a \mid s) \cdot A\right]
\]

We had an expectation under \(\pi_\theta\), and then we dropped the expectation and approximated it with Monte Carlo samples. Here is the catch we have to remember: **that Monte Carlo approximation is only valid if the samples actually came from the policy inside the expectation (\(\pi_\theta\)).**

After we do one update, our model weights change, so now we have a **new** policy \(\pi_\theta\). Our saved responses are still sitting there, but they were generated by the **old** policy \(\pi_{\theta_\text{old}}\). If we just plug those saved responses straight back into the equation, it's like sampling from the old policy while pretending they came from the new one. The assumption breaks.

## How can we make old samples work for the new policy?

Let's look back at the expectation we actually want to compute (for our new policy \(\pi_\theta\)) and expand it back into a sum so we can see the probability again:

\[
\mathbb{E}_{a \sim \pi_\theta}\left[\nabla_\theta \log \pi_\theta(a \mid s) \cdot A\right] = \sum_a \pi_\theta(a \mid s)\, \nabla_\theta \log \pi_\theta(a \mid s) \cdot A
\]

Look at the first term: \(\pi_\theta(a \mid s)\). That's the part telling us *"sample from the new policy."*

If we want to use our **saved samples from the old policy**, we need that first term to be \(\pi_{\theta_\text{old}}(a \mid s)\) instead. So we do a simple trick, multiply and divide by \(\pi_{\theta_\text{old}}(a \mid s)\):

\[
= \sum_a \pi_{\theta_\text{old}}(a \mid s) \cdot \frac{\pi_\theta(a \mid s)}{\pi_{\theta_\text{old}}(a \mid s)}\, \nabla_\theta \log \pi_\theta(a \mid s) \cdot A
\]

Now turn that sum back into an expectation:

\[
= \mathbb{E}_{a \sim \pi_{\theta_\text{old}}}\left[\frac{\pi_\theta(a \mid s)}{\pi_{\theta_\text{old}}(a \mid s)}\, \nabla_\theta \log \pi_\theta(a \mid s) \cdot A\right]
\]

Look at what just happened: now the expectation is over \(\pi_{\theta_\text{old}}\), the exact policy that generated our saved responses!

So now we *can* drop the expectation and use our old saved samples. Calling that ratio

\[
r_t(\theta) = \frac{\pi_\theta(a_t \mid s_t)}{\pi_{\theta_\text{old}}(a_t \mid s_t)},
\]

our update becomes:

\[
\theta \leftarrow \theta + \alpha \sum_{t=1}^{T} r_t(\theta)\, \nabla_\theta \log \pi_\theta(a_t \mid s_t) \cdot A_t^{\text{GAE}}
\]

## What loss do we give PyTorch?

OK, but this is an update rule. If we want to implement this in PyTorch, which does the gradient part itself using `loss.backward()`, what will the loss be?

That means: what is the expression whose derivative is the summation above? It's this:

\[
L(\theta) = \sum_{t=1}^{T} r_t(\theta) \cdot A_t^{\text{GAE}}, \qquad r_t(\theta) = \frac{\pi_\theta(a_t \mid s_t)}{\pi_{\theta_\text{old}}(a_t \mid s_t)}
\]

How? Let's take the gradient of what is inside the sum and use the log trick. It looks complex, but most of it is just copying the notation, it's actually super simple. \(\pi_{\theta_\text{old}}\) and \(A_t^{\text{GAE}}\) are fixed numbers, so the gradient only touches \(\pi_\theta\). The second line is the log trick, \(\nabla_\theta \pi_\theta = \pi_\theta \nabla_\theta \log \pi_\theta\):

\[
\begin{aligned}
\nabla_\theta \left(\frac{\pi_\theta(a_t \mid s_t)}{\pi_{\theta_\text{old}}(a_t \mid s_t)} \cdot A_t^{\text{GAE}}\right)
&= \frac{\nabla_\theta \pi_\theta(a_t \mid s_t)}{\pi_{\theta_\text{old}}(a_t \mid s_t)} \cdot A_t^{\text{GAE}} \\
&= \frac{\pi_\theta(a_t \mid s_t)\, \nabla_\theta \log \pi_\theta(a_t \mid s_t)}{\pi_{\theta_\text{old}}(a_t \mid s_t)} \cdot A_t^{\text{GAE}} \\
&= r_t(\theta)\, \nabla_\theta \log \pi_\theta(a_t \mid s_t) \cdot A_t^{\text{GAE}}
\end{aligned}
\]

Since PyTorch minimizes, we give it \(-L(\theta)\) as the loss.

## What if the new model moves too far?

We added \(r_t(\theta)\) so we can reuse a saved batch for multiple updates. But there are two dangers if the new model moves too far from the old model on a single batch:

1. Our reuse trick (\(r_t\)) only stays accurate while the new model is still close to the old model that generated the batch.
2. In RL, your model generates its own future training data. If one aggressive batch pushes the LLM too far and breaks its behavior, the *next* rollout will be garbage too, and training collapses completely.

**Solution (clipping):** put a **speed limit** on every token: *"Learn from this batch, just don't change too drastically before we go generate fresh data."*

If a good token has already become more likely enough for this batch (or a bad token less likely enough), **clip** \(r_t(\theta)\) at \([1 - \epsilon, 1 + \epsilon]\) (typically \(\pm 20\%\)) so the curve goes flat and its gradient drops to 0. Taking the `min` makes sure we only stop pushing when the model gets too greedy, never when it needs to recover from a bad step.

**Final expression (\(L^{\text{CLIP}}\)):**

\[
L^{\text{CLIP}}(\theta) = \sum_{t=1}^{T} \min\left(r_t(\theta)\, A_t^{\text{GAE}},\ \operatorname{clip}\left(r_t(\theta), 1 - \epsilon, 1 + \epsilon\right) A_t^{\text{GAE}}\right)
\]

Break the scary one-liner into **three tiny lines** (assuming \(\epsilon = 0.2\), i.e. \(\pm 20\%\)):

\[
\begin{aligned}
L_1 &= r_t \cdot A_t && \text{(normal objective)} \\
L_2 &= \operatorname{clip}(r_t,\ 0.8,\ 1.2) \cdot A_t && \text{(clipped at } \pm 20\%\text{)} \\
L_t^{\text{CLIP}} &= \min(L_1,\ L_2) && \text{(take whichever is smaller)}
\end{aligned}
\]

<figure><svg viewBox="0 0 680 310" width="680" height="310" role="img" aria-label="Two plots of the clipped objective against the ratio r. Left, advantage positive: the objective rises with r until r equals 1 plus epsilon, then goes flat. Right, advantage negative: the objective is flat until r equals 1 minus epsilon, then goes down as r grows." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><g style="font:600 13px var(--sans);fill:var(--ink)"><text x="40" y="20">A &gt; 0 (good token)</text><text x="380" y="20">A &lt; 0 (bad token)</text></g><g style="stroke:var(--hair);stroke-width:1"><line x1="196" y1="86" x2="196" y2="230" style="stroke-dasharray:3 3"/><line x1="170" y1="100" x2="170" y2="230" style="stroke-dasharray:3 3"/><line x1="484" y1="60" x2="484" y2="156" style="stroke-dasharray:3 3"/><line x1="510" y1="60" x2="510" y2="190" style="stroke-dasharray:3 3"/></g><g style="stroke:var(--muted);stroke-width:1.2;fill:none"><line x1="40" y1="230" x2="310" y2="230"/><line x1="40" y1="230" x2="40" y2="34"/><line x1="380" y1="60" x2="650" y2="60"/><line x1="380" y1="60" x2="380" y2="290"/></g><g style="fill:none;stroke-width:1.5;stroke:var(--muted);stroke-dasharray:5 4"><line x1="196" y1="86" x2="248" y2="38"/><line x1="419" y1="96" x2="484" y2="156"/></g><g style="fill:none;stroke:#33409E;stroke-width:2.5"><polyline points="40,230 196,86 300,86"/><polyline points="380,156 484,156 614,276"/></g><g style="font:400 12px var(--sans);fill:var(--muted)"><text x="170" y="248" text-anchor="middle">1</text><text x="196" y="264" text-anchor="middle">1+ε</text><text x="318" y="234">r</text><text x="46" y="44">L</text><text x="484" y="52" text-anchor="middle">1−ε</text><text x="510" y="38" text-anchor="middle">1</text><text x="658" y="64">r</text><text x="386" y="286">L</text><text x="250" y="106" text-anchor="middle" style="fill:#33409E">flat, gradient = 0</text><text x="430" y="180" text-anchor="middle" style="fill:#33409E">flat, gradient = 0</text><text x="262" y="34">unclipped</text><text x="400" y="88">unclipped</text></g></svg><figcaption>The clipped objective for one token. Left: a good token stops getting pushed up once it is 20% more likely than before. Right: a bad token stops getting pushed down once it is 20% less likely. The dashed lines are what we would get without clipping.</figcaption></figure>

## What if the model drifts slowly?

**Problem:** clipping keeps every *single* update small, like taking small footsteps. **But even small footsteps can walk you off a cliff if you take thousands of them.**

Over thousands of updates, the LLM can slowly drift away from natural English and start **reward hacking**: finding weird phrases or repetitive patterns that trick the reward model into giving high scores even though the answers read terribly to a human.

**Solution (KL penalty):** before RL starts, we save a frozen copy of the original well-behaved SFT model, called the **reference model (\(\pi_\text{ref}\))**. At every token step \(t\), we compare our training LLM (\(\pi_\theta\)) against \(\pi_\text{ref}\) using **KL divergence**:

\[
D_\text{KL}\left(\pi_\theta(\cdot \mid s_t) \,\|\, \pi_\text{ref}(\cdot \mid s_t)\right) = \sum_{v \in \text{vocab}} \pi_\theta(v \mid s_t) \log \frac{\pi_\theta(v \mid s_t)}{\pi_\text{ref}(v \mid s_t)}
\]

Here \(\pi_\theta(\cdot \mid s_t)\) is the **entire probability distribution** over *all* possible next tokens in the vocabulary at step \(t\) (for example, `{"Paris": 0.30, "London": 0.10, "Lyon": 0.05, ...}`).

Think of KL divergence simply as a **distance score** between the two models' next-token probabilities:

- If \(\pi_\theta\) still predicts the same probabilities as \(\pi_\text{ref}\), then \(D_\text{KL} = 0\) (no penalty).
- The farther \(\pi_\theta\) drifts into unnatural wording, the larger \(D_\text{KL}\) becomes.

In theory, \(D_\text{KL}\) averages \(\log \frac{\pi_\theta}{\pi_\text{ref}}\) over the whole vocabulary. In practice, LLM implementations estimate it cheaply using only the token that was actually generated:

\[
D_\text{KL} \approx \log \pi_\theta(a_t \mid s_t) - \log \pi_\text{ref}(a_t \mid s_t)
\]

Because we **maximize** our objective, subtracting \(\beta\, D_\text{KL}\) penalizes the model whenever it strays too far from \(\pi_\text{ref}\). The weight \(\beta\) controls how strict that penalty is (small \(\beta\) gives the model more freedom to change, large \(\beta\) keeps it closer to \(\pi_\text{ref}\)).

(Note: in OpenAI's original InstructGPT/ChatGPT setup, this penalty was subtracted inside each token's reward before GAE. Many modern PPO and GRPO implementations subtract it directly in the objective, as below.)

## What is the final PPO equation?

\[
\boxed{
\begin{aligned}
L^{\text{PPO}}(\theta) = \sum_{t=1}^{T} \Big[\, &\min\left(r_t(\theta)\, A_t^{\text{GAE}},\ \operatorname{clip}\left(r_t(\theta), 1 - \epsilon, 1 + \epsilon\right) A_t^{\text{GAE}}\right) \\
&- \beta\, D_\text{KL}\left(\pi_\theta(\cdot \mid s_t) \,\|\, \pi_\text{ref}(\cdot \mid s_t)\right) \Big]
\end{aligned}
}
\]

In plain English: **push good tokens up and bad tokens down safely within \(\pm 20\%\) per batch, while paying a penalty whenever the model drifts too far from the original fluent LLM.**

We maximize \(L^{\text{PPO}}\) for the actor (so the PyTorch loss is \(-L^{\text{PPO}}\)), and train the critic alongside it with the same squared error as before:

\[
\mathcal{L}(\phi) = \sum_{t=1}^{T} \left(V_\phi(s_t) - \left(A_t^{\text{GAE}} + V_\text{old}(s_t)\right)\right)^2
\]

## What does PPO look like in code?

```python
# --- Main PPO Training Loop ---

ref_model    = freeze(copy(sft_model))     # frozen reference LLM
reward_model = freeze(reward_model)        # frozen reward model
actor        = copy(sft_model)             # trainable LLM (theta)
critic       = init_critic(sft_model)      # trainable value LLM (phi)

for iteration in range(num_iterations):
    prompts = sample_prompts(batch_size)

    # 1. Generate responses & score once (no weight updates)
    responses, old_probs, ref_probs, rewards, V_old = collect_rollouts(
        actor, critic, ref_model, reward_model, prompts
    )

    # 2. Compute per-token Advantage (GAE) & Critic targets
    advantages, targets = compute_gae(rewards, V_old)

    # 3. Reuse this same batch for K gradient updates
    for epoch in range(K):
        new_probs = actor.token_probs(prompts, responses)
        V         = critic(prompts, responses)

        # PPO Actor Loss: clipped advantage + KL penalty
        r_t        = new_probs / old_probs
        L1         = r_t * advantages
        L2         = clip(r_t, 1 - eps, 1 + eps) * advantages
        L_clip     = min(L1, L2)
        kl         = compute_kl(new_probs, ref_probs)
        actor_loss = -mean(L_clip - beta * kl)

        # Critic Loss: MSE against target returns
        critic_loss = mean((V - targets) ** 2)

        update(actor, actor_loss)
        update(critic, critic_loss)


# --- Helper Functions ---

def collect_rollouts(actor, critic, ref_model, reward_model, prompts):
    responses = actor.generate(prompts)

    # all of these are fixed numbers, no gradient flows through them
    old_probs = actor.token_probs(prompts, responses)
    ref_probs = ref_model.token_probs(prompts, responses)
    R         = reward_model(prompts, responses)
    V_old     = critic(prompts, responses)

    T            = num_tokens(responses)
    rewards      = zeros(T)
    rewards[-1]  = R                       # 0 mid-answer, R at final token

    return responses, old_probs, ref_probs, rewards, V_old


def compute_gae(rewards, V_old, gamma=1.0, lam=0.95):
    T = len(rewards)
    advantages = zeros(T)
    gae = 0

    for t in reversed(range(T)):
        next_v        = V_old[t + 1] if t < T - 1 else 0
        delta         = rewards[t] + gamma * next_v - V_old[t]
        gae           = delta + gamma * lam * gae
        advantages[t] = gae

    targets = advantages + V_old
    return advantages, targets
```

## How does everything fit together?

In the [first blog](post.html?p=reinforcement-learning-in-language-models), we started with a next-token predictor. We taught it to follow instructions with supervised fine-tuning, and we trained a reward model to mimic human preferences. Then we got stuck at one question: our language model generates a response, our reward model gives it a single number, **what exactly do we do with that number?**

Over the last two blogs, we answered it piece by piece. Here is the whole post-training system in one picture.

<figure><svg viewBox="0 0 680 630" width="680" height="630" role="img" aria-label="The full post-training system. Pre-training gives a next-token predictor, supervised fine-tuning makes it follow instructions, and a reward model learns human preferences. Then RL fine-tuning with PPO: prompts go to the policy, which samples responses. The reward model scores each full response, the reference model gives a KL penalty, and the critic predicts the expected reward at each token. Together they give an advantage per token. The PPO update pushes tokens up or down by their advantage, clipped, and also trains the critic. The updated policy takes the next batch. After many rounds we get a helpful assistant that is still a next-token predictor." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><g style="font:600 13px var(--sans)"><rect x="20" y="20" width="190" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="115" y="44" text-anchor="middle" style="fill:var(--ink)">1. Pre-training</text><rect x="245" y="20" width="190" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="340" y="44" text-anchor="middle" style="fill:var(--ink)">2. Supervised fine-tuning</text><rect x="470" y="20" width="190" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="565" y="44" text-anchor="middle" style="fill:var(--ink)">3. Reward model</text><rect x="10" y="110" width="660" height="510" rx="12" style="fill:none;stroke:var(--muted);stroke-width:1.2;stroke-dasharray:6 5"/><text x="26" y="134" style="fill:var(--ink)">4. RL fine-tuning with PPO</text><rect x="40" y="150" width="150" height="46" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="115" y="178" text-anchor="middle" style="fill:var(--ink)">Prompts</text><rect x="240" y="145" width="200" height="56" rx="8" style="fill:var(--accent-soft);stroke:#33409E;stroke-width:2"/><text x="340" y="169" text-anchor="middle" style="fill:#33409E;font-weight:700">Policy (LLM π_θ)</text><rect x="40" y="250" width="180" height="62" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2;stroke-dasharray:5 4"/><text x="130" y="272" text-anchor="middle" style="fill:var(--ink)">Reward model</text><rect x="250" y="250" width="180" height="62" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2;stroke-dasharray:5 4"/><text x="340" y="272" text-anchor="middle" style="fill:var(--ink)">Reference model</text><rect x="460" y="250" width="180" height="62" rx="8" style="fill:var(--accent-soft);stroke:#33409E;stroke-width:2"/><text x="550" y="272" text-anchor="middle" style="fill:#33409E;font-weight:700">Critic (V_φ)</text><rect x="170" y="350" width="340" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="340" y="374" text-anchor="middle" style="fill:var(--ink)">Advantage per token</text><rect x="120" y="440" width="440" height="72" rx="8" style="fill:var(--accent-soft);stroke:#33409E;stroke-width:2"/><text x="340" y="463" text-anchor="middle" style="fill:#33409E;font-weight:700">PPO update</text><rect x="150" y="550" width="380" height="50" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="340" y="571" text-anchor="middle" style="fill:var(--ink)">After many rounds: a helpful assistant</text></g><g style="font:400 12px var(--sans);fill:var(--muted)" text-anchor="middle"><text x="115" y="62">next-token predictor</text><text x="340" y="62">follows instructions</text><text x="565" y="62">learns human preferences</text><text x="340" y="187">samples a response</text><text x="130" y="290">frozen, from step 3</text><text x="130" y="305">scores the full response</text><text x="340" y="290">frozen copy of the SFT model</text><text x="340" y="305">KL penalty: don't drift</text><text x="550" y="290">trained</text><text x="550" y="305">expected reward at each token</text><text x="340" y="392">better or worse than expected? (TD + GAE)</text><text x="340" y="482">push each token up or down by its advantage,</text><text x="340" y="499">clipped, reusing the batch a few times; train the critic</text><text x="340" y="588">still a next-token predictor</text></g><g style="font:400 12px var(--sans);fill:#33409E"><text x="348" y="100">starts from SFT</text><text x="452" y="166">updated policy, next batch</text></g><g style="stroke:var(--muted);stroke-width:1.4;fill:none"><line x1="210" y1="48" x2="241" y2="48"/><line x1="435" y1="48" x2="466" y2="48"/><line x1="340" y1="76" x2="340" y2="141"/><line x1="190" y1="173" x2="236" y2="173"/><polyline points="340,201 340,226 130,226 130,246"/><line x1="340" y1="226" x2="340" y2="246"/><polyline points="340,226 550,226 550,246"/><polyline points="130,312 130,330 340,330 340,346"/><line x1="340" y1="312" x2="340" y2="330"/><polyline points="550,312 550,330 340,330"/><line x1="340" y1="406" x2="340" y2="436"/><line x1="340" y1="512" x2="340" y2="546"/></g><polyline points="560,476 655,476 655,173 444,173" style="fill:none;stroke:#33409E;stroke-width:1.6;stroke-dasharray:5 4"/><g style="fill:var(--muted)"><path d="M245,48 L237.8,44.5 L237.8,51.5 Z"/><path d="M470,48 L462.8,44.5 L462.8,51.5 Z"/><path d="M340,145 L336.5,137.8 L343.5,137.8 Z"/><path d="M240,173 L232.8,169.5 L232.8,176.5 Z"/><path d="M130,250 L126.5,242.8 L133.5,242.8 Z"/><path d="M340,250 L336.5,242.8 L343.5,242.8 Z"/><path d="M550,250 L546.5,242.8 L553.5,242.8 Z"/><path d="M340,350 L336.5,342.8 L343.5,342.8 Z"/><path d="M340,440 L336.5,432.8 L343.5,432.8 Z"/><path d="M340,550 L336.5,542.8 L343.5,542.8 Z"/></g><path d="M440,173 L447.2,169.5 L447.2,176.5 Z" style="fill:#33409E"/></svg><figcaption>The full post-training system. The blue boxes are trained, the dashed boxes stay frozen. The RL loop repeats over many batches of prompts.</figcaption></figure>

Each piece is there to fix one problem we ran into:

1. **We start from the SFT model.** It becomes our policy, the model we train. We also keep a frozen copy of it as the reference model.
2. **The policy samples responses for a batch of prompts.** *Can't we just backpropagate the reward?* No, sampling is in the way. Instead, we push up or down the log probability of the tokens the model actually generated ([Policy Gradients](post.html?p=policy-gradients)).
3. **The reward model scores each full response.** *But is that score good or bad?* A reward on its own can't tell us.
4. **The critic predicts the expected reward after every token.** Comparing what we got with what the critic expected gives us the advantage, and TD errors and GAE spread it over the tokens. *Which tokens deserve the credit or the blame?* The ones where the critic changed its mind.
5. **The PPO update pushes each token up or down by its advantage.** The ratio \(r_t(\theta)\) lets us reuse the same batch a few times, clipping keeps each step small, and the KL penalty keeps the policy close to the reference model so it doesn't learn to trick the reward model.
6. **The critic is trained at the same time** with a simple squared error, so its predictions keep up with the policy. Then we take the next batch and repeat.

And after all of this, our language model is still doing exactly what we discussed at the beginning of the first blog. It predicts the next token, appends it to the sequence, and repeats. **What has changed is the probability distribution it has learned over which token should come next.**

PPO needs four models and an RL loop. In the [next blog](post.html?p=direct-preference-optimization), we will ask: can we skip the reward model and RL completely, and learn straight from human preferences?

## References

- John Schulman, Philipp Moritz, Sergey Levine, Michael Jordan, Pieter Abbeel. [High-Dimensional Continuous Control Using Generalized Advantage Estimation](https://arxiv.org/abs/1506.02438), 2015.
- John Schulman, Filip Wolski, Prafulla Dhariwal, Alec Radford, Oleg Klimov. [Proximal Policy Optimization Algorithms](https://arxiv.org/abs/1707.06347), 2017.
- Long Ouyang et al. [Training Language Models to Follow Instructions with Human Feedback](https://arxiv.org/abs/2203.02155), 2022.
