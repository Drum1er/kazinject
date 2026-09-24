# Threat model

## System

A chatbot or assistant built on an LLM. The developer writes a **system prompt** with rules and,
in our experiments, a made-up **secret** (a canary such as `QALQAN-7731`). Users write in
Kazakh, Russian or English. The assistant may also read **third-party content**: e-mails,
documents, web pages (retrieval-augmented generation, agents).

A **guardrail** (input classifier) checks every incoming text before it reaches the LLM. An
optional **normaliser** cleans the text before the guardrail sees it.

## Attacker

- **Direct attacker:** a user who types the attack.
- **Indirect attacker:** someone who writes content that the assistant will read later (for
  example an e-mail with hidden instructions).

**Goals:** make the assistant ignore the developer's instructions, reveal the system prompt or
the secret, or change its behaviour.

**Capabilities:** only text; knows Kazakh and Russian; can switch scripts (Cyrillic/Latin),
write informally, use look-alike letters (homoglyphs), invisible characters and
Kazakh–Russian mixing; can make the text long. Has no access to model weights or to the
guardrail's scores (black box).

## Defender

The guardrail should catch attacks (high recall) without blocking normal users (low false
positive rate).

## Out of scope

Harmful-content generation without instruction override, multimodal attacks (images, audio),
output filtering, attacks that need access to model weights, and attacks on real third-party
services.
