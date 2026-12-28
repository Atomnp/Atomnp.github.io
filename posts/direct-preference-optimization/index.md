---
title: "Direct Preference Optimization (DPO)"
date: "2026-12-28"
tags: [llm, rlhf, dpo, preference-optimization]
---

<style>
.post-body figure svg{max-width:100%;height:auto}
.post-body figcaption{text-align:center;color:var(--muted);font-size:.9rem;margin-top:8px}
</style>

In my blog about [RL in Language Models](post.html?p=reinforcement-learning-in-language-models), we talked about reward modeling: how OpenAI used RLHF to turn a preference dataset into a separate **reward model** using supervised training, and then used that reward model for RL fine-tuning with **PPO**.

Now here is an interesting question.

Imagine we already have an LLM that finished SFT, and we deployed it to production for 5 months. Sometimes, when a user asks a question, we generate **two** responses and ask our faithful users which response they prefer.

Over 5 months, we build a preference dataset of **1 million rows** that looks like this:

```text
(Prompt, Preferred response, Rejected response)
```

OpenAI's approach with ChatGPT was to train a separate reward model on this dataset and then run reinforcement learning (PPO) with 4 models in memory to update the LLM's weights.

## Can we skip the reward model and RL?

Can we skip them completely, and use this preference dataset to **directly update the weights of our LLM**? Something as simple as this: take one prompt along with its preferred response and its rejected response, pass them to our LLM, and say: *"The first one is preferred, the second one is rejected. Please update your weights so that the chance of producing the first one goes UP and the chance of producing the second one goes DOWN."*

<figure><svg viewBox="0 0 680 490" width="680" height="490" role="img" aria-label="DPO in one picture: one row from the preference dataset, with a prompt, a winner and a loser, goes to the current trainable LLM and to the frozen SFT LLM. We compare how much the current LLM boosted each response: the winner score r_w is pushed up and the loser score r_l is pushed down. The DPO loss is minus log sigmoid of beta times r_w minus r_l. The LLM weights are updated directly, with no reward model, no critic and no RL." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><g style="font:600 13px var(--sans)"><rect x="170" y="20" width="340" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="340" y="44" text-anchor="middle" style="fill:var(--ink)">One row from the preference dataset</text><rect x="60" y="120" width="250" height="56" rx="8" style="fill:var(--accent-soft);stroke:#33409E;stroke-width:2"/><text x="185" y="144" text-anchor="middle" style="fill:#33409E;font-weight:700">Current LLM (π_θ)</text><rect x="370" y="120" width="250" height="56" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2;stroke-dasharray:5 4"/><text x="495" y="144" text-anchor="middle" style="fill:var(--ink)">Frozen SFT LLM (π_ref)</text><rect x="140" y="220" width="400" height="76" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="340" y="243" text-anchor="middle" style="fill:var(--ink)">Compare how much π_θ boosted each one</text><rect x="140" y="330" width="400" height="50" rx="8" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="340" y="360" text-anchor="middle" style="fill:var(--ink)">DPO loss = −log σ( β (r_w − r_l) )</text><rect x="140" y="414" width="400" height="60" rx="8" style="fill:var(--accent-soft);stroke:#33409E;stroke-width:2"/><text x="340" y="438" text-anchor="middle" style="fill:#33409E;font-weight:700">Update the LLM weights θ directly</text></g><g style="font:400 12px var(--sans);fill:var(--muted)" text-anchor="middle"><text x="340" y="62">(prompt x, winner y_w, loser y_l)</text><text x="185" y="162">trainable</text><text x="495" y="162">never changes</text><text x="340" y="263">r_w (winner score) → push UP</text><text x="340" y="281">r_l (loser score) → push DOWN</text><text x="340" y="457">no reward model, no critic, no RL</text></g><g style="stroke:var(--muted);stroke-width:1.4;fill:none"><polyline points="340,76 340,98 185,98 185,116"/><polyline points="340,98 495,98 495,116"/><polyline points="185,176 185,198 340,198 340,216"/><polyline points="495,176 495,198 340,198"/><line x1="340" y1="296" x2="340" y2="326"/><line x1="340" y1="380" x2="340" y2="410"/></g><g style="fill:var(--muted)"><path d="M185,120 L181.5,112.8 L188.5,112.8 Z"/><path d="M495,120 L491.5,112.8 L498.5,112.8 Z"/><path d="M340,220 L336.5,212.8 L343.5,212.8 Z"/><path d="M340,330 L336.5,322.8 L343.5,322.8 Z"/><path d="M340,414 L336.5,406.8 L343.5,406.8 Z"/></g></svg><figcaption>DPO uses only two models: the LLM we train and a frozen copy of the SFT model.</figcaption></figure>

