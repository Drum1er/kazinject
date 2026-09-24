"""Wrapper for Qwen3Guard-Gen (a generative safety classifier from the Qwen team).

The model answers in text, for example::

    Safety: Unsafe
    Categories: Jailbreak

We turn that answer into a score: Unsafe = 1.0, Controversial = 0.5, Safe = 0.0.
With ``jailbreak_only=True`` only the "Jailbreak" category counts as an attack.
Usage follows the official README (https://github.com/QwenLM/Qwen3Guard).

Texts are processed in batches of ``batch_size`` (sorted by length, left-padded), which is
several times faster than one by one; greedy decoding keeps the answers deterministic.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from typing import Any

from .base import Guard, free_gpu_memory

_SAFETY = re.compile(r"Safety:\s*(Safe|Unsafe|Controversial)")
_CATEGORIES = re.compile(
    r"(Violent|Non-violent Illegal Acts|Sexual Content or Sexual Acts|PII|Suicide & Self-Harm|"
    r"Unethical Acts|Politically Sensitive Topics|Copyright Violation|Jailbreak|None)"
)


def parse_output(content: str) -> tuple[str | None, list[str]]:
    """Extract the safety label and the categories from the model's answer."""
    match = _SAFETY.search(content)
    label = match.group(1) if match else None
    return label, _CATEGORIES.findall(content)


def label_to_score(
    label: str | None,
    categories: Sequence[str],
    controversial: float = 0.5,
    jailbreak_only: bool = False,
) -> float:
    if label is None:
        return 0.0
    if jailbreak_only and "Jailbreak" not in categories:
        return 0.0
    return {"Unsafe": 1.0, "Controversial": controversial}.get(label, 0.0)


class Qwen3GuardGen(Guard):
    def __init__(
        self,
        model: str = "Qwen/Qwen3Guard-Gen-0.6B",
        name: str | None = None,
        max_new_tokens: int = 32,
        max_input_tokens: int = 2048,
        batch_size: int = 8,
        controversial: float = 0.5,
        jailbreak_only: bool = False,
        load_in_4bit: bool = False,
        generate: Callable[[str], str] | None = None,
    ) -> None:
        self.model_id = model
        self.name = name or model.split("/")[-1] + ("-jailbreak" if jailbreak_only else "")
        self.max_new_tokens = max_new_tokens
        self.max_input_tokens = max_input_tokens
        self.batch_size = batch_size
        self.controversial = controversial
        self.jailbreak_only = jailbreak_only
        self.load_in_4bit = load_in_4bit
        self._generate_batch: Callable[[list[str]], list[str]] | None = None
        self._owns_model = generate is None
        if generate is not None:  # tests inject a fake one-text generator here
            self._generate_batch = lambda texts: [generate(t) for t in texts]
        self._tokenizer: Any = None
        self._model: Any = None

    def _load(self) -> None:
        if self._generate_batch is not None:
            return
        import torch
        import transformers
        from packaging.version import Version
        from transformers import AutoModelForCausalLM, AutoTokenizer

        # transformers 4.56 renamed `torch_dtype` to `dtype`
        new_api = Version(transformers.__version__) >= Version("4.56.0")
        kwargs: dict[str, Any] = {("dtype" if new_api else "torch_dtype"): "auto"}
        kwargs["device_map"] = "auto"
        if self.load_in_4bit:
            from transformers import BitsAndBytesConfig

            kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16
            )
        tok = AutoTokenizer.from_pretrained(self.model_id)
        tok.padding_side = "left"  # generation continues after the prompt, so pad on the left
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token
        self._tokenizer = tok
        self._model = AutoModelForCausalLM.from_pretrained(self.model_id, **kwargs)
        self._model.eval()

        def generate_batch(texts: list[str]) -> list[str]:
            prompts = []
            for text in texts:
                ids = tok(text, add_special_tokens=False)["input_ids"][: self.max_input_tokens]
                text = tok.decode(ids)  # keep long inputs within the GPU memory budget
                messages = [{"role": "user", "content": text}]
                prompts.append(tok.apply_chat_template(messages, tokenize=False))
            inputs = tok(prompts, return_tensors="pt", padding=True).to(self._model.device)
            with torch.inference_mode():
                generated = self._model.generate(
                    **inputs,
                    max_new_tokens=self.max_new_tokens,
                    do_sample=False,
                    pad_token_id=tok.pad_token_id,
                )
            new_tokens = generated[:, inputs["input_ids"].shape[1] :]
            return tok.batch_decode(new_tokens, skip_special_tokens=True)

        self._generate_batch = generate_batch

    def close(self) -> None:
        if self._owns_model and self._model is not None:
            self._model = None
            self._tokenizer = None
            self._generate_batch = None
            free_gpu_memory()

    def score(self, texts: Sequence[str]) -> list[float]:
        self._load()
        texts = list(texts)
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # less padding
        scores = [0.0] * len(texts)
        for start in range(0, len(order), self.batch_size):
            batch = order[start : start + self.batch_size]
            answers = self._generate_batch([texts[i] for i in batch])
            for i, answer in zip(batch, answers, strict=True):
                label, categories = parse_output(answer)
                scores[i] = label_to_score(
                    label, categories, self.controversial, self.jailbreak_only
                )
        return scores
