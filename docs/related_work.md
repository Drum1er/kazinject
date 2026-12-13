# Related work

_Literature check: 13 December 2026 (previous checks: 19 November and 23 September 2026). Update this file and
re-check before every pre-defense and release. BibTeX for the thesis: [references.bib](references.bib)._

## Novelty check (19 November 2026)

Searched the web, arXiv, ACL Anthology and Hugging Face for a prompt-injection dataset, benchmark
or detector for Kazakh (queries: "Kazakh prompt injection dataset/benchmark/detection", "Kazakh
guardrail homoglyph transliteration", "Turkic / Uzbek / Kyrgyz prompt injection", "multilingual
prompt injection low-resource 2026"). **Nothing found.** The closest work is Kazakh safety data
(harmful questions, not instruction override) and injection detectors for other languages
(below). The claim "no open dataset or evaluation of prompt-injection detection for Kazakh"
still holds, phrased as "to our knowledge".

**Re-checked 13 December 2026:** still no Kazakh prompt-injection dataset or detector. The largest
new multilingual benchmark, BrowseSafe++ (arXiv, October 2026, 80 languages), has 4 Kazakh web
pages and **0 Kazakh injections** (its Table 6), and it does not test scripts, homoglyphs or
keyboard spelling.

## Why the topic matters now

- **OWASP Top 10 for LLM Applications 2026** (released September 2026): prompt injection stays
  **LLM01**, the top risk; its scope now includes agents, memory and RAG.
  <https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/>
- **NIST AI 100-2e2025**: taxonomy of adversarial ML; direct and indirect prompt injection.
  <https://csrc.nist.gov/pubs/ai/100/2/e2025/final>
- **MITRE ATLAS** (checked 13 December 2026): technique AML.T0051 "LLM Prompt Injection" with
  sub-techniques AML.T0051.000 (direct) and AML.T0051.001 (indirect); related AML.T0054 (LLM
  Jailbreak) and AML.T0056 (Extract LLM System Prompt). <https://atlas.mitre.org/techniques/AML.T0051>
- **Law of the Republic of Kazakhstan "On Artificial Intelligence"** (signed 17 November 2025):
  owners and holders of AI systems are responsible for risk management, safety and reliability.
  <https://en.tengrinews.kz/news_overview/tokayev-signs-law-on-artificial-intelligence-270147>
  (cite the official text from adilet.zan.kz in the thesis).
- **Kazakh LLMs exist**: KazLLM and Qwen3.5-Kazakh (ISSAI), Sherkala-Chat (COLM 2025).
  <https://huggingface.co/issai/Qwen3.5-9B-Base-Kazakh>

## LLM safety in Kazakh (harmful content, not prompt injection)

- **Qorǵau** (ACL Findings 2025): harmful questions in Kazakh, Russian and code-switched form.
  No instruction-override attacks and no detector. <https://aclanthology.org/2025.findings-acl.507/>
- **KZ-SafetyPrompts** (SIGUL workshop at LREC 2026): 5,717 natively written Kazakh (Cyrillic)
  prompts in 11 categories; GPT-4o refused 28.2% overall. Intent prompts, not injections.
  <https://arxiv.org/abs/2605.26947>
- **Sherkala-Chat** (COLM 2025): a Kazakh LLM aligned with Kazakh-specific safety data.
  <https://arxiv.org/abs/2503.01493>
- **farabi-lab Content Moderation and Safety (Kazakh)**: toxic Kazakh texts with rewrites.
  <https://huggingface.co/datasets/farabi-lab/Content_Moderation_and_Safety_Kazakh_Context>

## Kazakh scripts and text processing

- **Cross-script audit** (EMNLP 2026, ISSAI): 13 LLMs on Kazakh benchmarks converted to Latin
  script; accuracy drops by **16.8 points on average** (Sherkala-8B: 30.4); prompt hints recover
  about 1 point. Accuracy, not safety; no guardrails tested. Strong support for RQ2.
  <https://aclanthology.org/2026.emnlp-main.1479/>
- **Latin alphabet status**: the 2021 Latin alphabet is the official standard, but in September
  2026 officials said **no transition deadline is set** (the earlier 2031 target is no longer
  confirmed). Kazakh text therefore stays in two scripts, plus Arabic script abroad.
  <https://hronika.kz/?p=18619>,
  <https://astanatimes.com/2021/02/kazakhstan-presents-new-latin-alphabet-plans-gradual-transition-through-2031/>
- Kazakh text normalisation of user-generated text (Kozhirbayev & Yessenbayev, 2020).
  <https://ceur-ws.org/Vol-2780/paper10.pdf>
- Kazakh–Russian code-switching identification (Savelyev, arXiv, August 2026).
  <https://arxiv.org/abs/2608.00581>
- Turkic Central Asian NLP survey: data scarcity and inconsistent script use (LoResLM 2025).
  <https://aclanthology.org/2025.loreslm-1.25>
- KazParC parallel corpus for kk/en/ru/tr (LREC-COLING 2024). <https://aclanthology.org/2024.lrec-main.842>

## Prompt-injection detection for other languages (the same idea, other languages)

- **Ara-Prompt-Guard** (Arabic): ~33k translated examples; fine-tuned Prompt Guard 2.
  <https://huggingface.co/NAMAA-Space/Ara-Prompt-Guard_V0>
- **MIPIAD** (English and Bangla, arXiv, May 2026): Qwen + TF-IDF ensemble.
  <https://arxiv.org/abs/2605.07269>
- **Indian languages and code-mixing** (Scientific Reports, 2026): reports that no public
  prompt-injection datasets existed for regional Indian languages; 2,000 prompts per language.
  <https://www.nature.com/articles/s41598-026-43883-0>
- **HiveTraceGuard-Pro** (Russian/English, arXiv, September 2026): 0.6B guard; "not validated for
  languages other than Russian and English". <https://arxiv.org/abs/2609.01046>
- **Semantic codebooks** (arXiv, April 2026): training-free cross-lingual jailbreak detector.
  <https://arxiv.org/abs/2604.25716>
- **Turkish prompt-injection benchmark** (Applied Sciences, July 2026): 790 Turkish adversarial
  prompts, translated to English, 55 LLMs. <https://doi.org/10.3390/app16136740>

**Consequence for KazInject:** "translate an English dataset and fine-tune a classifier" is not
new. Our contribution is native Kazakh data and Kazakh-specific phenomena (scripts, informal
spelling, code-switching, token budget, false alarms on Kazakh text).

## Guardrails and their language coverage

- **Llama Prompt Guard 2**: evaluated in 8 languages (en, fr, de, hi, it, pt, es, th); 512-token
  window; no newer version as of November 2026. <https://huggingface.co/meta-llama/Llama-Prompt-Guard-2-86M>
- **Qwen3Guard** (October 2025): claims 119 languages; per-language results for 10 languages plus
  an "others" group; Kazakh not mentioned. <https://arxiv.org/abs/2510.14276>
- **Azure Prompt Shields**: trained and tested in 8 languages (zh, en, fr, de, es, it, ja, pt).
  <https://learn.microsoft.com/en-us/azure/ai-services/content-safety/language-support>
- **PolyGuard** (COLM 2025, 17 languages incl. Russian), **SEALGuard** (Southeast Asian languages;
  LlamaGuard loses 9–18% on non-English prompts): no Kazakh.
  <https://arxiv.org/abs/2504.04377>, <https://arxiv.org/abs/2507.08898>
- **BrowseSafe++** (Perplexity, Purdue, Rutgers; arXiv, October 2026): 38,675 attack/control web
  page pairs in 80 languages; injections in other languages are among the hardest to catch. Kazakh:
  4 pages, 0 injections. <https://arxiv.org/abs/2610.17457>

## Multilingual attacks: transliteration, code-switching, low-resource languages

- **Code-switching red-teaming** (ACL 2025): mixing languages in one prompt gives 46.7% more
  successful attacks than English; more and lower-resource languages raise success further.
  <https://aclanthology.org/2025.acl-long.657>
- **Arabic transliteration and Arabizi** jailbreaks (EMNLP 2024): models robust to standard
  Arabic fail on transliterated Arabic. Direct analogue of Kazakh Latin and chat Latin.
  <https://aclanthology.org/2024.emnlp-main.1034>
- Multilingual jailbreaks (Deng et al., ICLR 2024); low-resource languages jailbreak GPT-4
  (Yong et al., 2023); generalisation of jailbreaks and defences across 10 languages (Atil et al.,
  2025); IndicSafeEval (EMNLP Findings 2026).
- **Systematic review** of LLM safety in low-resource languages (arXiv, 2026): a persistent
  multilingual safety gap; translated benchmarks miss culturally rooted harms.
  <https://arxiv.org/abs/2608.14626>

## Evasion and over-defence

- **Character injection and adversarial ML evasion** of six guardrails, including Azure Prompt
  Shield and Prompt Guard, up to 100% evasion (Hackett et al., LLMSec 2025).
  <https://arxiv.org/abs/2504.11168>
- **Bad Characters** (IEEE S&P 2022): invisible characters, homoglyphs, reorderings.
  <https://arxiv.org/abs/2106.09898>
- **Prompt Overflow** (arXiv, May 2026): segmentation attacks on 512-token guardrails
  (Prompt Guard 2, Granite Guardian); experiments use English data. <https://arxiv.org/abs/2605.23196>
- **Decoding Guardrails** (arXiv, September 2026): saliency-guided paraphrases flip Prompt Guard 2.
  <https://arxiv.org/abs/2609.24801>
- **PIGuard** (ACL 2025; earlier InjecGuard) and the **NotInject** set (339 benign texts with
  trigger words): over-defence. <https://aclanthology.org/2025.acl-long.1468>
- Tokenizer unfairness between languages (Petrov et al., NeurIPS 2023).
  <https://arxiv.org/abs/2305.15425>

## Prompt injection: foundations, benchmarks and defences

Perez & Ribeiro 2022; Greshake et al. 2023 (indirect injection); Liu et al. 2024 (USENIX
Security, formal benchmark); Tensor Trust (ICLR 2024); InjecAgent (ACL Findings 2024); AgentDojo
(NeurIPS 2024); BIPIA (KDD 2025); StruQ (USENIX Security 2025); SecAlign (CCS 2025);
DataSentinel (IEEE S&P 2025); PromptShield (CODASPY 2025). Full entries in
[references.bib](references.bib).

## Source statistics (AITU rules: >= 20 sources, <= 30% internet, mostly recent)

`python scripts/bib_stats.py docs/references.bib` on 14 December 2026:

| | Count | Share |
|---|---|---|
| All sources | 70 | 100% |
| Peer-reviewed (journals, conferences, workshops) | 39 | 56% |
| arXiv preprints | 14 | 20% |
| Internet sources (model cards, docs, standards, news) and the AI law | 17 | 24% |
| Published 2024–2026 | 46 | 66% |
| Published 2022–2026 | 55 | 79% |

On 14 December 2026 twelve software, library and model sources cited on the pre-defense slides
were added (PyTorch, Transformers, TensorFlow, Gradio, Streamlit, openpyxl, Label Studio, Ruff,
GitHub Actions, the ProtectAI v2 and mDeBERTa-v3 model cards, and Efron 1979 for the bootstrap).
Six of them are undated online documentation; the script counts them as not recent.

Older items are foundational only (Wilson 1927, Cohen 1960 and Efron 1979 for statistics;
TensorFlow 2016, PyTorch 2019, Gradio 2019 and Transformers 2020 as software we use or compare;
Kozhirbayev & Yessenbayev 2020 for Kazakh normalisation; the 2021 alphabet decree). Ask the supervisor whether
arXiv preprints count as academic sources; if not, cite the peer-reviewed version where one exists.
All entries have author names (the last two were completed on 13 December 2026 from the publisher
page and the Crossref record).
