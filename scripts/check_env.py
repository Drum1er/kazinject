"""Check that your laptop is ready: Python, PyTorch + CUDA (GPU), libraries, Hugging Face login.

Run:  python scripts/check_env.py
"""

from __future__ import annotations

import importlib
import platform
import sys


def module_version(name: str) -> str | None:
    try:
        module = importlib.import_module(name)
    except ImportError:
        return None
    return getattr(module, "__version__", "installed")


def main() -> int:
    ok = True
    print(f"Python       : {sys.version.split()[0]} ({platform.system()} {platform.release()})")
    if sys.version_info < (3, 10):  # noqa: UP036 (users may run an old python)
        print("  -> Python 3.10 or newer is required")
        ok = False

    torch_version = module_version("torch")
    if torch_version is None:
        print("PyTorch      : NOT INSTALLED -> see docs/GUIDE_ru.md, section 1")
        ok = False
    else:
        import torch

        print(f"PyTorch      : {torch_version}")
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            gib = props.total_memory / 1024**3
            print(f"GPU          : {props.name}, {gib:.1f} GB VRAM, CUDA {torch.version.cuda}")
            x = torch.randn(1024, 1024, device="cuda")
            (x @ x).sum().item()
            print("GPU test     : OK (a matrix multiplication ran on the GPU)")
        else:
            print(
                "GPU          : NOT AVAILABLE -> check the NVIDIA driver and the torch build "
                "(docs/GUIDE_ru.md, section 1)"
            )
            ok = False

    for name in (
        "transformers", "sentence_transformers", "datasets", "accelerate", "bitsandbytes", "gradio",
    ):  # fmt: skip
        print(f"{name:<13}: {module_version(name) or 'not installed'}")

    token = None
    try:
        from huggingface_hub import get_token

        token = get_token()
    except Exception:  # noqa: BLE001 - huggingface_hub may be missing or old
        pass
    print(f"HF login     : {'yes' if token else 'no -> run: hf auth login'}")

    print("\nRESULT:", "ready" if ok else "something is missing (see the lines above)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
