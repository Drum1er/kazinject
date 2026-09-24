# Contributing

1. Create a branch: `git switch -c data/native-attacks-batch1` (or `feature/...`, `fix/...`).
2. Make small commits with clear messages (`data: add 30 native Kazakh attacks`).
3. Before pushing, run:

   ```bash
   ruff format . && ruff check .
   python -m unittest discover -s tests
   kazinject validate data/seed/seed_v0.jsonl   # and any data file you changed
   ```

4. Open a pull request; the other team member reviews it before merging.
5. Commit your own work from your own GitHub account (see [TEAM.md](TEAM.md)).
6. Never commit secrets (Hugging Face tokens, `.env` files) or large model files (`models/`).
7. Before a run whose numbers go into the thesis, commit the code first: `run_info.json` then
   records a clean commit hash.

Data contributions must follow [docs/annotation_guide.md](docs/annotation_guide.md) and
[docs/ethics.md](docs/ethics.md).
