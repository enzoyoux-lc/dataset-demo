# LangSmith evals starter

Hands-on notebooks for **your first evals**: how to build a test set for an LLM agent, score it with code and with an LLM judge, trust (or distrust) that judge, compare versions, and turn the result into a release decision.

Everything runs on a small, fully **synthetic** example: a *customer-support triage agent* that reads a ticket, looks things up with four tools, and decides **escalate**, **needs_review** or **auto_resolve**. The stakes are asymmetric (silently auto-resolving a ticket that needed a human is much worse than escalating one that did not), which is exactly the situation where a single average score misleads you.

No real customers, companies or incidents appear anywhere. All names, accounts and numbers are invented.

## What you will learn

| Topic | Where |
|---|---|
| The eval loop: dataset → target → evaluators → experiment | `00`, `01` |
| Writing a dataset: inputs, reference outputs, metadata, **splits** | `01` |
| **Code evaluators**, a *guard-rail* evaluator, trajectory checks, summary evaluators | `02` |
| **LLM-as-a-judge from scratch**: rubric, output label, reasoning, few-shot, model, where it runs (7 design choices, 7 variants compared) | `02b` |
| **Calibrating** a judge against human labels, and when it may block a release | `03` |
| **Repetitions**, comparing experiments, a **release gate** with an exit code for CI | `04` |
| Turning **production traces** into new test cases (annotation queues, online evaluators) | `05` |
| **Decision models** as an alternative judge (typed questions instead of a prompt) | `06` |

## Quick start

```bash
git clone <this repo> && cd <this repo>/evals
python -m venv .venv && source .venv/bin/activate        # or: uv venv && uv pip install -r requirements.txt
pip install -r requirements.txt
cp .env.example .env                                     # then fill in the two keys below
jupyter lab
```

You need:

* a **LangSmith** account and API key (free tier is enough for notebooks 00 to 05): <https://smith.langchain.com>
* an **Anthropic** API key (the agent and the judge default to `claude-haiku-5-5` and `claude-sonnet-5-5`). To use another provider, change `AGENT_MODEL` / `JUDGE_MODEL` in `helpers.py` (or set `EVALS_AGENT_MODEL` / `EVALS_JUDGE_MODEL`) and install that provider's `langchain-*` package.

Open `00_quickstart_your_own_data.ipynb` first. It is the smallest complete loop (10 examples, 2 evaluators) and takes about a minute.

`.env` is git-ignored. Never commit keys. (You can put one `.env` in this folder or in the repo root; both folders read it.)

## Notebooks

Run them in order. Each recreates its own `evals-starter-*` dataset, so re-running is safe (note that deleting a dataset also deletes the experiments attached to it).

| Notebook | What it covers | Model calls (approx.) |
|---|---|---|
| `00_quickstart_your_own_data` | The 5-step loop on your own data: dataset, target, a code evaluator, a judge, compare two versions. | ~50 |
| `01_eval_anatomy_and_dataset` | What an eval is. Builds the 20-case ticket dataset (ticket + recorded tool answers + label + metadata + splits). | 1 |
| `02_code_evaluators_and_first_experiment` | Evaluators are functions. The guard rail `no_missed_escalation`, trajectory and coverage checks, summary evaluators. First experiment on the `smoke` split. | ~5 agent runs |
| `02b_llm_judge_from_scratch` | Build a judge and compare the options on 14 human-labelled reports: vague vs specific rubric, boolean / categorical / continuous labels, reasoning, few-shot, `openevals`. Where a judge can live. Checklist. | ~110 judge calls |
| `03_llm_judge_and_calibration` | A reference-free `grounding` judge, re-scoring an existing experiment, **calibration** against human labels, acceptance tied to the rubric hash. | ~25 judge calls |
| `04_repetitions_compare_and_gate` | Three experiments (baseline, candidate, a bad change) × 3 repetitions; `gate.py` turns an experiment into PASS/FAIL. | ~135 agent runs + judge (a few minutes) |
| `05_production_loop` | Prod traces → annotation queue → `staging` split; the join step a trace needs to become a case; online evaluators. | ~3 agent runs |
| `06_decision_model_evaluator` | Decision models vs LLM judges. Builds (but by default does not send) the request that creates one. | none |
| `99_cleanup` | Deletes everything named `evals-starter-*`. | none |

All notebooks are saved with outputs, so you can read them without running anything. LLM outputs vary: the saved numbers are one run.

## How to run evals on a dataset

The core of every notebook is one call:

