# AI prompting for caricature-style images (GPT image, Midjourney, Flux, SDXL), with character consistency

Researched 2026-12-07. Most prompt-craft sources are vendor or community blogs, not official docs. Official sources: Midjourney docs (Omni Reference, Community Guidelines) and OpenAI Usage Policies.

## 1. Prompt keywords and structures per sub-style

### Takeaway
The reliable recipe is "caricature of [subject], exaggerating [named features], [style/medium], [mood]". Naming the exact features and proportions to exaggerate matters more than the word "exaggerated". Proportion words like "big head, small body" plus a mood word like "playful" keep results in caricature territory.

### Cited Findings
- A good caricature prompt names which features to enlarge, the style and the mood. The common pattern is "Caricature of [subject], exaggerated features, [style], [mood]." — [OpenArt](https://openart.ai/blog/midjourney-prompts-for-caricature/)
- Naming concrete features or props (for example "exaggerated quill and spectacles") gives clearer, funnier results than a generic "exaggerated". Example: "Caricature of a famous writer, exaggerated quill and spectacles, literary, vibrant colors." — [Magica](https://magica.com/blog/midjourney-prompts-for-caricature)
- "Big head, small body" is called one of the most reliable caricature keywords in Midjourney, and "playful" keeps results light rather than grotesque. This is from the Japanese edition of OpenArt's page; I could not verify it in English. — [OpenArt (ja)](https://openart.ai/ja/blog/midjourney-prompts-for-caricature/)
- To make a result less photoreal, add "illustrated caricature, clean cartoon lines, hand-drawn look". To make it less distorted, ask for "subtle exaggeration" and name the features that should stay natural. — [vmake.ai](https://vmake.ai/blog/chatgpt-caricature-prompt)
- The 2026 viral ChatGPT caricature prompt was "Create a caricature of me and my job based on everything you know about me", customized with profession, style (cartoon, comic, digital illustration), mood (fun, professional, quirky) and work-related background props. — [Analytics Vidhya, Feb 2026](https://www.analyticsvidhya.com/blog/2026/02/chatgpt-caricature-image/); [Creative Bloq](https://www.creativebloq.com/ai/ai-art/this-viral-ai-caricature-trend-is-everywhere-heres-how-to-make-one-in-chatgpt)
- For SDXL and Flux, there are caricature LoRAs with trigger words. SDXL "caricature" (photoreal caricature, trained on closeup, half-body and full-body framings) — [Blib-la caricature_lora_sdxl](https://huggingface.co/Blib-la/caricature_lora_sdxl). Flux LoRA trigger "CCTUR3" (oversized heads, emphasized features; license flux-1-dev-non-commercial) — [TheAwakenOne/caricature](https://huggingface.co/TheAwakenOne/caricature). Flux.1 D LoRA trigger "CRCTR" — [Muapi caricature-flux-lora](https://huggingface.co/Muapi/caricature-flux-lora)

### Inferences
These sub-style keyword sets are my own synthesis. No source tested them directly, so test before relying on them.
- **Editorial ink:** "editorial caricature, pen and ink, cross-hatching, loose ink wash, newspaper op-ed illustration, off-white paper, limited palette". Add "single spot color" for brand fit.
- **Digital painted big-head:** "digital painted caricature, oversized head about 1/3 of body height, small body, visible brush strokes, soft rim light, gouache texture".
- **3D caricature:** "3D caricature figurine, stylized sculpt, exaggerated nose and chin, subsurface skin, soft studio light". Avoid "cute", "Pixar" and "chibi" if you want caricature rather than mascot.
- **Flat vector:** "flat vector caricature, bold simple shapes, no gradients, thick outline, limited 4-color palette".
- Prompt structure for this repo's 4-block art-director prompts: Subject + named exaggerations → Style/medium → Composition (9:16, head in upper-middle safe zone) → Mood/light (late night, dim lamp).

### Gaps
- No official Midjourney or OpenAI guide on caricature prompting exists. All recipes come from blogs or community sources.
- No head-to-head test across models for each sub-style was found.

## 2. Keeping one fictional caricature character consistent

### Takeaway
The standard workflow is: write a short character spec, make one clean master image, expand it into a turnaround/expression sheet, then attach crops or the sheet as references in every later generation. In Midjourney V7, use `--oref` (one image, `--ow` 1–1000, default 100). For Flux and SDXL, train a character LoRA when references alone drift.

### Cited Findings
- **fal.ai workflow:** short spec → one clean source image → multi-angle turnaround sheet → crops used as references → train a LoRA if still needed. — [fal.ai](https://fal.ai/learn/tools/ai-character-consistency)
- Making a whole sheet from one prompt gives less control. Build the master image first, then ask for "the same character from the following angles" with the master attached. — [Kapwing](https://www.kapwing.com/resources/how-to-create-a-character-reference-sheet-with-ai/)
- A GPT Image 2 turnaround works as one prompt: front, side and back in a labeled layout, A-pose, studio light, 3:2 canvas. If the views drift, re-upload the base image as a reference. — [Dreamina](https://dreamina.capcut.com/resource/gpt-image-2-for-character-turnaround-sheets)
- **Midjourney Omni Reference (V7):** `--oref <url>`, one image only. `--ow` ranges 1–1000 with a default of 100. Midjourney advises staying below about 400 unless needed, since quality can degrade. A high stylize or exp value needs a higher `--ow`. Low values (about 25) work for style transfer, such as photo to cartoon, as long as the prompt spells out the features to keep. It is compatible with sref, personalization and moodboards, but not with Vary Region, Pan or Zoom Out. `--cref` is V6.1 only. — [Midjourney docs](https://docs.midjourney.com/hc/en-us/articles/36285124473997); [Midjourney update](https://updates.midjourney.com/omni-reference-oref/); [prompt-faqs](https://prompt-faqs.notion.site/Parameter-oref-Omni-Reference-V7-299024c0a17e81d38080c028f44894cb)
- **LoRA data:** a character LoRA needs about 15–30 images with varied angles and expressions; a style LoRA needs about 30–80. Generate a character sheet first, then train, for example with FluxGym. — [tech-insider](https://tech-insider.org/train-custom-ai-image-lora-2026/); [lilys.ai Flux tutorial](https://lilys.ai/en/notes/consistent-characters-20251101/consistent-characters-flux-comfyui-tutorial)
- Face swappers and IP-Adapters help, but a custom LoRA is called "the real solution" in ComfyUI pipelines. — [diffusiondoodles](https://diffusiondoodles.substack.com/p/how-to-train-a-lora)

### Inferences
- In this repo, Codex/GPT image is already used with `image_refs` and the character sheet (see `cat-2am` and `shared/characters/somchun/`). The same pattern fits a caricature host: lock a written "exaggeration signature" (for example "nose 1.5x, tiny chin, head 40% of height") in `persona.md`, attach the sheet, and repeat the signature text in every prompt. Exaggeration ratios drift most, so state them numerically.
- Caricature identity lives in a few exaggerated features. Keeping those 2–3 traits plus the outfit and color fixed matters more than face micro-detail.

### Gaps
- I found no official OpenAI documentation on how many reference images gpt-image honors or how strongly it applies them.

## 3. Common failures and fixes

### Takeaway
Too cute/chibi means a proportion or mood keyword is pulling toward mascot style. Grotesque or uncanny results come from unbounded exaggeration or mixing photoreal with cartoon. The fixes are to bound the exaggeration, pick one rendering mode, and change one variable per iteration.

### Cited Findings
- "Chibi" alone is a weak signal. Specify proportions instead ("about two heads tall"), and remove full-body realism cues. "Photorealistic" plus "chibi" are incompatible requests, so pick one. — [OpenArt chibi guide](https://openart.ai/blog/how-to-make-chibi-art-from-photo/)
- When a result is over-distorted, ask for "subtle exaggeration" and list the features that must stay natural. When it is too photoreal, add illustrated and hand-drawn cues. — [vmake.ai](https://vmake.ai/blog/chatgpt-caricature-prompt)
- Change one instruction per attempt to see what moved the result. — [picassoia](https://blog.picassoia.com/chatgpt-caricature-prompt-caricature-of-me-and-my-job)
- In the 2026 ChatGPT caricature trend, logos and icons in the background came out inaccurate, and unexpected props appeared. — [Analytics Vidhya](https://www.analyticsvidhya.com/blog/2026/02/chatgpt-caricature-image/)
- In Midjourney, a high `--ow` (over about 400) can degrade quality. — [Midjourney docs](https://docs.midjourney.com/hc/en-us/articles/36285124473997)

### Inferences
- **Too cute:** drop "cute/kawaii/chibi/Pixar". Use "caricature, editorial, satirical, characterful, adult proportions with oversized head", and give the character an age.
- **Grotesque:** cap the exaggeration to 2–3 features and add "friendly, warm expression, appealing".
- **Text artifacts:** add "no text, no letters, no signage" and put Thai text in post-production. This repo already burns subtitles via libass, and models render Thai badly.

### Gaps
- No quantitative study of failure rates per model was found.

## 4. Policy limits for real people and defamation risk

### Takeaway
This channel uses fictional characters only, which avoids the main risks. OpenAI's usage policies (effective 2026-11-20) ban using someone's likeness without consent, as well as defamation and impersonation. Midjourney bans offensive or inflammatory images of public figures and election or political-campaign use, and has blocked specific names (Xi Jinping in 2023, Trump and Biden in 2024).

### Cited Findings
- OpenAI Usage Policies (marked "Effective: November 20, 2026") prohibit "use of someone's likeness, including their photorealistic image or voice, without their consent", plus "defamation", "impersonation", and using services "to manipulate or deceive people". — [OpenAI usage policies](https://openai.com/policies/usage-policies/)
- In March 2025, OpenAI moved from blanket blocks to an opt-out model for public figures in ChatGPT image generation, with extra guardrails for political figures and photorealistic depictions. — [TechCrunch 2025-03-28](https://www.techcrunch.com/2025/03/28/openai-peels-back-chatgpts-safeguards-around-image-creation); [The Decoder](https://the-decoder.com/openai-outlines-new-image-generation-rules-for-chatgpt/)
- In October 2025, after backlash, Sora paused MLK Jr. generations at the estate's request. OpenAI said public figures and their families should control use of their likeness. — [Consequence](https://concerts.consequence.net/articles/openai-guardrails-sora-backlash-mlk-jr)
- Midjourney Community Guidelines cover offensive or inflammatory images of celebrities and public figures and ban election and political-campaign use. Non-compliant accounts may be blocked. — [Midjourney Community Guidelines](https://docs.midjourney.com/docs/community-guidelines)
- Midjourney blocked Xi Jinping in 2023. The CEO said political satire in China endangered users there. — [PetaPixel](https://petapixel.com/2023/04/03/midjourney-bans-ai-images-of-chinese-president-xi-jinping). Trump and Biden were blocked during the 2024 election season. — [PBS](https://www.pbs.org/newshour/politics/ai-image-generator-midjourney-blocks-images-of-biden-and-trump-as-election-looms). Whether that block still applies is unverified.

### Inferences
- A caricature that "looks like" a recognizable Thai celebrity could still create likeness or defamation exposure even if unnamed. Avoid prompts like "looks like [name]" and never upload real photos. The repo already has this rule for Codex.
- Thailand has criminal defamation (Penal Code s.326–328) and lèse-majesté (s.112). I have not verified this with a source in this session, so treat it as a gap for legal review. Never caricature royalty or real politicians.

### Gaps
- I could not retrieve OpenAI's exact current public-figure opt-out text for gpt-image (no dated official page found).
- I found no Thai legal source on AI caricature specifically.
- The current Midjourney name-block list is not published.
