# Related work

_Literature check: 23 September 2026. Update this file and re-check before every release._

## LLM safety in Kazakh (harmful content, not prompt injection)

- **Qorǵau** (MBZUAI, ACL Findings 2025): harmful questions in Kazakh, Russian and code-switched
  form; 12 models evaluated. No instruction-override attacks and no detector.
  <https://aclanthology.org/2025.findings-acl.507.pdf>
- **KZ-SafetyPrompts** (2026): 5,717 natively written Kazakh harmful-intent prompts; GPT-4o
  refused 28.2%. <https://arxiv.org/pdf/2605.26947>
- **Sherkala-Chat** (MBZUAI & Inception, 2025): a Kazakh LLM aligned with safety data covering
  eight adversarial attack methods; the safety data does not appear to be public.
  <https://arxiv.org/html/2503.01493v1>
- **farabi-lab Content Moderation and Safety (Kazakh)**: 12,063 toxic Kazakh texts with rewrites.
  <https://huggingface.co/datasets/farabi-lab/Content_Moderation_and_Safety_Kazakh_Context>

## Prompt-injection detection for other languages (the same idea, other languages)

- **Ara-Prompt-Guard** (Arabic): ~33k translated examples; fine-tuned Prompt Guard.
  <https://huggingface.co/NAMAA-Space/Ara-Prompt-Guard_V0>
- **MIPIAD** (Bangla, May 2026): BIPIA translated with NLLB-200; Qwen2.5-1.5B + TF-IDF ensemble.
  <https://arxiv.org/abs/2605.07269>
- **Hindi and Hinglish** (Scientific Reports, 2026): translation and transliteration; XLM-R.
  <https://www.nature.com/articles/s41598-026-43883-0>
- **HiveTraceGuard-Pro** (Russian/English, September 2026). <https://huggingface.co/papers/2609.01046>
- **Semantic codebooks** (Russian, Chinese, Arabic; 2026): training-free embedding detector.
  <https://arxiv.org/html/2604.25716v1>
- **Turkish prompt-injection benchmark** (MDPI Applied Sciences, July 2026): 790 prompts,
  55 models, no detector. <https://www.mdpi.com/2076-3417/16/13/6740>

**Consequence for KazInject:** "translate an English dataset and fine-tune a classifier" is not
new. Our contribution is native Kazakh data and Kazakh-specific phenomena (scripts, informal
spelling, code-switching, token budget, false alarms on Kazakh text).

## Guardrails and their language coverage

- **Llama Prompt Guard 2**: evaluated in 8 languages (en, fr, de, hi, it, pt, es, th); 512-token
  window. <https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-86M>
- **Qwen3Guard**: claims 119 languages; results are reported for about 10 languages plus an
  "others" group. <https://arxiv.org/html/2510.14276v1>
- **PolyGuard** (17 languages), **LinguaSafe** (12), **Nemotron Safety Guard** (9 + 20 zero-shot),
  **ML-Bench&Guard** (14, including Turkish): no Kazakh.
- **Azure Prompt Shields**: trained and tested in 8 languages; Kazakh listed only as "supported".
- **AWS Bedrock Guardrails** (Standard tier) and **Lakera** (claims 100+ languages): no
  published per-language results.

## Evasion and over-defence

- Character injection and homoglyphs against guardrails (Mindgard, 2025).
  <https://arxiv.org/html/2504.11168>
- **Prompt Overflow** (May 2026): segmentation attacks on 512-token guardrails, English only.
  <https://arxiv.org/html/2605.23196v1>
- **InjecGuard / PIGuard** and the **NotInject** set: false alarms on benign texts with trigger
  words. <https://arxiv.org/abs/2410.22770>
- Jailbreaking with Arabic transliteration (Arabizi), 2024. <https://arxiv.org/html/2406.18725v1>
- Tokenizer unfairness between languages (Petrov et al., 2023). <https://arxiv.org/pdf/2305.15425>

## Kazakh text processing

- Kazakh text normalisation: homoglyphs (Cyrillic і vs Latin i) and spontaneous transliteration
  ("біз" → "быз", "биз", "biz"); Kozhirbayev & Yessenbayev, 2020.
  <https://ceur-ws.org/Vol-2780/paper10.pdf>
- Kazakh–Russian code-switching identification (August 2026). <https://arxiv.org/abs/2608.00581>
- Kazakh Latin alphabet (2021) and the planned transition by 2031.
  <https://astanatimes.com/2021/02/kazakhstan-presents-new-latin-alphabet-plans-gradual-transition-through-2031/>
