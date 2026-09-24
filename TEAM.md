# Team and responsibilities

Keep this file up to date. Clear roles avoid conflicts later, and the thesis committee and
graduate-school admissions will ask each of you what *you* did.

| | Member A | Member B |
|---|---|---|
| Name | Akylbek Ongarbekov | Dinmukhamed Sabituly |
| GitHub | [@Drum1er](https://github.com/Drum1er) | [@GuruDima](https://github.com/GuruDima) |
| Main area | **Data and evaluation** | **Defences and engineering** |
| Research questions | RQ1, RQ2 | RQ3, RQ4 |
| Owns | `data/`, `docs/annotation_guide.md`, variant generators (`alphabets.py` incl. the Arabic script, `perturb.py`, `codeswitch.py`), annotation agreement (`annotation.py`), evaluation runs and error analysis (`kazinject errors`) | `normalize.py`, `guards/`, fine-tuning (`train.py`), token-budget experiment (`longctx.py`, `scripts/token_budget.py`), web demo (`demo.py`), Hugging Face release (`scripts/push_to_hub.py`), CI |
| Thesis chapter | _to be agreed with the supervisor_ | _to be agreed with the supervisor_ |

**Shared work:** literature review, cross-checking each other's annotations (inter-annotator
agreement), the paper, the thesis defence.

## Rules we agreed on

- Every change goes through a pull request and is reviewed by the other member.
- Each member commits their own work from their own GitHub account, so the history shows who
  did what. `Co-authored-by:` lines are used only when both really worked on a commit.
- Both members may present the project in their portfolios and CVs as a *team project*, each
  describing their own contribution.
- Paper author order: _write the agreed order and the reason here (e.g. by contribution)_.
- AI assistance is disclosed in the README and in the thesis, following the university's rules.

## Decision log

| Date | Decision |
|---|---|
| 2026-09-24 | Topic taken as a two-person diploma project; roles as above (draft). |
| 2026-09-25 | Repository: github.com/Drum1er/kazinject; @GuruDima to be added as a collaborator. |
