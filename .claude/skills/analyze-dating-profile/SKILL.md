---
name: analyze-dating-profile
description: Score a dating profile (photos + bio) and produce a prioritized list of weaknesses. Use when the user wants feedback on a profile, debugging poor performance, or before-after comparison.
---

# Analyze Dating Profile

A structured rubric for evaluating dating profiles. Produces a 0-100 score plus a ranked list of fixes.

## When to use
- User uploads a profile (photos + bio text) and asks for feedback
- Comparing pre/post improvement
- Validating output of `profile-copywriter` and `ai-image-engineer` against a quality bar

## Inputs needed
- Photos (or descriptions of photos): how many, what kinds, quality
- Bio text (full)
- Target platform (Tinder / Bumble / Hinge / Mamba / etc.)
- Target audience (age range, geography)

## Rubric (0-5 per dimension, 8 dimensions, score = sum × 2.5)

### Photos (40 pts max)
1. **Variety** — multiple settings, outfits, activities (not 5 selfies)
2. **Face clarity** — at least one clear, well-lit face shot, no sunglasses/hat in #1
3. **Authentic expression** — genuine smile or natural expression, not posed
4. **Lifestyle signal** — at least one photo showing a hobby/activity/social context

### Bio (40 pts max)
5. **Specificity** — concrete details (place, hobby, weird fact) over generic adjectives
6. **Voice** — sounds like a person, not a CV. Some asymmetry, some humor or personality
7. **Hook** — opens with something memorable; not "Hi, I'm X and I love Y"
8. **CTA / accessibility** — easy way to start a conversation (question, prompt, specific reference)

### Bonus / penalty (±20 pts)
- +5: rare authentic detail that creates conversation hook
- −5: any cliché ("fluent in sarcasm", "looking for someone who can keep up")
- −10: any obvious AI tells (em-dash overuse, perfect parallel structure, "in a world where")
- −5: emoji wall or all-caps anywhere

## Output format

```
SCORE: 67/100

TOP 3 FIXES (ranked by impact):
1. [PHOTO] Replace photo #2 (sunglasses, no eye contact) with a clear face shot
2. [BIO] Cut "passionate about life and adventure" — replace with specific anchor
3. [BIO] Add a soft CTA (question / specific prompt) to make replies easier

PASSING:
- Photo #1 strong (clear face, genuine smile, good lighting)
- Bio length appropriate for platform

DETAILED BREAKDOWN:
[per-dimension scores with one-line justification each]
```

## Notes
- Score is calibration, not gospel. The ranked fixes matter more than the number.
- For RU market, adjust expectations: bios tend longer on Mamba, shorter on TG dating bots.
- Always cite which dimension each fix targets so the user understands the model.
