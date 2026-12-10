# LangSmith examples

Two independent sets of notebooks. Each folder has its own README, requirements and `.env.example`; they can share one virtualenv and one `.env` at the repo root.

| Folder | For | Start with |
|---|---|---|
| [`datasets/`](datasets) | **Building datasets**: the UI, JSONL, SDK and CLI, reference outputs, splits, versions, metadata. | `01_dataset_ui_tour.ipynb` |
| [`evals/`](evals) | **Evaluating an agent**: code evaluators, LLM-as-a-judge from scratch, calibration, repetitions, a release gate, production traces, decision models. | `00_quickstart_your_own_data.ipynb` |

Suggested order: `datasets/` to learn how a dataset is shaped, then `evals/` to use one.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r datasets/requirements.txt -r evals/requirements.txt
cp evals/.env.example .env        # fill in the keys; .env is git-ignored
jupyter lab
```

Never commit `.env`.
