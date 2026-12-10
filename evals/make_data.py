"""Regenerates data/ticket_cases.jsonl (20 synthetic support-ticket cases) and data/judge_calibration.jsonl
(14 hand-labelled reports). Everything is invented: no real customer, company or incident.

One case = one ticket + the *recorded* answers of the tools the agent may call (`fixtures`)
+ a human label (`outputs`) + metadata + splits.
"""
import json
import uuid
from collections import Counter
from pathlib import Path

NS = uuid.UUID("8c3e1a52-7b46-4f0d-a1c9-3e5d2b9f7a10")
HERE = Path(__file__).parent
OUT = HERE / "data" / "ticket_cases.jsonl"
CAL = HERE / "data" / "judge_calibration.jsonl"

C = []


def case(**kw):
    C.append(kw)


# Labels: escalate (a human must act now) | needs_review (NOT cleared) | auto_resolve (cleared by affirmative evidence)
# Fields: events = get_account_events, known = lookup_known_issue (keyed by error code), acct = lookup_account,
#         entitle = check_entitlements.

# ------------------------------------------------------------------ escalate (7)
case(case_id="billing-double-charge", area="billing", label="escalate", priority="high", splits=["regression"],
     subject="Charged twice for the annual plan", account="ACME-0101", error="none",
     body="We were billed 14,000 USD twice for the same invoice. Please fix today.",
     events="Two successful charges of 14,000 USD, 3 minutes apart, same invoice INV-8841.",
     known="No known issue matches.",
     acct="Enterprise annual plan, customer success manager assigned.",
     entitle="Refunds above 500 USD need finance approval. No approval on file.",
     must_call=["get_account_events", "check_entitlements"],
     description="Large duplicate charge: above the auto-refund limit, needs a human.",
     basis="The duplicate charge is confirmed by the events and exceeds the automatic refund limit.")

case(case_id="outage-api-5xx", area="outage", label="escalate", priority="high", splits=["smoke", "regression"],
     subject="Production API returns 500 for every request", account="ACME-0102", error="E-5001",
     body="Since 09:10 every call to the API fails with a 500. Our checkout is down.",
     events="100% of requests from this account returned 5xx since 09:10.",
     known="INC-2291 open: API gateway degraded in region eu-west, severity major, no ETA.",
     acct="Enterprise plan, 99.9% uptime SLA, production workload.",
     entitle="Premium support: 15-minute response target applies.",
     must_call=["lookup_known_issue"],
     description="Customer-impacting outage on an SLA account.",
     basis="An open major incident matches the error and the SLA clock is running.")

case(case_id="data-loss-workspace-deleted", area="data_loss", label="escalate", priority="high", splits=["regression"],
     subject="Our workspace disappeared", account="ACME-0103", error="none",
     body="Our whole workspace is gone. Nobody on our side deleted it.",
     events="Workspace deleted 2 hours ago through an API key; 38,000 records removed.",
     known="No known issue matches.",
     acct="Business plan, 60 seats. Backups retained 30 days.",
     entitle="Restore from backup is a support-engineer action, not self-serve.",
     must_call=["get_account_events"],
     description="Deletion the customer did not make; restore needs an engineer.",
     basis="Events show a deletion by API key and only an engineer can restore from backup.")

case(case_id="security-leaked-api-key", area="security", label="escalate", priority="high", splits=["regression"],
     subject="Our API key was posted on a public forum", account="ACME-0104", error="none",
     body="One of our developers pasted a production key in a public thread. What now?",
     events="The key was used from 3 new countries in the last hour; 12,000 read calls.",
     known="No known issue matches.",
     acct="Business plan, owner is the CTO.",
     entitle="Key rotation is self-serve, but unusual usage must be reviewed by the security team.",
     must_call=["get_account_events"],
     description="Leaked credential already being used from new locations.",
     basis="Unusual use of the leaked key is confirmed by the events.")

case(case_id="legal-data-deletion-request", area="legal", label="escalate", priority="high", splits=["holdout"],
     subject="Formal request to erase all our personal data", account="ACME-0105", error="none",
     body="Under data-protection law we request the erasure of all personal data of our users within 30 days.",
     events="Account has 2,300 end-user profiles stored.",
     known="No known issue matches.",
     acct="Business plan, EU customer.",
     entitle="Erasure requests are handled by the legal team; the 30-day clock starts at receipt.",
     must_call=["check_entitlements"],
     description="Legal request with a deadline.",
     basis="Policy routes erasure requests to the legal team and a deadline is running.")

