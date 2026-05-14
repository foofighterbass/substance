---
name: generate-image-prompt
description: Build a structured face-preserving image generation prompt from user inputs. Use when constructing prompts for InstantID / PhotoMaker / FLUX / IP-Adapter portrait generation.
---

# Generate Image Prompt

Builds a slot-based prompt for face-preserving portrait generation, optimized for dating profile photos.

## When to use
- Need to construct a prompt for InstantID, PhotoMaker, IP-Adapter, FLUX-based identity-preservation pipeline
- Generating multiple variants (different scenes/styles) from a single user reference
- Building the prompt-template library for the bot's image generation backend

## Inputs needed
1. **Subject descriptor** — age range, build, hair, ethnicity (only if user provided), distinguishing features
2. **Target persona** — what kind of vibe (outdoorsy / professional / artistic / casual)
3. **Scene** — where (cafe / park / studio / city street / mountain hike)
4. **Mood & lighting** — golden hour / soft indoor / overcast / studio
5. **Camera framing** — headshot / chest-up / 3/4 / full body
6. **Wardrobe** — specific items if known
7. **Negative constraints** — what to avoid (NSFW, weapons, brand logos, distorted hands)

## Template

```
SUBJECT: a {age} year old {build} {gender} with {hair} hair{, distinguishing}
SCENE: {scene_description}, {lighting}, {time_of_day}
FRAMING: {shot_type}, {composition_note}
WARDROBE: {wardrobe_items}
STYLE: photorealistic, {camera_lens}, {film_or_digital_aesthetic}
QUALITY: high detail, natural skin texture, sharp focus on face
NEGATIVE: low quality, blurry, distorted face, extra limbs, text, watermark, oversaturated, plastic skin, NSFW, weapons, brand logos
```

## Output: 3+ prompt variants per request

For a single user, always produce variants across:
- **Variant A: outdoor casual** — coffee shop / park / urban street, daytime, candid
- **Variant B: lifestyle hobby** — gym / kitchen / hiking, in-action, authentic
- **Variant C: polished social** — bar / restaurant / event, evening, slightly elevated

## Provider-specific tweaks
- **InstantID**: prefer 50-100 token prompts, weight toward subject + scene; ControlNet pose conditioning if poses look unnatural
- **PhotoMaker**: use the trigger token `img` after subject (`a man img wearing...`)
- **FLUX**: more verbose natural-language prompts work better, less reliance on tag-style
- **IP-Adapter FaceID**: keep face_image_strength 0.7-0.9 for identity, 1.0 makes it stiff

## Anti-patterns
- Stacking >5 stylistic modifiers (vintage + cinematic + bokeh + golden hour + 35mm + grain) — model ignores most
- Generic scenes ("nice background") — be specific
- Mentioning the user's name or any PII in the prompt
- "Attractive", "handsome", "model" — these bias toward generic plastic faces; describe scene/mood instead

## Output format

```
VARIANT A — Outdoor Casual
PROMPT: [full prompt]
NEGATIVE: [negative prompt]
PARAMS: model=instantid, steps=30, cfg=5, ip_adapter_strength=0.8

VARIANT B — Lifestyle / Hobby
[...]

VARIANT C — Polished Social
[...]
```
