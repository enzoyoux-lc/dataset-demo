"""Shared helpers so each notebook stays focused on evaluation concepts."""
import json
import os
import time
import warnings
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

HERE = Path(__file__).parent
for _p in (HERE / ".env", HERE.parent / ".env"):   # this folder first, then the repo root; real environment variables also work
    if _p.exists():
        load_dotenv(_p)
        break
warnings.filterwarnings("ignore", message=".*structured output via forced tool calling.*")
warnings.filterwarnings("ignore", message=".*is deprecated and will be removed after.*")   # list_runs still works
DATA = HERE / "data"
os.environ.setdefault("TERM", "dumb")
os.environ.setdefault("NO_COLOR", "1")

DATASET = "evals-starter-tickets"
CALIBRATION = "evals-starter-judge-calibration"
PROD_PROJECT = "evals-starter-prod"
REVIEW_QUEUE = "evals-starter-review"
# Change the two strings (or set the env vars) to use another provider/model.
AGENT_MODEL = os.getenv("EVALS_AGENT_MODEL", "anthropic:claude-haiku-5-5")
JUDGE_MODEL = os.getenv("EVALS_JUDGE_MODEL", "anthropic:claude-sonnet-5-5")


def get_client() -> Client:
    return Client()


def load_jsonl(path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def fresh_dataset(client: Client, name: str, **kwargs):
    """Delete-then-create so notebooks are re-runnable. Only touches the name you pass."""
    if client.has_dataset(dataset_name=name):
        client.delete_dataset(dataset_name=name)
    return client.create_dataset(name, **kwargs)


def sync_examples(client: Client, dataset_id, rows: list[dict]) -> dict:
    """Idempotent loader: rows carry a stable `id`. Creates missing, updates changed, skips identical."""
    existing = {str(e.id): e for e in client.list_examples(dataset_id=dataset_id)}
    new, changed = [], []
    for r in rows:
        cur = existing.get(r["id"])
        if cur is None:
            new.append(r)
        elif (cur.inputs, cur.outputs, {k: v for k, v in cur.metadata.items() if k != "dataset_split"}) != (
                r["inputs"], r.get("outputs"), r.get("metadata")):
            changed.append(r)
    if new:
        client.create_examples(dataset_id=dataset_id, examples=new)
    if changed:
        client.update_examples(dataset_id=dataset_id, updates=changed)
    return {"created": len(new), "updated": len(changed), "unchanged": len(rows) - len(new) - len(changed)}


def latest_experiment(client: Client, prefix: str, dataset: str = DATASET) -> str:
    """Name of the most recent experiment on the dataset whose name starts with `prefix`."""
    ps = [p for p in client.list_projects(reference_dataset_name=dataset, name_contains=prefix) if p.name.startswith(prefix)]
    if not ps:
        raise LookupError(f"no experiment starting with {prefix!r}: run the earlier notebook first")
    return max(ps, key=lambda p: p.start_time).name


def wait_for_feedback(client: Client, run_ids: list, key: str, expected: int, timeout: int = 90) -> list:
    """Feedback is written asynchronously: poll until `expected` rows exist (or the timeout)."""
    t0 = time.time()
    while True:
        fb = list(client.list_feedback(run_ids=run_ids, feedback_key=[key]))
        if len(fb) >= expected or time.time() - t0 > timeout:
            return fb
        time.sleep(3)