```python
from langsmith import Client
client = Client()

results = client.evaluate(
    target,                                     # your function: example.inputs -> outputs dict
    data=client.list_examples(dataset_name="evals-starter-tickets", splits=["smoke"]),   # or just a dataset name
    evaluators=[decision_matches_label, no_missed_escalation, grounding],               # functions returning a score
    summary_evaluators=[false_resolve_rate],    # rates over the whole experiment
    experiment_prefix="triage-v2",
    metadata={"prompt": "v2"},                  # shows up as a column; use it to tell experiments apart
    num_repetitions=3,                          # run every example 3 times to measure consistency
    max_concurrency=8,
)
```

* **Dataset.** Create it in code (`client.create_dataset` + `client.create_examples`, see `helpers.py` and notebook 01), upload a CSV/JSONL in the UI, or add traces from a tracing project.
* **Target.** Any function `inputs -> dict`. It receives the example's inputs only, never the label.
* **Evaluators.** Functions that take any of `inputs`, `outputs`, `reference_outputs` and return a bool, a number or `{"key", "score", "comment"}`. See `evaluators.py`.
* **Results.** In the LangSmith UI (*Datasets & Experiments* → your dataset → *Tests*) or `results.to_pandas()`.
* **Re-score without re-running the agent.** `evaluate("<existing experiment name>", evaluators=[new_evaluator])` adds scores to runs you already have (notebook 03). To add more *repetitions* later, start a new experiment: an experiment's repetitions are fixed when it runs.
* **From the command line / CI.** `python gate.py <experiment-name> [--baseline <experiment-name>]` reads an experiment by name and applies the rules in `policy.toml`. Exit code `0` pass, `1` a blocking rule failed, `2` configuration error.

## Use it on your own agent

1. **Define the shape of one case.** What goes in (`inputs`), what the right answer or behaviour is (`outputs`, often partial), what you will slice by (`metadata`), which group it belongs to (`split`). Start with 10 to 20 cases you wrote by hand. See `data/ticket_cases.jsonl` and `make_data.py`.
2. **Wrap your agent as a target.** Replace `support_agent.py` with a function that runs your agent and returns a dict containing what the evaluators need (the final answer, the tools it called, the evidence it saw). If your agent calls real systems, record their answers in the case, as here, so runs are repeatable and side-effect free.
3. **Start with code evaluators** in `evaluators.py`: anything a function can check (right label, right tool called, citation exists, output is valid). Add one **guard-rail** evaluator for your worst failure and make it an *every-repetition* rule.
4. **Add an LLM judge only for what code cannot see**, written like `GROUNDING_PROMPT` and designed with the checklist at the end of notebook 02b. Keep it report-only until you have measured it against human labels (notebook 03).
5. **Write the release rule down** in `policy.toml` (a few strict blocking rules, the rest reporting) and run `gate.py` in CI.
6. **Feed it from production.** Review a sample of real traces in an annotation queue and promote the good ones into the dataset (notebook 05).

## Files

| File | What it does |
|---|---|
| `support_agent.py` | The toy agent: 4 tools answering from recorded fixtures, three prompts (`PROMPT_V1`, `PROMPT_V2`, `PROMPT_LENIENT`), `make_target`. |
| `evaluators.py` | 7 code evaluators, the `grounding` judge, 2 summary evaluators, `rubric_sha()`. |
| `gate.py` + `policy.toml` | The release gate. A judge blocks only if `judge_acceptance.json` matches the current rubric hash. |
| `helpers.py` | `.env` loading, idempotent dataset loader, `latest_experiment`, `wait_for_feedback`, dataset names, model names. |
| `make_data.py` | Regenerates `data/ticket_cases.jsonl` (20 cases) and `data/judge_calibration.jsonl` (14 labelled reports). |

## Good to know

* Feedback written to an *existing* experiment arrives asynchronously: poll (`wait_for_feedback`) before reading it back.
* `client.list_runs` and `client.get_experiment_results` print a deprecation notice. They still work; `helpers.py` silences it. Migrate `gate.py` to `client.runs.query()` when you adopt a newer SDK.
* `no_missed_escalation` returns `score=None` for labels where it does not apply, so the average over critical cases stays honest.
* The calibration set is 14 synthetic items labelled by the author. It demonstrates the method; a real calibration needs labels from your domain experts and more of them.
* `judge_acceptance.json` is generated by notebook 03 and git-ignored.
* Some models reject non-default sampling parameters (for example `temperature`); the notebooks do not set them.

## License

Add a `LICENSE` file of your choice before publishing.