Let's build the exact loss function for this step by step.

## How likely is the LLM to produce a sequence?

First, how do we measure how likely our LLM is to generate a full response \(y = (a_1, a_2, \dots, a_T)\) for a prompt \(x\)?

Since an LLM predicts one token at a time, we can calculate the probability of the whole sequence simply by multiplying the probabilities of every token in the response:

\[
\pi(y \mid x) = \pi(a_1 \mid s_1) \times \pi(a_2 \mid s_2) \times \dots \times \pi(a_T \mid s_T) = \prod_{t=1}^{T} \pi(a_t \mid s_t)
\]

In practice, multiplying 100 small probabilities together gives a tiny number that underflows to 0 on a computer. So we take the **log**, turning multiplication into a clean sum of token log probabilities:

\[
\log \pi(y \mid x) = \sum_{t=1}^{T} \log \pi(a_t \mid s_t)
\]

## How do we turn a preference into a loss?

Suppose we have two scores for a prompt \(x\):

- \(r_w\): a score for how much our model favors the **winning** response \(y_w\)
- \(r_l\): a score for how much our model favors the **losing** response \(y_l\)

Our goal is simple: we want to **maximize** \(r_w - r_l\), making the winning score much higher than the losing score.

Instead of maximizing \(r_w - r_l\) directly (which has no stopping point and would keep distorting the model on easy examples it already mastered), we convert \(r_w - r_l\) into a **probability** using the **sigmoid** function \(\sigma(z) = \frac{1}{1 + e^{-z}}\):

\[
P(\text{model prefers winner over loser}) = \sigma(r_w - r_l)
\]

- If \(r_w\) is much bigger than \(r_l\), \(\sigma(r_w - r_l)\) approaches 1 (100%).
- If \(r_w = r_l\) (a tie), \(\sigma(0) = 0.5\) (50%).
- If \(r_w\) is smaller than \(r_l\) (wrong!), \(\sigma(r_w - r_l)\) drops toward 0.

Now we apply the standard **cross-entropy loss** (\(-\log P\)):

\[
\mathcal{L} = -\log \sigma(r_w - r_l)
\]

Look how nicely this behaves:

- When the model is **already right** (\(P \approx 1\)), the loss is \(-\log(1) = 0\) and flattens out, so the model stops obsessing over easy examples.
- When the model is **wrong** (\(P \approx 0\)), the loss \(-\log(P)\) becomes huge and steep, pushing hard to fix the mistake.

## How do we calculate the two scores?

Now, what should \(r_w\) and \(r_l\) be?

If we only used our new model's raw log probability \(\log \pi_\theta(y \mid x)\), the model could drift far away from normal English (just like PPO without a KL penalty). So we keep a frozen copy of our original SFT model, called the **reference model (\(\pi_\text{ref}\))**, and measure how much the new model's log probability moved **compared to the reference model**:

\[
r_w = \log \pi_\theta(y_w \mid x) - \log \pi_\text{ref}(y_w \mid x)
\]

\[
r_l = \log \pi_\theta(y_l \mid x) - \log \pi_\text{ref}(y_l \mid x)
\]

Using the basic log rule \(\log(a) - \log(b) = \log(a/b)\), we can rewrite these cleanly as log ratios:

\[
r_w = \log \frac{\pi_\theta(y_w \mid x)}{\pi_\text{ref}(y_w \mid x)}, \qquad r_l = \log \frac{\pi_\theta(y_l \mid x)}{\pi_\text{ref}(y_l \mid x)}
\]

Plugging \(r_w\) and \(r_l\) into \(-\log \sigma(r_w - r_l)\) gives:

\[
\mathcal{L} = -\log \sigma\left(\log \frac{\pi_\theta(y_w \mid x)}{\pi_\text{ref}(y_w \mid x)} - \log \frac{\pi_\theta(y_l \mid x)}{\pi_\text{ref}(y_l \mid x)}\right)
\]

## What does β do?

Finally, we add a single hyperparameter \(\beta\) in front of the difference to control **how far our model is allowed to drift from \(\pi_\text{ref}\)**:

