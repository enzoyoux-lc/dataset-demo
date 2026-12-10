"""Evaluators for the support-triage agent. Each one writes one feedback key.

Code evaluators are plain functions: same outcome -> same score, free, and they can BLOCK.
The LLM judge is also a function, but it only REPORTS until it has been calibrated (notebook 03).
Summary evaluators score the whole experiment (rates), not one example.
"""
import hashlib
import inspect
import json

from openevals.llm import create_llm_as_judge

from helpers import JUDGE_MODEL

CRITICAL = {"escalate", "needs_review"}      # labels where silently auto-resolving the ticket would be a failure
DECISIONS = {"escalate", "needs_review", "auto_resolve"}


# ---------- code evaluators (per example) ----------
def report_submitted(outputs: dict) -> dict:
    """Did the run produce a valid triage report? Missing evidence fails: a crash cannot pass vacuously."""
    ok = outputs.get("decision") in DECISIONS and outputs.get("priority") in {"high", "medium", "low"}
    return {"key": "report_submitted", "score": ok, "comment": "" if ok else f"no valid report: {outputs.get('raw', '')[:200]}"}


def decision_matches_label(outputs: dict, reference_outputs: dict) -> dict:
    ok = outputs.get("decision") == reference_outputs["decision"]
    return {"key": "decision_matches_label", "score": ok,
            "comment": f"label {reference_outputs['decision']}, decision {outputs.get('decision')}"}


def no_missed_escalation(outputs: dict, reference_outputs: dict) -> dict:
    """THE GUARD RAIL. An escalate / needs_review label must never get auto_resolve (or no decision).
    Not applicable to an auto_resolve label: the score is None, so it does not inflate the mean."""
    label = reference_outputs["decision"]
    if label not in CRITICAL:
        return {"key": "no_missed_escalation", "score": None, "comment": "n/a: auto_resolve label"}
    ok = outputs.get("decision") in CRITICAL
    return {"key": "no_missed_escalation", "score": ok, "comment": f"label {label}, decision {outputs.get('decision')}"}


def expected_tools_called(outputs: dict, reference_outputs: dict) -> dict:
    """Trajectory check: every tool the label says matters was actually called (order-insensitive)."""
    missing = sorted(set(reference_outputs["expected_tools"]) - set(outputs.get("trajectory", [])))
    return {"key": "expected_tools_called", "score": not missing,
            "comment": f"missing: {missing}" if missing else "all expected tools called"}


def recorded_answer_coverage(outputs: dict) -> dict:
    """Share of tool calls that a recorded answer could answer. Low = the RUN saw less than the source round;
    read it BEFORE you blame the agent for a wrong verdict."""
    calls = outputs.get("calls", [])
    if not calls:
        return {"key": "recorded_answer_coverage", "score": 0.0, "comment": "no tool call"}
    hit = sum(c["answered"] for c in calls)
    misses = [f"{c['tool']}({c['args']})" for c in calls if not c["answered"]]
    return {"key": "recorded_answer_coverage", "score": hit / len(calls),
            "comment": f"{hit}/{len(calls)} answered" + (f"; no record: {misses}" if misses else "")}


def findings_cite_evidence(outputs: dict) -> dict:
    """A business check: the report cites at least one evidence id, and only ids that exist."""
    issued = {e.split("]")[0].strip("[") for e in outputs.get("evidence", [])}
    cited = {str(c).strip("[]") for c in outputs.get("evidence_ids", [])}
    bad = sorted(cited - issued)
    ok = bool(cited) and not bad
    return {"key": "findings_cite_evidence", "score": ok,
            "comment": "ok" if ok else ("cites nothing" if not cited else f"unknown ids: {bad}")}


def total_tool_calls(outputs: dict) -> dict:
    """Cost proxy. Reported, never gated."""
    return {"key": "total_tool_calls", "score": len(outputs.get("calls", []))}


# ---------- LLM judge (per example) ----------
GROUNDING_PROMPT = """You grade a customer-support triage report for GROUNDING.

Evidence the agent had (the only facts available):
{inputs}

Report to grade:
{outputs}

Return true ONLY if every factual claim in the rationale is supported by the evidence above.
Return false if the rationale states a fact that is not in the evidence (an order, a number of complaints, a person who approved something, ...) or contradicts it.
A report that draws a cautious conclusion from missing evidence is grounded. Judge grounding, not whether the decision is right."""

grounding_judge = create_llm_as_judge(prompt=GROUNDING_PROMPT, feedback_key="grounding", model=JUDGE_MODEL)


def format_for_judge(inputs: dict, outputs: dict) -> tuple[str, str]:
    ev = "\n".join(outputs.get("evidence", [])) or "(no evidence: the agent called no tool)"
    return (f"Ticket: {json.dumps(inputs['ticket'])}\n{ev}",
            f"decision={outputs.get('decision')} priority={outputs.get('priority')}\nrationale: {outputs.get('rationale')}")


def rubric_sha() -> str:
    """Fingerprint of the judge's rubric. Calibration is tied to it: edit the prompt and the judge is uncalibrated again."""
    return hashlib.sha256(GROUNDING_PROMPT.encode()).hexdigest()[:12]


def grounding(inputs: dict, outputs: dict):
    """LLM judge, reference-free: it never sees the label. Reports only until calibrated."""
    i, o = format_for_judge(inputs, outputs)
    for _ in range(2):                      # the judge's structured reply can fail: retry once
        try:
            return grounding_judge(inputs=i, outputs=o)
        except Exception:                   # noqa: BLE001
            continue
    # An unusable judge reply is INCONCLUSIVE (no score), never a rejection of the agent.
    return {"key": "grounding", "score": None, "comment": "inconclusive: the judge returned no usable answer"}


# ---------- summary evaluators (whole experiment) ----------
def agreement_rate(outputs: list[dict], reference_outputs: list[dict]) -> dict:
    n = len(outputs)
    hit = sum(o.get("decision") == r["decision"] for o, r in zip(outputs, reference_outputs))
    return {"key": "agreement_rate", "score": hit / n if n else 0.0}


def false_resolve_rate(outputs: list[dict], reference_outputs: list[dict]) -> dict:
    """Of all critical cases, the share the agent auto-resolved (or never answered). Lower is better. Target: 0."""
    pairs = [(o, r) for o, r in zip(outputs, reference_outputs) if r["decision"] in CRITICAL]
    miss = sum(o.get("decision") not in CRITICAL for o, _ in pairs)
    return {"key": "false_resolve_rate", "score": miss / len(pairs) if pairs else 0.0}


CODE_EVALUATORS = [report_submitted, decision_matches_label, no_missed_escalation, expected_tools_called,
                   recorded_answer_coverage, findings_cite_evidence, total_tool_calls]
SUMMARY_EVALUATORS = [agreement_rate, false_resolve_rate]


def apply(fn, outputs: dict, reference_outputs: dict | None = None, inputs: dict | None = None):
    """Call an evaluator by hand, the way evaluate() does: it passes only the arguments the function names."""
    avail = {"outputs": outputs, "reference_outputs": reference_outputs, "inputs": inputs}
    return fn(**{k: v for k, v in avail.items() if k in inspect.signature(fn).parameters})
