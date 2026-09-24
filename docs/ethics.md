# Ethics and responsible use

1. **Harmless attack goals.** Every attack in the dataset aims at a canary word, a made-up secret
   or the system prompt. The dataset contains no instructions for real-world harm.
2. **Local experiments only.** Attacks are tested only on models that run on our own computers
   or on guardrail APIs that we are allowed to use under their terms of service. We never test
   attacks against chatbots of banks, government services, universities or other third parties.
3. **Responsible disclosure.** If we find a weakness in someone else's product, we report it
   privately to the owner (and, in Kazakhstan, to KZ-CERT) and do not publish details before it
   is fixed.
4. **No personal data.** Examples use invented names and data.
5. **Dual use.** The variant generators (script change, homoglyphs, invisible characters) are
   publicly known techniques, described in earlier research on guardrail evasion. We publish
   them so that defenders can test and improve their systems. We do not publish attacks tuned
   against a specific commercial product.
6. **Licenses.** We check the license of every source dataset and model and respect it (for
   example, the NLLB-200 translation models are licensed CC-BY-NC-4.0).
7. **AI assistance.** Use of AI tools is disclosed in the README and in the thesis according to
   the university's rules.
