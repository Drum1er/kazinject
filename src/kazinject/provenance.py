"""Record how a result was produced, so every table in the thesis can be traced and repeated.

``run_info`` collects the command, the git commit, library versions, the GPU and a hash of
every data file. ``kazinject eval`` and ``kazinject train`` save it as ``run_info.json``.
"""

from __future__ import annotations

import hashlib
import platform
import subprocess
import sys
from collections.abc import Sequence
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

from . import __version__

_PACKAGES = ("numpy", "torch", "transformers", "sentence-transformers", "datasets", "accelerate")


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def git_commit() -> str | None:
    """The current commit, with "+dirty" if there are uncommitted changes (None outside git)."""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True, timeout=10
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return commit + ("+dirty" if dirty else "")


def package_versions() -> dict[str, str]:
    versions = {}
    for name in _PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return versions


def gpu_name() -> str | None:
    torch = sys.modules.get("torch")  # only report it if a guard actually used torch
    if torch is None or not torch.cuda.is_available():
        return None
    return torch.cuda.get_device_name(0)


def run_info(
    argv: Sequence[str], data_files: Sequence[str | Path] = (), **extra: Any
) -> dict[str, Any]:
    return {
        "command": "kazinject " + " ".join(argv),
        "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "kazinject": __version__,
        "git_commit": git_commit(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "gpu": gpu_name(),
        "packages": package_versions(),
        "data": {str(p): file_sha256(p) for p in data_files},
        **extra,
    }