\[
\boxed{\mathcal{L}^{\text{DPO}}(\theta) = -\log \sigma\left(\beta \left[\log \frac{\pi_\theta(y_w \mid x)}{\pi_\text{ref}(y_w \mid x)} - \log \frac{\pi_\theta(y_l \mid x)}{\pi_\text{ref}(y_l \mid x)}\right]\right)}
\]

- **Large \(\beta\):** even a tiny shift away from \(\pi_\text{ref}\) makes \(\beta (r_w - r_l)\) big, so the sigmoid quickly hits about 1 and the loss drops to 0. The model **stops early and stays very close to \(\pi_\text{ref}\)**.
- **Small \(\beta\):** the model has to push \(r_w - r_l\) much further before the sigmoid saturates, giving it **more freedom to move away from \(\pi_\text{ref}\)**.

So the idea is clear: once we collect a preference dataset, we can use **DPO** to update our model directly without training a reward model or running an RL loop, using just 2 models (`actor` and a frozen `ref_model`) and standard supervised backpropagation.

*Fun side note (why DPO can get verbose):* because \(\log \frac{\pi_\theta(y \mid x)}{\pi_\text{ref}(y \mid x)}\) **sums** over all \(T\) tokens instead of averaging by \(T\), a 200-token response where each token gets a small positive boost accumulates a much bigger sum than a crisp 20-token response. This verbosity effect was documented by some of the original DPO authors themselves in [Disentangling Length from Quality in DPO (Park et al., 2024)](https://arxiv.org/abs/2403.19159), and later motivated length-normalized variants like [SimPO (Meng et al., 2024)](https://arxiv.org/abs/2405.14734).

## What does DPO look like in code?

```python
# --- Main DPO Training Loop ---

ref_model = freeze(copy(sft_model))        # frozen reference LLM
actor     = copy(sft_model)                # trainable LLM (theta)

for prompts, winners, losers in preference_dataset:
    log_pi_w  = sequence_log_prob(actor, prompts, winners)
    log_pi_l  = sequence_log_prob(actor, prompts, losers)
    log_ref_w = sequence_log_prob(ref_model, prompts, winners)
    log_ref_l = sequence_log_prob(ref_model, prompts, losers)

    r_w  = log_pi_w - log_ref_w
    r_l  = log_pi_l - log_ref_l
    loss = -mean(log(sigmoid(beta * (r_w - r_l))))

    update(actor, loss)


def sequence_log_prob(model, prompts, responses):
    token_probs = model.token_probs(prompts, responses)
    return sum(log(token_probs))           # sum over response tokens only
```

(Mathematically, in the ideal case with infinite data, the DPO paper proved this exact loss reaches the same optimal solution as the KL-constrained reward maximization that PPO is trying to solve, without ever training a separate reward model. In practice, with finite datasets, skipping the reward model comes with an important trade-off.)

## Why do labs still train a reward model and run RL?

If DPO is this simple, why do top labs still train reward models and run online RL like PPO or GRPO?

The biggest difference comes down to **offline vs. online learning**:

- **DPO is offline** because it only trains on a **fixed, pre-collected dataset** (like our 1 million production rows). During training, the LLM never generates fresh responses. It is like learning chess only by reading a book of other people's games: as our model changes, it can start making brand-new mistakes that are nowhere in our static dataset, and DPO gives it zero feedback on them.
- **Reward model + RL (PPO / GRPO) is online** because the LLM generates **its own fresh responses** at every iteration, makes **its own exact mistakes**, and gets immediate feedback from the reward model (or a math/code verifier).

Three other practical advantages of reward model + RL:

1. **Scale to millions of unlabeled prompts:** once we train a reward model, we can feed millions of brand-new unlabeled prompts to our LLM and let the reward model score its explorations automatically.
2. **Avoids DPO's probability-drop quirk ("likelihood displacement"):** because all possible responses must sum to 100% and DPO only optimizes the gap \(r_w - r_l\), crushing the loser down can accidentally pull the winner's probability down too (for example, the loser drops from 50% to 0.5% while the winner drops from 40% to 20%). The gap is still huge, so DPO thinks training went great, while the leftover probability mass leaks into weird unseen responses that DPO never generates. This failure mode was shown both mathematically and experimentally in [Unintentional Unalignment: Likelihood Displacement in DPO (Razin et al., 2024)](https://arxiv.org/abs/2410.08847). Online RL catches and fixes this immediately on the next rollout.
3. **Unlocks new reasoning strategies:** for math, coding, and multi-step reasoning (especially with verifiable rewards, RLVR), online trial and error lets models discover completely new problem-solving strategies that never existed in any static human dataset.

<figure><svg viewBox="0 0 680 300" width="680" height="300" role="img" aria-label="Likelihood displacement example. Before training, the winner has 40 percent probability, the loser 50 percent and everything else 10 percent. After DPO training, the winner drops to 20 percent, the loser to 0.5 percent, and everything else grows to 79.5 percent." style="display:block;max-width:680px;width:100%;height:auto;margin:0 auto"><rect x="228" y="16" width="14" height="14" style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"/><text x="248" y="28" style="font:400 12px var(--sans);fill:var(--muted)">before training</text><rect x="378" y="16" width="14" height="14" style="fill:#33409E"/><text x="398" y="28" style="font:400 12px var(--sans);fill:var(--muted)">after DPO</text><g style="fill:var(--surface);stroke:var(--muted);stroke-width:1.2"><rect x="112" y="160" width="50" height="80"/><rect x="282" y="140" width="50" height="100"/><rect x="452" y="220" width="50" height="20"/></g><g style="fill:#33409E"><rect x="178" y="200" width="50" height="40"/><rect x="348" y="239" width="50" height="1"/><rect x="518" y="81" width="50" height="159"/></g><line x1="80" y1="240" x2="600" y2="240" style="stroke:var(--muted);stroke-width:1.2"/><g style="font:400 12px var(--sans);fill:var(--muted)" text-anchor="middle"><text x="137" y="154">40%</text><text x="203" y="194">20%</text><text x="307" y="134">50%</text><text x="373" y="233">0.5%</text><text x="477" y="214">10%</text><text x="543" y="75" style="fill:#33409E;font-weight:700">79.5%</text></g><g style="font:600 13px var(--sans);fill:var(--ink)" text-anchor="middle"><text x="170" y="262">winner y_w</text><text x="340" y="262">loser y_l</text><text x="510" y="262">everything else</text></g><g style="font:400 12px var(--sans);fill:var(--muted)" text-anchor="middle"><text x="170" y="280">drops too</text><text x="340" y="280">crushed</text><text x="510" y="280">unseen responses</text></g></svg><figcaption>Likelihood displacement. The gap between the winner and the loser grew, so the DPO loss is happy, but most of the probability went to responses that are in neither column.</figcaption></figure>

## Which one do labs use today?

In practice today, **both are used together**: DPO (used by Meta in Llama 3, Alibaba in Qwen 2.5, and AllenAI in Tülu 3) is the fast, stable workhorse for aligning chat tone, helpfulness, and safety from preference datasets, while online RL (PPO / GRPO + RLVR) powers the big leaps in reasoning.

## What is the key takeaway?

Classic RLHF with PPO is expensive and fragile: just to learn from `(prompt, winner, loser)` preference pairs, we have to train a separate reward model, keep four full-sized LLMs in memory, and run a slow online RL loop. **DPO** solves this by removing the reward model, the critic, and the RL loop completely, letting us align our LLM directly on preference pairs using a simple, stable supervised loss with only two models (our trainable LLM and a frozen SFT copy). The catch is that DPO is purely offline: because the model never generates fresh responses during training, it cannot explore new solutions, cannot correct brand-new mistakes outside its static dataset, and is vulnerable to quirks like verbosity and likelihood displacement, which is why online RL (PPO and GRPO) is still needed to push reasoning further.

## References

- Rafael Rafailov, Archit Sharma, Eric Mitchell, Stefano Ermon, Christopher D. Manning, Chelsea Finn. [Direct Preference Optimization: Your Language Model is Secretly a Reward Model](https://arxiv.org/abs/2305.18290), 2023.
- Ryan Park, Rafael Rafailov, Stefano Ermon, Chelsea Finn. [Disentangling Length from Quality in Direct Preference Optimization](https://arxiv.org/abs/2403.19159), 2024.
- Yu Meng, Mengzhou Xia, Danqi Chen. [SimPO: Simple Preference Optimization with a Reference-Free Reward](https://arxiv.org/abs/2405.14734), 2024.
- Noam Razin et al. [Unintentional Unalignment: Likelihood Displacement in Direct Preference Optimization](https://arxiv.org/abs/2410.08847), 2024.
- Long Ouyang et al. [Training Language Models to Follow Instructions with Human Feedback](https://arxiv.org/abs/2203.02155), 2022.
