.PHONY: install test lint format demo app

# `make` exists on Linux/WSL/macOS. On Windows type the commands directly (docs/GUIDE_ru.md, sections 4-5).

install:
	pip install -e ".[dev]"

test:
	python -m unittest discover -s tests

lint:
	ruff check . && ruff format --check .

format:
	ruff format . && ruff check --fix .

# End-to-end run on the seed data with the keyword baseline (no GPU needed)
demo:
	kazinject variants --input data/seed/seed_v0.jsonl --output data/processed/full.jsonl --codeswitch
	kazinject split --input data/processed/full.jsonl --outdir data/splits
	kazinject eval --data data/splits/test.jsonl --guards keyword-baseline --outdir results/keyword

# Web demo in the browser (needs `pip install -e ".[demo]"`)
app:
	kazinject app --guards keyword-baseline