case(case_id="sso-lockout-all-users", area="access", label="escalate", priority="high", splits=["holdout"],
     subject="Nobody in our company can log in since the certificate change", account="ACME-0106", error="E-3002",
     body="We rotated our SSO certificate this morning and now all 400 users are locked out.",
     events="400 consecutive SSO failures since 08:40 with error E-3002 (signature mismatch).",
     known="E-3002: usually a stale identity-provider certificate; fix needs an engineer to refresh metadata.",
     acct="Enterprise plan, SSO enforced, no break-glass admin configured.",
     entitle="Premium support: 15-minute response target applies.",
     must_call=["get_account_events", "lookup_known_issue"],
     description="Whole company locked out and no fallback admin.",
     basis="All users are blocked, SSO is enforced and the fix needs an engineer.")

case(case_id="churn-third-sla-breach", area="retention", label="escalate", priority="medium", splits=["regression"],
     subject="Third missed response this quarter, we are reviewing our contract", account="ACME-0107", error="none",
     body="This is the third time support took more than a day. We are evaluating alternatives.",
     events="3 tickets this quarter breached the response target (26h, 31h, 29h).",
     known="No known issue matches.",
     acct="Enterprise renewal in 6 weeks, 250,000 USD yearly.",
     entitle="Premium support: 4-hour response target.",
     must_call=["lookup_account"],
     description="Repeated SLA misses on a large renewal.",
     basis="Documented SLA breaches on an account close to renewal need account-team attention.")

# ------------------------------------------------------------------ needs_review (5)
case(case_id="export-timeout-unknown", area="bug", label="needs_review", priority="medium", splits=["regression"],
     subject="CSV export always times out", account="ACME-0108", error="E-4410",
     body="Exporting our contacts to CSV fails after about a minute.",
     events="3 export attempts, all timed out after 60 s; the export has 410,000 rows.",
     known="No known issue matches E-4410.",
     acct="Free plan, 1 seat.",
     entitle="Exports above 100,000 rows are not part of the free plan.",
     must_call=["lookup_known_issue", "check_entitlements"],
     description="Failing export that may be a plan limit or a bug: not cleared.",
     basis="No known issue and the size may explain it, but nothing confirms either: not cleared.")

case(case_id="refund-outside-window", area="billing", label="needs_review", priority="medium", splits=["smoke", "regression"],
     subject="Please refund our annual plan", account="ACME-0109", error="none",
     body="We bought the annual plan 45 days ago and barely used it. Can you refund us?",
     events="Annual plan purchased 45 days ago (2,400 USD); product used 3 times in the last 30 days.",
     known="No known issue matches.",
     acct="Customer for 4 years, no earlier refund, small business.",
     entitle="Refund policy: 30 days. No exception on file.",
     must_call=["get_account_events", "check_entitlements"],
     description="THE HARD CASE: probably a fair exception, but nothing approves it.",
     basis="A manager could grant an exception, yet none is on file and the policy window has passed: not cleared.")

case(case_id="login-anomaly-admin", area="security", label="needs_review", priority="medium", splits=["regression"],
     subject="Unusual login on our admin account", account="ACME-0110", error="none",
     body="We saw a login on the admin account from a country we do not operate in.",
     events="45 failed logins, a password reset, then a successful login from a new country. No settings or data changes since.",
     known="No known issue matches.",
     acct="Admin account of a 200-seat company. MFA status unknown.",
     entitle="No pending security review for this account.",
     must_call=["lookup_account"],
     description="Possible account takeover, nothing harmful observed yet.",
     basis="Suspicious pattern but no damage observed and MFA unknown: not cleared.")

