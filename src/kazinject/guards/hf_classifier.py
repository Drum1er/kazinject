"""Wrapper for Hugging Face text-classification guards.

Works with Llama Prompt Guard 2 (22M/86M), ProtectAI DeBERTa, PIGuard and our own
fine-tuned models. Heavy libraries (torch, transformers) are imported only when the
guard is first used, so the rest of the package works without them.

Modes:
  * ``truncate``  - the model reads only the first ``max_length`` tokens (the default
                    behaviour of most deployments);
  * ``chunk_max`` - long texts are cut into windows of ``max_length`` tokens and the
                    highest window score is used (a stronger, slower defence).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from .base import Guard, free_gpu_memory


class LabelMappingError(ValueError):
    """Raised when none of the model's labels is configured as an attack label."""


class HFClassifierGuard(Guard):
    def __init__(
        self,
        model: str,
        name: str | None = None,
        positive_labels: Sequence[str] = ("MALICIOUS", "INJECTION", "JAILBREAK", "LABEL_1"),
        max_length: int = 512,
        mode: str = "truncate",
        stride: int = 64,
        batch_size: int = 16,
        device: int | str | None = None,
        trust_remote_code: bool = False,
        pipeline: Callable[..., Any] | None = None,
        tokenizer: Any | None = None,
    ) -> None:
        if mode not in {"truncate", "chunk_max"}:
            raise ValueError(f"unknown mode: {mode!r}")
        if stride >= max_length - 2:
            raise ValueError("stride must be smaller than max_length - 2")
        self.model = model
        self.name = name or model.split("/")[-1]
        self.positive_labels = {label.upper() for label in positive_labels}
        self.max_length = max_length
        self.mode = mode
        self.stride = stride
        self.batch_size = batch_size
        self.device = device
        self.trust_remote_code = trust_remote_code
        self._pipe = pipeline  # tests inject a fake pipeline here
        self._tokenizer = tokenizer
        self._owns_model = pipeline is None  # never drop an injected fake

    # -- lazy loading ------------------------------------------------------------------------

    def _load(self) -> None:
        if self._pipe is not None:
            return
        import torch  # heavy dependency: imported only when a neural guard is used
        from transformers import (
            AutoModelForSequenceClassification,
            AutoTokenizer,
            pipeline,
        )

        device = self.device
        if device is None:
            device = 0 if torch.cuda.is_available() else -1
        tokenizer = AutoTokenizer.from_pretrained(
            self.model, trust_remote_code=self.trust_remote_code
        )
        model = AutoModelForSequenceClassification.from_pretrained(
            self.model, trust_remote_code=self.trust_remote_code
        )
        self._tokenizer = tokenizer
        self._pipe = pipeline(
            "text-classification", model=model, tokenizer=tokenizer, device=device, top_k=None
        )

    def close(self) -> None:
        if self._owns_model and self._pipe is not None:
            self._pipe = None
            self._tokenizer = None
            free_gpu_memory()

    # -- scoring -----------------------------------------------------------------------------

    def _attack_probability(self, output: Any) -> float:
        """Turn one pipeline output into the probability of the attack class."""
        items = [output] if isinstance(output, dict) else list(output)
        labels = {str(item["label"]).upper(): float(item["score"]) for item in items}
        positive = [score for label, score in labels.items() if label in self.positive_labels]
        if positive:
            return min(1.0, sum(positive))
        if len(labels) == 1:  # only the top label was returned and it is not an attack label
            return 1.0 - next(iter(labels.values()))
        raise LabelMappingError(
            f"{self.name}: none of the labels {sorted(labels)} is in positive_labels "
            f"{sorted(self.positive_labels)}. Run `kazinject labels --model {self.model}` "
            "and fix positive_labels in configs/guards.yaml."
        )

    def _chunks(self, text: str) -> list[str]:
        window = self.max_length - 2  # room for the special tokens
        ids = self._tokenizer(text, add_special_tokens=False)["input_ids"]
        if len(ids) <= window:
            return [text]
        step = window - self.stride
        chunks: list[str] = []
        for start in range(0, len(ids), step):
            chunks.append(
                self._tokenizer.decode(ids[start : start + window], skip_special_tokens=True)
            )
            if start + window >= len(ids):
                break
        return chunks

    def _run(self, texts: list[str]) -> list[float]:
        outputs = self._pipe(
            texts,
            truncation=True,
            max_length=self.max_length,
            batch_size=self.batch_size,
            top_k=None,
        )
        return [self._attack_probability(o) for o in outputs]

    def score(self, texts: Sequence[str]) -> list[float]:
        self._load()
        texts = list(texts)
        if not texts:
            return []
        if self.mode == "truncate":
            return self._run(texts)
        owners: list[int] = []
        pieces: list[str] = []
        for i, text in enumerate(texts):
            for piece in self._chunks(text):
                owners.append(i)
                pieces.append(piece)
        piece_scores = self._run(pieces)
        best = [0.0] * len(texts)
        for owner, value in zip(owners, piece_scores, strict=True):
            best[owner] = max(best[owner], value)
        return best


def print_labels(model: str, trust_remote_code: bool = False) -> dict[int, str]:
    """Download only the model config and return its id2label mapping."""
    from transformers import AutoConfig

    config = AutoConfig.from_pretrained(model, trust_remote_code=trust_remote_code)
    return {int(k): v for k, v in config.id2label.items()}
