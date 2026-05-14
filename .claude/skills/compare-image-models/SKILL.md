---
name: compare-image-models
description: Side-by-side comparison framework for face-preserving image generation models. Use when choosing between InstantID, PhotoMaker, FLUX, IP-Adapter etc. for a specific use case.
---

# Compare Image Models

A structured comparison framework for selecting a face-preserving image-gen model.

## When to use
- Initial model selection for the product
- Re-evaluating after a new model release
- Cost-driven decision: "we're spending too much, find a cheaper option with acceptable quality"
- Quality-driven: "users complain faces don't look like them"

## Comparison axes

| Axis | What to measure | How |
|---|---|---|
| **Identity fidelity** | Does output look like the reference? | Run 5 references → 3 outputs each → human rating 1-5 |
| **Pose flexibility** | Can it produce varied angles/poses? | Same ref, prompts: front / 3/4 / profile / sitting / standing |
| **Style range** | Outdoor / studio / casual / formal — does it adapt? | 5 distinct scene prompts per model |
| **Failure rate** | % of generations unusable (mangled face, wrong identity, NSFW false-positive blocks) | Sample 50, count failures |
| **Cost per usable image** | Total cost ÷ (generations × usable %) | Track on dashboard from day one |
| **Latency (p50, p95)** | Time from API call to first image | Log per-call |
| **Cold-start behavior** | First call after idle | Test after 10min idle, compare |
| **NSFW guardrails** | Does it block legitimate dating photos? | Test with bathing-suit/gym refs |
| **Provider terms** | Does provider retain/train on inputs? | Read ToS + model card |

## Models to evaluate (default short list, 2026)

| Model | Provider | ~Cost/img | Strength | Weakness |
|---|---|---|---|---|
| **InstantID** | fal.ai, Replicate | $0.01-0.05 | Strong identity from 1 ref | Limited pose variety alone |
| **PhotoMaker v2** | fal.ai | $0.001/sec compute | Multi-ref, varied poses | Slower, needs >=3 refs |
| **PuLID-FLUX** | fal.ai, Replicate | $0.02-0.04 | High fidelity + FLUX quality | Newer, less battle-tested |
| **IP-Adapter FaceID Plus** | self-host or Replicate | $0.01-0.03 | Flexible base model | Identity drift on extreme poses |
| **FLUX.1 Kontext** | fal.ai | $0.03/MP | Edits real photos, photo realism | Pricier, edit-not-generate paradigm |

(Verify pricing each run — `WebSearch` for "{model} pricing 2026")

## Decision template

```
USE CASE: [e.g. "generate 3 lifestyle photos per paying user, expect 1k users/day"]

FINALISTS: [2-3 from short list]

COMPARISON RUN:
- Reference set: 10 user-style photos (varied lighting/age/etc.)
- Per model: 3 prompts × 3 generations = 9 outputs per ref = 90 outputs/model
- Rated by 3 humans on identity (1-5) and quality (1-5)

RESULTS TABLE:
[Model | Identity avg | Quality avg | Failure % | Cost/usable | Latency p95]

RECOMMENDATION: [pick]
RATIONALE: [2-3 sentences citing the table]
RISK: [what could change this — e.g. new model release, cost spike, ToS change]
```

## Anti-patterns
- Picking based on Twitter/Reddit hype without your own A/B
- Optimizing cost before validating quality
- Ignoring failure rate (a $0.005 image with 40% failures is more expensive than a $0.02 image with 5% failures)
- One-time evaluation — re-run quarterly, the field moves fast