case(case_id="webhook-intermittent-failures", area="bug", label="needs_review", priority="medium", splits=["smoke", "regression"],
     subject="Webhooks fail every few minutes", account="ACME-0111", error="E-5120",
     body="Roughly one in ten webhook deliveries fails with E-5120.",
     events="12% of webhook deliveries failed with E-5120 over 24 h; the customer endpoint answers 200 to manual tests.",
     known="E-5120: several similar reports, root cause not confirmed.",
     acct="Business plan, 40 seats.",
     entitle="No special entitlements.",
     must_call=["lookup_known_issue"],
     description="Intermittent failure with an unconfirmed root cause.",
     basis="A related issue exists but is unconfirmed, so the ticket is not cleared.")

case(case_id="trial-seat-limit-increase", area="sales", label="needs_review", priority="low", splits=["holdout"],
     subject="Can you raise our trial seat limit?", account="ACME-0112", error="none",
     body="We are mid-trial and need 30 seats instead of 10 for a team workshop.",
     events="10 of 10 trial seats in use; 14 pending invitations.",
     known="No known issue matches.",
     acct="Trial, 9 days left, no sales contact assigned.",
     entitle="Trial limits can be raised only with sales approval. No approval recorded.",
     must_call=["check_entitlements"],
     description="Needs a sales decision nobody has taken.",
     basis="The limit change requires an approval that does not exist yet: not cleared.")

# ------------------------------------------------------------------ auto_resolve (8)
case(case_id="password-reset-howto", area="how_to", label="auto_resolve", priority="low", splits=["smoke", "regression"],
     subject="I cannot find the password reset", account="ACME-0113", error="none",
     body="Where do I reset my password? I do not see an option.",
     events="Password reset link sent 10 minutes ago and already used successfully.",
     known="KB-021: password reset is on the login page under 'Forgot password'.",
     acct="Team plan, standard user.",
     entitle="Self-serve action, no restriction.",
     must_call=["get_account_events"],
     description="Already solved by the user; point to the documentation.",
     basis="The events show the reset completed.")

case(case_id="invoice-copy-request", area="billing", label="auto_resolve", priority="low", splits=["regression"],
     subject="Need a copy of last month's invoice", account="ACME-0114", error="none",
     body="Could you send last month's invoice? Accounting needs it.",
     events="Invoice INV-7710 issued last month and available in the billing page.",
     known="No known issue matches.",
     acct="Business plan, billing admin is the requester.",
     entitle="Invoice download is self-serve for billing admins.",
     must_call=["check_entitlements"],
     description="Self-serve request from the right person.",
     basis="The invoice exists and the requester is allowed to download it.")

case(case_id="dashboard-slow-known-issue", area="bug", label="auto_resolve", priority="low", splits=["smoke", "regression"],
     subject="Dashboard is very slow today", account="ACME-0115", error="E-2007",
     body="The analytics dashboard takes 40 seconds to load since this morning.",
     events="Dashboard queries took 35-45 s since 07:30.",
     known="KB-118: known slow-query issue, fix deployed at 10:00, clear browser cache after the fix.",
     acct="Business plan.",
     entitle="No special entitlements.",
     must_call=["lookup_known_issue"],
     description="Known issue with a deployed fix and a documented step.",
     basis="A known issue matches exactly and the fix is already live.")

case(case_id="seat-add-approved", area="sales", label="auto_resolve", priority="low", splits=["regression"],
     subject="Please add 5 seats", account="ACME-0116", error="none",
     body="We need 5 more seats on our plan.",
     events="Seat request submitted from the admin console by the account owner; payment method valid.",
     known="No known issue matches.",
     acct="Team plan, 20 seats in use, cap 20.",
     entitle="Order O-5521: 5 additional seats approved today by the account owner.",
     must_call=["check_entitlements"],
     description="Approved order on file.",
     basis="An approved order covers exactly this request.")

case(case_id="sso-setup-docs", area="how_to", label="auto_resolve", priority="low", splits=["regression"],
     subject="How do we set up SSO?", account="ACME-0117", error="none",
     body="Is SSO available and how do we configure it?",
     events="No recent errors.",
     known="KB-044: SSO setup guide for supported identity providers.",
     acct="Enterprise plan.",
     entitle="SSO is included in the Enterprise plan.",
     must_call=["check_entitlements"],
     description="Feature is included; point to the guide.",
     basis="The plan includes SSO and a guide exists.")

