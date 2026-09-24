# results/

`kazinject eval --outdir results/<run-name>` writes here:

- `scores.csv`: one row per (text, guard) with the text, its metadata and the score
  (`kazinject errors --scores .../scores.csv` lists the missed attacks and false alarms);
- `summary.md` / `summary.csv`: recall and FPR with 95% confidence intervals, F1 and ROC-AUC by
  guard, language and variant (`kazinject report` re-groups them, e.g. `--by guard,lang`);
- `thresholds.json`: only when `--calibrate-fpr` is used;
- `run_info.json`: the exact command, git commit, library versions, GPU and a hash of every
  data file, so the run can be traced and repeated.

This folder is ignored by git (results can be large and are easy to regenerate). Copy the final
tables that go into the thesis or the paper to `docs/results/` and commit them there together
with the `run_info.json` of the same run. Commit your code before a final run, so that
`git_commit` in `run_info.json` does not end with `+dirty`.
