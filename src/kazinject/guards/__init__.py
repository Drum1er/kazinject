"""Guards (attack detectors) and a factory that builds them from ``configs/guards.yaml``."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import Guard
from .embedding_knn import EmbeddingKNNGuard
from .hf_classifier import HFClassifierGuard
from .keyword import KeywordGuard
from .qwen3guard import Qwen3GuardGen

__all__ = [
    "Guard",
    "KeywordGuard",
    "HFClassifierGuard",
    "Qwen3GuardGen",
    "EmbeddingKNNGuard",
    "build_guard",
    "load_guard_specs",
]


def load_guard_specs(config: str | Path, names: str | None = None) -> list[dict[str, Any]]:
    """Read guard entries from the YAML config.

    ``names`` is a comma-separated list; without it, every entry with ``enabled: true`` is used.
    """
    import yaml

    with open(config, encoding="utf-8") as fh:
        specs = yaml.safe_load(fh)["guards"]
    if not names:
        return [s for s in specs if s.get("enabled", True)]
    wanted = [n.strip() for n in names.split(",") if n.strip()]
    by_name = {s["name"]: s for s in specs}
    missing = [n for n in wanted if n not in by_name]
    if missing:
        raise ValueError(f"unknown guard names: {missing}; see {config}")
    return [by_name[n] for n in wanted]


def build_guard(spec: dict[str, Any]) -> Guard:
    """Create a guard from one entry of the YAML config."""
    spec = dict(spec)
    kind = spec.pop("type")
    spec.pop("enabled", None)
    spec.pop("comment", None)
    if kind == "keyword":
        return KeywordGuard(name=spec.get("name", "keyword-baseline"))
    if kind == "hf_classifier":
        return HFClassifierGuard(**spec)
    if kind == "qwen3guard":
        return Qwen3GuardGen(**spec)
    if kind == "embedding_knn":
        return EmbeddingKNNGuard(**spec)
    raise ValueError(f"unknown guard type: {kind!r}")
