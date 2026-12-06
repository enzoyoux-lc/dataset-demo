# LangSmith datasets: sample code

Notebooks and scripts for exploring how to **create and organise datasets in LangSmith**: from JSONL, the SDK and the CLI; what can go in as reference outputs; splits, versions and metadata. A short evals/experiments example shows how a dataset is consumed. Everything is meant to be read, run and modified.

Related docs: [Manage datasets (UI)](https://docs.langchain.com/langsmith/manage-datasets-in-application) · [Programmatic management](https://docs.langchain.com/langsmith/manage-datasets-programmatically) · [Versions and splits](https://docs.langchain.com/langsmith/manage-datasets) · [Evaluation concepts](https://docs.langchain.com/langsmith/evaluation-concepts) · [CLI](https://docs.langchain.com/langsmith/langsmith-cli)

## Setup

Requires Python 3.10+ and, for the CLI cells, the [`langsmith` CLI](https://docs.langchain.com/langsmith/langsmith-cli) and `jq`.

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env        # then fill in your keys
.venv/bin/jupyter lab       # pick the venv's Python 3 kernel
```

Run the notebooks in order. Datasets they create are named `demo-*`; the experiments in notebook 06 are prefixed `assistant-`. `99_cleanup.ipynb` deletes the `demo-*` datasets (and their experiments) when you are done.

### Model access: gateway or another client

`.env.example` is set up for the LangSmith gateway (`ANTHROPIC_BASE_URL` points at the gateway and `ANTHROPIC_API_KEY` reuses the gateway key). **The code has no gateway-specific logic**, so no code change is needed to use something else:

| You use | What to change |
|---|---|
| **Anthropic directly** | In `.env`, delete `LANGSMITH_GATEWAY`, `LC_GATEWAY_KEY` and `ANTHROPIC_BASE_URL`, and set `ANTHROPIC_API_KEY` to your own key. Nothing in the code changes. |
| **Another provider** (OpenAI, Bedrock, Azure, …) | Install its LangChain package (e.g. `langchain-openai`), set its credentials in `.env`, and change the two model strings: `build_agent(model=...)` in `agent.py` and the judge `model=` in `06_evals_and_experiments.ipynb`. Both use LangChain's `"provider:model"` format, e.g. `"openai:gpt-4o-mini"`. |

Only notebooks 06 and 07 call a model; 01 to 05 only need `LANGSMITH_API_KEY`.

## What each file does

### Notebooks

| File | What it covers |
|---|---|
| `01_dataset_ui_tour.ipynb` | Anatomy of a dataset (inputs, reference outputs, metadata, split, versions). Creates one dataset and lists what to look at in the UI and the ways examples get added. |
| `02_create_from_jsonl.ipynb` | Loading JSONL via UI import, the SDK (including an idempotent loader with stable ids) and the CLI. Checks what survives each route. |
| `03_create_with_sdk_and_cli.ipynb` | Creating a dataset with a JSON schema, adding, updating, deleting and filtering examples, and the same lifecycle with the CLI. |
| `04_reference_outputs.ipynb` | The kinds of reference output (exact label, reference answer, must-include, rubric, expected trajectory, structured fields, none) and which evaluator uses each. Also attachments. |
| `05_splits_versions_metadata.ipynb` | What splits are and why they exist, how to assign and query them, plus dataset versions, tags and diffs, and how these differ from metadata. |
| `06_evals_and_experiments.ipynb` | A short example of using a dataset: run an agent on the `dev` split, compare a changed prompt, then run on the held-out `test` split pinned to a tagged version. |
| `07_beyond_the_basics.ipynb` | Turning traces into examples, export/share/clone, and a checklist of dataset best practices. |
| `99_cleanup.ipynb` | Lists and deletes the `demo-*` datasets created by the notebooks. |

### Code

| File | What it does |
|---|---|
| `agent.py` | A small tool-calling agent (weather, calculator, unit conversion, all deterministic fakes) built with `langchain.agents.create_agent`. It only exists as something to run experiments against. `run_agent` returns the final answer and the ordered tool-call trajectory. |
| `helpers.py` | Shared helpers: loads `.env`, builds the LangSmith client, reads JSONL, `fresh_dataset` (delete and recreate by name so notebooks can be re-run), and `sync_examples` (idempotent create/update/skip by example id). |
| `make_data.py` | Regenerates the three files in `data/` from one list of cases. |

### Data (`data/`)

| File | Contents |
|---|---|
| `assistant_examples.jsonl` | 24 cases in the recommended shape: `{inputs, outputs, metadata, split}`. |
| `assistant_flat.jsonl` | The same cases as flat columns (`question`, `answer`, `expected_tools`, `category`, …), like a typical export. Use it to try the UI importer's column mapping. |
| `assistant_extra.jsonl` | Two additional examples used to show how adding examples creates a new dataset version. |

### Configuration

| File | Purpose |
|---|---|
| `.env.example` | Template for the environment variables the notebooks read. Copy to `.env` (which is git-ignored). |
| `requirements.txt` | Python dependencies. |
| `.gitignore` | Keeps `.env`, the virtualenv and caches out of git. |

## Things worth knowing

* `langsmith dataset upload` (CLI) keeps only `inputs` and `outputs`; **metadata and splits are dropped**. Use the SDK, or `langsmith example create --split --metadata` per example, when you need them.
* `create_examples` is not an upsert: re-sending an existing `id` returns a 409. `helpers.sync_examples` diffs first.
* Splits are stored in `metadata.dataset_split`; an example with no split belongs to the default `base` split.
* A dataset schema makes LangSmith reject malformed examples when they are written (HTTP 422).
