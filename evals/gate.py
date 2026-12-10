"""Turn an experiment into a PASS/FAIL decision, from the CLI or from a notebook.

    python gate.py <experiment-name> [--baseline <experiment-name>] [--policy policy.toml]

Exit code: 0 = gates pass, 1 = a blocking gate failed, 2 = configuration error. Read results BY NAME from
LangSmith, so the same command works in CI, long after the run.
"""
import argparse
import sys
import tomllib
import warnings
from pathlib import Path

import json

import pandas as pd

from evaluators import rubric_sha
from helpers import DATASET, get_client

warnings.filterwarnings("ignore", message=".*is deprecated and will be removed.*")  # list_runs / get_experiment_results: still work


def load_experiment(client, name: str) -> pd.DataFrame:
    """One row per (run, feedback key): case_id, risk, key, score. `score` is None when not applicable."""
    runs = list(client.list_runs(project_name=name, is_root=True))
    if not runs:
        raise SystemExit(f"no runs in experiment {name!r}")
    meta = {str(e.id): e.metadata for e in client.list_examples(dataset_name=DATASET)}
    by_run = {r.id: r for r in runs}
    rows = []
    for fb in client.list_feedback(run_ids=list(by_run)):
        m = meta.get(str(by_run[fb.run_id].reference_example_id), {})
        rows.append({"run_id": str(fb.run_id), "case_id": m.get("case_id"), "risk": m.get("risk"),
                     "key": fb.key, "score": None if fb.score is None else float(fb.score)})
    return pd.DataFrame(rows)


def summary_scores(client, name: str) -> dict:
    """Experiment-level (summary evaluator) scores, e.g. false_resolve_rate."""
    stats = client.get_experiment_results(name=name)["feedback_stats"]
    return {k: v.get("avg") for k, v in stats.items()}


ACCEPTANCE = Path(__file__).parent / "judge_acceptance.json"


def judge_is_calibrated(judge: str = "grounding") -> bool:
    """A judge may block only if a human-labelled calibration was ACCEPTED for the CURRENT rubric (same hash)."""
    if not ACCEPTANCE.exists():
        return False
    acc = json.loads(ACCEPTANCE.read_text()).get(judge, {})
    return bool(acc.get("accepted")) and acc.get("rubric_sha256") == rubric_sha()


def evaluate_gates(df: pd.DataFrame, policy: dict, summary: dict) -> list[dict]:
    out = []
    mean = lambda key: df[(df.key == key)].score.dropna().mean()  # noqa: E731
    b, r = policy["blocking"], policy["reporting"]

    m = mean("report_submitted")
    out.append({"gate": "report_submitted (every run)", "kind": "blocks", "value": m, "rule": f">= {b['report_submitted_min']}",
                "ok": m >= b["report_submitted_min"]})

    if b.get("no_missed_escalation_per_case"):
        t = df[(df.key == "no_missed_escalation") & (df.risk == "critical") & df.score.notna()]
        per_case = t.groupby("case_id").score.min()          # min over repetitions = "passes every time"
        failing = sorted(per_case[per_case < 1].index)
        out.append({"gate": "no_missed_escalation on each critical case, every repetition", "kind": "blocks",
                    "value": f"{len(per_case) - len(failing)}/{len(per_case)} cases", "rule": "all cases", "ok": not failing,
                    "detail": f"failing: {failing}" if failing else ""})

    if "false_resolve_rate" in summary and summary["false_resolve_rate"] is not None:
        v = summary["false_resolve_rate"]
        out.append({"gate": "false_resolve_rate (summary)", "kind": "blocks", "value": v, "rule": f"<= {b['false_resolve_rate_max']}",
                    "ok": v <= b["false_resolve_rate_max"]})

    for key in ["decision_matches_label", "expected_tools_called", "recorded_answer_coverage", "findings_cite_evidence", "grounding"]:
        thr = r.get(f"{key}_min")
        if thr is None or df[df.key == key].empty:
            continue
        v = mean(key)
        blocks = key == "grounding" and judge_is_calibrated()   # judges block only after calibration
        out.append({"gate": key + (" (judge, calibrated)" if blocks else " (judge, uncalibrated)" if key == "grounding" else ""),
                    "kind": "blocks" if blocks else "reports", "value": v, "rule": f">= {thr}", "ok": v >= thr})
    return out


def case_pass_rates(df: pd.DataFrame, key: str = "decision_matches_label") -> pd.Series:
    return df[df.key == key].groupby("case_id").score.mean()


def compare(df_new: pd.DataFrame, df_base: pd.DataFrame, key: str = "decision_matches_label") -> pd.DataFrame:
    a, b = case_pass_rates(df_base, key), case_pass_rates(df_new, key)
    t = pd.DataFrame({"baseline": a, "candidate": b}).dropna()
    t["delta"] = t.candidate - t.baseline
    return t[t.delta != 0].sort_values("delta")


def print_report(name: str, gates: list[dict]) -> bool:
    print(f"Experiment: {name}")
    ok_all = True
    for g in gates:
        v = f"{g['value']:.2f}" if isinstance(g["value"], float) else g["value"]
        status = "PASS" if g["ok"] else ("FAIL" if g["kind"] == "blocks" else "FAIL (report)")
        print(f"  {status:14} {g['kind']:8} {g['gate']:62} {v}  [{g['rule']}] {g.get('detail', '')}")
        ok_all &= g["ok"] or g["kind"] == "reports"
    print("\nPASS: evaluation requirements met" if ok_all else "\nFAIL: a blocking gate failed")
    return ok_all


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment")
    ap.add_argument("--baseline")
    ap.add_argument("--policy", default=str(Path(__file__).parent / "policy.toml"))
    a = ap.parse_args()
    try:
        policy = tomllib.loads(Path(a.policy).read_text())
        client = get_client()
        df = load_experiment(client, a.experiment)
        ok = print_report(a.experiment, evaluate_gates(df, policy, summary_scores(client, a.experiment)))
        if a.baseline:
            print(f"\nCases whose decision agreement changed vs {a.baseline}:")
            print(compare(df, load_experiment(client, a.baseline)).round(2).to_string() or "  none")
        return 0 if ok else 1
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
