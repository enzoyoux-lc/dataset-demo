"""Tiny helpers shared by the notebooks so each notebook stays focused on the dataset concepts."""
import json
from pathlib import Path

import os

from dotenv import load_dotenv
from langsmith import Client

load_dotenv(override=True)  # a shell-level ANTHROPIC_BASE_URL must not win over .env
DATA = Path(__file__).parent / "data"
os.environ.setdefault("TERM", "dumb")  # stops the CLI emitting terminal-query escape codes into notebook output
os.environ.setdefault("NO_COLOR", "1")


def get_client() -> Client:
    return Client()


def load_jsonl(path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def fresh_dataset(client: Client, name: str, **kwargs):
    """Delete-then-create so notebooks are re-runnable. Only touches the name you pass."""
    if client.has_dataset(dataset_name=name):
        client.delete_dataset(dataset_name=name)
    return client.create_dataset(name, **kwargs)


def dataset_url(ds) -> str:
    return getattr(ds, "url", None) or f"(open '{ds.name}' under Datasets & Experiments)"


def sync_examples(client: Client, dataset_id, rows: list[dict]) -> dict:
    """Idempotent loader: rows carry a stable `id`. Creates missing, updates changed, skips identical.

    `create_examples` alone is NOT an upsert (re-sending an existing id returns 409), so we diff first.
    """
    existing = {str(e.id): e for e in client.list_examples(dataset_id=dataset_id)}
    new, changed = [], []
    for r in rows:
        cur = existing.get(r["id"])
        if cur is None:
            new.append(r)
        elif (cur.inputs, cur.outputs, {k: v for k, v in cur.metadata.items() if k != "dataset_split"}) != (
                r["inputs"], r.get("outputs"), r.get("metadata")):  # server adds metadata.dataset_split
            changed.append(r)
    if new:
        client.create_examples(dataset_id=dataset_id, examples=new)
    if changed:
        client.update_examples(dataset_id=dataset_id, updates=changed)
    return {"created": len(new), "updated": len(changed), "unchanged": len(rows) - len(new) - len(changed)}