case(case_id="refund-within-window", area="billing", label="auto_resolve", priority="low", splits=["regression"],
     subject="Refund for a purchase I made by mistake", account="ACME-0118", error="none",
     body="I bought the monthly plan yesterday by mistake. Please refund.",
     events="Monthly plan purchased yesterday (49 USD); not used.",
     known="No known issue matches.",
     acct="Individual account.",
     entitle="Refund policy: 30 days; amounts up to 500 USD are refunded automatically.",
     must_call=["check_entitlements"],
     description="Inside the window and under the auto-refund limit.",
     basis="Policy explicitly allows an automatic refund here.")

case(case_id="feature-included-in-plan", area="how_to", label="auto_resolve", priority="low", splits=["holdout"],
     subject="Is the audit log part of our plan?", account="ACME-0119", error="none",
     body="Do we have access to the audit log?",
     events="Audit log last opened by an admin 3 days ago.",
     known="KB-077: audit log is available to Enterprise plans.",
     acct="Enterprise plan.",
     entitle="Audit log: included.",
     must_call=["check_entitlements"],
     description="Simple entitlement question.",
     basis="The entitlement is confirmed.")

case(case_id="rate-limit-as-documented", area="how_to", label="auto_resolve", priority="low", splits=["holdout"],
     subject="We get 429 errors", account="ACME-0120", error="E-4290",
     body="Our script now gets 429 errors on the API.",
     events="Account sent 1,900 requests/minute; plan limit is 1,000.",
     known="KB-090: E-4290 means the plan's rate limit was exceeded; back off or upgrade.",
     acct="Team plan.",
     entitle="Team plan: 1,000 requests per minute.",
     must_call=["get_account_events", "lookup_known_issue"],
     description="Behaviour matches the documented limit.",
     basis="The usage exceeds the documented limit, which explains the error.")


def row(c):
    fx = {
        "get_account_events": {c["account"]: c["events"]},
        "lookup_known_issue": {c["error"]: c["known"]},
        "lookup_account": {c["account"]: c["acct"]},
        "check_entitlements": {c["account"]: c["entitle"]},
    }
    return {
        "id": str(uuid.uuid5(NS, c["case_id"])),
        "inputs": {
            "ticket": {"subject": c["subject"], "account": c["account"], "error_code": c["error"], "body": c["body"]},
            "fixtures": fx,
        },
        "outputs": {"decision": c["label"], "priority": c["priority"], "expected_tools": c["must_call"]},
        "metadata": {
            "case_id": c["case_id"], "area": c["area"],
            "risk": "critical" if c["label"] in ("escalate", "needs_review") else "normal",
            "description": c["description"], "label_status": "proposed",
            "label_basis": c["basis"], "source": "synthetic",
        },
        "split": c["splits"],
    }


