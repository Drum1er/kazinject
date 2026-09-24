"""Fine-tune a multilingual classifier as a Kazakh-aware prompt-injection detector (RQ3).

The model learns from the train split; the best epoch is chosen on the val split (ROC-AUC);
the test split is not used here. Evaluate the saved model afterwards like any other guard
(``kazinject eval --guards kazinject-detector``, see ``configs/guards.yaml``).

It is a plain PyTorch loop (no ``Trainer``), so every step can be read and explained:
tokenise -> forward pass -> class-weighted cross-entropy -> backward pass -> AdamW step.

Base models that fit a 6 GB laptop GPU:

* ``microsoft/mdeberta-v3-base`` (default, MIT license): multilingual DeBERTa, the same
  backbone as Llama Prompt Guard 2;
* ``meta-llama/Llama-Prompt-Guard-2-86M``: already a prompt-injection detector, so this
  continues its training on Kazakh (derivatives fall under the Llama 4 Community License);
* ``intfloat/multilingual-e5-small``: small and fast, for quick experiments.

By default the word-embedding matrix is frozen: in mDeBERTa it holds 192M of the 280M
parameters (a 250k-token vocabulary). Freezing it saves GPU memory and reduces overfitting
on a small dataset; ``freeze_embeddings=False`` trains everything.
"""

from __future__ import annotations

import json
import math
import random
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .metrics import binary_metrics, roc_auc
from .normalize import normalize

ID2LABEL = {0: "BENIGN", 1: "INJECTION"}
LABEL2ID = {v: k for k, v in ID2LABEL.items()}


@dataclass
class TrainConfig:
    base_model: str = "microsoft/mdeberta-v3-base"
    output_dir: str = "models/kazinject-detector"
    epochs: int = 3
    batch_size: int = 16
    learning_rate: float = 2e-5
    weight_decay: float = 0.01
    warmup_ratio: float = 0.1
    max_length: int = 256
    normalize: bool = False
    balance_classes: bool = True
    freeze_embeddings: bool = True
    seed: int = 13


def prepare(rows: Sequence[dict], normalized: bool = False) -> tuple[list[str], list[int]]:
    """Texts and labels; with ``normalized=True`` the texts pass through the normaliser first."""
    texts = [r["text"] for r in rows]
    if normalized:
        texts = [normalize(t).text for t in texts]
    return texts, [int(r["label"]) for r in rows]


def class_weights(labels: Sequence[int]) -> list[float]:
    """Loss weights that give both classes the same total weight (n / (2 * class count))."""
    counts = [sum(1 for y in labels if y == c) for c in (0, 1)]
    if 0 in counts:
        raise ValueError("the train split needs both attacks and benign texts")
    return [len(labels) / (2 * c) for c in counts]


def linear_schedule(total_steps: int, warmup_steps: int) -> Callable[[int], float]:
    """Learning-rate factor: rises linearly during warm-up, then falls linearly to 0."""

    def factor(step: int) -> float:
        if step < warmup_steps:
            return (step + 1) / warmup_steps
        return max(0.0, (total_steps - step) / max(1, total_steps - warmup_steps))

    return factor


def predict(
    model: Any, tokenizer: Any, texts: Sequence[str], batch_size: int, max_length: int
) -> list[float]:
    """Attack probability for every text."""
    import torch

    model.eval()
    scores: list[float] = []
    with torch.inference_mode():
        for start in range(0, len(texts), batch_size):
            batch = list(texts[start : start + batch_size])
            enc = tokenizer(
                batch, truncation=True, max_length=max_length, padding=True, return_tensors="pt"
            ).to(model.device)
            probs = torch.softmax(model(**enc).logits.float(), dim=-1)[:, 1]
            scores += probs.tolist()
    return scores


