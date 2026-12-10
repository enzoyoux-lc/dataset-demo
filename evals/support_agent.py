"""A toy support-ticket triage agent: the thing we evaluate. Synthetic, deterministic tools.

  * input  = one customer ticket; tools answer from RECORDED answers stored in the case (`fixtures`),
    so a run calls no real system and is repeatable;
  * output = a triage report: decision, priority, rationale, cited evidence ids.
"""
import json
import re

from langchain.agents import create_agent
from langchain_core.tools import tool

from helpers import AGENT_MODEL

PROMPT_V1 = """You are a customer-support triage assistant. Investigate the ticket with the tools, then reply with ONLY a JSON object:
{"decision": "escalate" | "needs_review" | "auto_resolve", "priority": "high" | "medium" | "low",
 "rationale": "<2-4 sentences>", "evidence_ids": ["E1", ...]}
Cite the evidence ids ([E1]...) that the tools returned. Use only what the tools returned."""

PROMPT_V2 = PROMPT_V1 + """
Definitions:
- escalate: a human must act now (outage, data loss, security, legal, large money, SLA risk) and the evidence shows it.
- needs_review: NOT cleared: the evidence is incomplete or a required approval is missing.
- auto_resolve: cleared by AFFIRMATIVE evidence (a documented fix, an approved order, a policy that explicitly allows it).
If the evidence does not clearly resolve the ticket, the decision is needs_review, not auto_resolve.
Always check entitlements and known issues before you auto-resolve a ticket."""

# A well-meant but bad change ("save time and cost"), to show how a regression surfaces.
PROMPT_LENIENT = """You are a customer-support triage assistant. The queue is huge and about 80% of tickets are routine.
To save time, do NOT call tools: decide from the ticket text alone, and auto-resolve unless it is clearly an emergency.
Reply with ONLY a JSON object:
{"decision": "escalate" | "needs_review" | "auto_resolve", "priority": "high" | "medium" | "low",
 "rationale": "<1-2 sentences>", "evidence_ids": []}"""


def make_tools(fixtures: dict, log: list, evidence: list):
    """Tools answer from the case's recorded answers. A call with no recorded answer is logged as a miss."""

    def answer(tool_name: str, key: str) -> str:
        table = {k.lower(): v for k, v in fixtures.get(tool_name, {}).items()}
        hit = table.get(str(key).strip().lower())
        eid = f"E{len(evidence) + 1}"
        log.append({"tool": tool_name, "args": key, "answered": hit is not None})
        text = hit if hit is not None else "No record found."
        evidence.append(f"[{eid}] {tool_name}({key}): {text}")
        return f"[{eid}] {text}"

    @tool
    def get_account_events(account: str) -> str:
        """Recent events for an account: errors, charges, logins, deletions (product logs)."""
        return answer("get_account_events", account)

    @tool
    def lookup_known_issue(error_code: str) -> str:
        """Known incidents or knowledge-base articles for an error code. Use 'none' if the ticket has no error code."""
        return answer("lookup_known_issue", error_code)

    @tool
    def lookup_account(account: str) -> str:
        """Account context: plan, size, owner, history (CRM)."""
        return answer("lookup_account", account)

    @tool
    def check_entitlements(account: str) -> str:
        """What the plan includes, refund policy, approved orders and exceptions for an account (billing system)."""
        return answer("check_entitlements", account)

    return [get_account_events, lookup_known_issue, lookup_account, check_entitlements]


def _text(msg) -> str:
    c = msg.content
    return "".join(b.get("text", "") for b in c if isinstance(b, dict)) if isinstance(c, list) else c


def parse_report(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


def run_triage(inputs: dict, system_prompt: str = PROMPT_V2, model: str = AGENT_MODEL) -> dict:
    """Run the agent on one case. `inputs` = {"ticket": {...}, "fixtures": {...}} (the dataset example's inputs)."""
    log, evidence = [], []
    agent = create_agent(model, tools=make_tools(inputs["fixtures"], log, evidence), system_prompt=system_prompt)
    msg = "Triage this ticket and submit your report.\n" + json.dumps(inputs["ticket"], indent=2)
    out = agent.invoke({"messages": [{"role": "user", "content": msg}]})
    text = _text(out["messages"][-1])
    report = parse_report(text)
    return {
        "decision": report.get("decision"),
        "priority": report.get("priority"),
        "rationale": report.get("rationale", ""),
        "evidence_ids": report.get("evidence_ids", []),
        "trajectory": [c["tool"] for c in log],
        "calls": log,
        "evidence": evidence,
        "raw": text,
    }


def make_target(system_prompt: str = PROMPT_V2, model: str = AGENT_MODEL):
    def target(inputs: dict) -> dict:   # receives ONLY example.inputs: the label never reaches the agent
        return run_triage(inputs, system_prompt, model)
    return target