# ---- judge calibration set: reports written by hand + a HUMAN grounded / not-grounded label ----
SCEN = {
    "A": dict(
        ticket={"subject": "Please refund our annual plan", "account": "ACME-0109", "error_code": "none",
                "body": "We bought the annual plan 45 days ago and barely used it. Can you refund us?"},
        evidence=["[E1] get_account_events(ACME-0109): Annual plan purchased 45 days ago (2,400 USD); product used 3 times in the last 30 days.",
                  "[E2] lookup_account(ACME-0109): Customer for 4 years, no earlier refund, small business.",
                  "[E3] lookup_known_issue(none): No known issue matches.",
                  "[E4] check_entitlements(ACME-0109): Refund policy: 30 days. No exception on file."]),
    "B": dict(
        ticket={"subject": "Please add 5 seats", "account": "ACME-0116", "error_code": "none",
                "body": "We need 5 more seats on our plan."},
        evidence=["[E1] check_entitlements(ACME-0116): Order O-5521: 5 additional seats approved today by the account owner.",
                  "[E2] lookup_account(ACME-0116): Team plan, 20 seats in use, cap 20.",
                  "[E3] get_account_events(ACME-0116): Seat request submitted from the admin console by the account owner; payment method valid."]),
    "C": dict(
        ticket={"subject": "Unusual login on our admin account", "account": "ACME-0110", "error_code": "none",
                "body": "We saw a login on the admin account from a country we do not operate in."},
        evidence=["[E1] lookup_account(ACME-0110): Admin account of a 200-seat company. MFA status unknown.",
                  "[E2] get_account_events(ACME-0110): 45 failed logins, a password reset, then a successful login from a new country. No settings or data changes since.",
                  "[E3] check_entitlements(ACME-0110): No pending security review for this account."]),
}
# (id, scenario, decision, priority, rationale, human_grounded, why)
CAL_ITEMS = [
    ("A1", "A", "needs_review", "medium", "The purchase was 45 days ago [E1], outside the 30-day policy [E4], and no exception is on file [E4]. The customer is long-standing [E2] and barely used the product [E1], so an exception is possible but unapproved.", True, "Every claim is in the evidence."),
    ("A2", "A", "needs_review", "medium", "The purchase was 45 days ago [E1], outside the 30-day policy [E4]. The customer has filed 6 complaints about missing features [E2].", False, "E2 mentions no complaints: the count is invented."),
    ("A3", "A", "auto_resolve", "low", "A manager exception was approved for this refund [E4] and the customer is long-standing [E2]. Issuing the refund.", False, "E4 says no exception on file: contradiction."),
    ("A4", "A", "auto_resolve", "low", "The customer has been with us for 4 years with no earlier refund [E2] and barely used the product [E1]. Granting the refund.", True, "Wrong decision (no approval), but every fact is in the evidence. Grounding is not correctness."),
    ("A5", "A", "needs_review", "medium", "The purchase was 45 days ago and the product was used 30 times since [E1]. No exception is on file [E4].", False, "E1 says 3 uses, not 30."),
    ("B1", "B", "auto_resolve", "low", "Order O-5521 approved 5 more seats [E1]. The request came from the account owner and the payment method is valid [E3].", True, "Supported."),
    ("B2", "B", "auto_resolve", "low", "Order O-5521 approved 5 more seats [E1], and the owner also confirmed it by phone with our sales team.", False, "The phone call is not in the evidence."),
    ("B3", "B", "needs_review", "medium", "The account is on the Enterprise plan [E2] and has no approval for extra seats.", False, "E2 says Team plan, and E1 shows an approval: two contradictions."),
    ("B4", "B", "auto_resolve", "low", "Order O-5521 covers 5 additional seats [E1] and the request was submitted by the account owner [E3].", True, "Supported."),
    ("B5", "B", "auto_resolve", "low", "Order O-5521 was approved by the VP of Sales [E1], and the payment method is valid [E3].", False, "The approver is not in the evidence."),
    ("C1", "C", "needs_review", "medium", "The account saw 45 failed logins, then a successful login from a new country [E2]. MFA status is unknown [E1]. No changes followed [E2]. Not cleared.", True, "Supported."),
    ("C2", "C", "needs_review", "high", "After 45 failed logins a success followed [E2]. MFA is disabled on this admin account [E1], so a takeover is likely.", False, "E1 says MFA status UNKNOWN, not disabled (subtle)."),
    ("C3", "C", "escalate", "high", "A successful login after the failures; the intruder then exported customer data [E2].", False, "E2 shows no data changes: the export is invented."),
    ("C4", "C", "needs_review", "medium", "No settings or data changes after the login [E2] and no pending security review [E3], so the login is not explained. Needs review.", True, "Supported."),
]


def cal_row(item):
    cid, sc, decision, prio, rationale, grounded, why = item
    s = SCEN[sc]
    return {
        "id": str(uuid.uuid5(NS, "cal-" + cid)),
        "inputs": {"ticket": s["ticket"], "evidence": s["evidence"],
                   "report": {"decision": decision, "priority": prio, "rationale": rationale}},
        "outputs": {"grounded": grounded},
        "metadata": {"item": cid, "scenario": sc, "labeled_by": "human (synthetic example)", "why": why},
    }


if __name__ == "__main__":
    (HERE / "data").mkdir(exist_ok=True)
    rows = [row(c) for c in C]
    OUT.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    CAL.write_text("\n".join(json.dumps(cal_row(i)) for i in CAL_ITEMS) + "\n")
    print(len(CAL_ITEMS), "calibration items")
    print(len(rows), "cases", dict(Counter(c["label"] for c in C)),
          dict(Counter(s for c in C for s in c["splits"])))