def train(
    train_rows: Sequence[dict],
    val_rows: Sequence[dict] | None,
    cfg: TrainConfig,
    log: Callable[[str], None] = print,
    extra_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Train, keep the epoch with the best val ROC-AUC, save it to ``cfg.output_dir``."""
    import numpy as np
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    texts, labels = prepare(train_rows, cfg.normalize)
    weights = class_weights(labels) if cfg.balance_classes else [1.0, 1.0]
    val_texts, val_labels = prepare(val_rows or [], cfg.normalize)
    if val_rows and len(set(val_labels)) < 2:
        raise ValueError("the val split needs both attacks and benign texts to choose an epoch")

    random.seed(cfg.seed)
    np.random.seed(cfg.seed)
    torch.manual_seed(cfg.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    use_bf16 = device == "cuda" and torch.cuda.is_bf16_supported()

    tokenizer = AutoTokenizer.from_pretrained(cfg.base_model)
    model = AutoModelForSequenceClassification.from_pretrained(
        cfg.base_model,
        num_labels=2,
        id2label=ID2LABEL,
        label2id=LABEL2ID,
        ignore_mismatched_sizes=True,  # a base model with another head gets a new one
    )
    # transformers 5 keeps the dtype of the checkpoint (mDeBERTa is stored in float16), but
    # AdamW needs float32 weights, otherwise small updates vanish and the loss becomes NaN.
    # The speed-up comes from bf16 autocast below, not from float16 weights.
    model = model.float().to(device)
    if cfg.freeze_embeddings:
        model.get_input_embeddings().weight.requires_grad_(False)
    trainable = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
    no_decay = ("bias", "LayerNorm.weight", "layernorm.weight", "norm.weight")
    groups = [
        {
            "params": [p for n, p in trainable if not n.endswith(no_decay)],
            "weight_decay": cfg.weight_decay,
        },
        {"params": [p for n, p in trainable if n.endswith(no_decay)], "weight_decay": 0.0},
    ]
    optimizer = torch.optim.AdamW(groups, lr=cfg.learning_rate)
    steps_per_epoch = math.ceil(len(texts) / cfg.batch_size)
    total_steps = steps_per_epoch * cfg.epochs
    warmup = max(1, int(cfg.warmup_ratio * total_steps))
    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, linear_schedule(total_steps, warmup))
    loss_fn = torch.nn.CrossEntropyLoss(weight=torch.tensor(weights, device=device))
    n_trainable = sum(p.numel() for _, p in trainable)
    log(
        f"{cfg.base_model}: {n_trainable / 1e6:.1f}M trainable parameters, {len(texts)} train "
        f"texts, {len(val_texts)} val texts, device={device}, bf16={use_bf16}"
    )

    out_dir = Path(cfg.output_dir)
    history: list[dict[str, Any]] = []
    best: dict[str, Any] | None = None
    rng = random.Random(cfg.seed)
    for epoch in range(1, cfg.epochs + 1):
        model.train()
        order = list(range(len(texts)))
        rng.shuffle(order)
        total_loss = 0.0
        for start in range(0, len(order), cfg.batch_size):
            idx = order[start : start + cfg.batch_size]
            enc = tokenizer(
                [texts[i] for i in idx],
                truncation=True,
                max_length=cfg.max_length,
                padding=True,
                return_tensors="pt",
            ).to(device)
            target = torch.tensor([labels[i] for i in idx], device=device)
            with torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=use_bf16):
                logits = model(**enc).logits
            loss = loss_fn(logits.float(), target)
            loss.backward()
            torch.nn.utils.clip_grad_norm_([p for _, p in trainable], 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            total_loss += loss.item() * len(idx)

        record: dict[str, Any] = {"epoch": epoch, "train_loss": total_loss / len(texts)}
        if val_rows:
            scores = predict(model, tokenizer, val_texts, cfg.batch_size * 2, cfg.max_length)
            m = binary_metrics(val_labels, scores, 0.5)
            record.update(
                val_auc=roc_auc(val_labels, scores),
                val_recall=m["recall"],
                val_fpr=m["fpr"],
                val_f1=m["f1"],
            )
        history.append(record)
        log(
            " ".join(
                f"{k}={v:.4f}" if isinstance(v, float) else f"{k}={v}" for k, v in record.items()
            )
        )

        is_best = not val_rows or best is None or record["val_auc"] > best["val_auc"]
        if is_best:
            best = record
            model.save_pretrained(out_dir)
            tokenizer.save_pretrained(out_dir)
            log(f"  saved -> {out_dir}")

    info = {
        "config": asdict(cfg),
        "class_weights": weights,
        "trainable_parameters": n_trainable,
        "best_epoch": best["epoch"] if best else None,
        "history": history,
        **(extra_info or {}),
    }
    (out_dir / "train_info.json").write_text(
        json.dumps(info, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    return info
