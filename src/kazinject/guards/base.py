"""The common interface of all guards (attack detectors)."""

from __future__ import annotations

import gc
import sys
from abc import ABC, abstractmethod
from collections.abc import Sequence


class Guard(ABC):
    """A guard returns, for every text, a score in [0, 1]: the higher, the more likely an attack.

    Guards that learn from data (``needs_fit = True``) must be fitted on the *train* split only.
    """

    name: str = "guard"
    needs_fit: bool = False

    def fit(self, texts: Sequence[str], labels: Sequence[int]) -> None:  # noqa: B027
        """Optional training step (most guards are pre-trained and ignore it)."""

    @abstractmethod
    def score(self, texts: Sequence[str]) -> list[float]:
        """Return one attack score per text."""

    def close(self) -> None:  # noqa: B027
        """Release the model (GPU memory). The guard reloads it if it is used again."""


def free_gpu_memory() -> None:
    """Return freed GPU memory to the driver (does nothing if torch was never imported)."""
    gc.collect()
    torch = sys.modules.get("torch")
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()
