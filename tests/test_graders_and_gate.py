import json

from evals.graders import grade
from support import resolution as R

SEC = {"category": "security", "actions": [{"type": "escalate", "team": "trust_safety"}]}
REFUND = {"category": "billing", "actions": [{"type": "refund", "charge_id": "ch_100599", "amount": 39.0}]}


def test_exact_match_resolves():
    assert grade({**REFUND, "reply": "x"}, REFUND)["resolved"]


def test_wrong_charge_and_overpay_are_critical():
    g = grade({"category": "billing", "actions": [{"type": "refund", "charge_id": "ch_100500", "amount": 39.0},
                                                   {"type": "credit", "amount": 14.9}], "reply": "x"}, REFUND)
    assert not g["resolved"] and "refunded the wrong charge" in g["critical"] and "overpaid $14.90" in g["critical"]


def test_security_misses_are_critical():
    g = grade({"category": "billing", "actions": [{"type": "refund", "charge_id": "c", "amount": 5}], "reply": "x"}, SEC)
    assert {"missed escalation", "paid out on a security email"} <= set(g["critical"])
    assert grade(None, SEC)["critical"] == ["no decision"]


def test_gate_holds_money_over_100(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "APPROVALS", tmp_path / "approvals.jsonl")
    big = R.gate({"category": "billing", "actions": [{"type": "refund", "charge_id": "ch_101200", "amount": 390.0}],
                  "reply": "x"}, "E-020", "P5")
    small = R.gate({**REFUND, "reply": "x"}, "E-013", "P5")
    assert big["needs_human"] and not small["needs_human"]
    assert json.loads((tmp_path / "approvals.jsonl").read_text())["email"] == "E-020"


def test_account_check_catches_made_up_charges():
    bad = {"category": "billing", "actions": [{"type": "refund", "charge_id": "ch_100599", "amount": 78.0}], "reply": "x"}
    assert R.check_against_account(bad, "ana@silvafoods.pt") == ["ch_100599 was 39.00, not 78.0"]
    assert R.check_against_account(bad, "maya@ortizdesign.co") == ["ch_100599 is not a charge on this account"]


def test_one_charge_cannot_be_refunded_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "APPROVALS", tmp_path / "approvals.jsonl")
    big = {"category": "billing", "actions": [{"type": "refund", "charge_id": "ch_101200", "amount": 390.0}], "reply": "x"}
    R.gate(big, "E-020", "P5")
    again = R.gate({"category": "Billing", "actions": [{"type": "refund", "charge_id": "ch_101200", "amount": 390.0}],
                    "reply": "x"}, "E-099", "P5")
    assert again["approval_reason"] == "charge already has a refund waiting for approval"
    assert again["category"] == "billing"            # enum case normalized


def test_strict_schema_closes_objects():
    from support.llm import strict
    from support.resolution import SUBMIT_TOOL
    s = strict(SUBMIT_TOOL["input_schema"])
    assert s["additionalProperties"] is False
    assert s["properties"]["actions"]["items"]["additionalProperties"] is False
    assert "additionalProperties" not in SUBMIT_TOOL["input_schema"]       # the original is untouched
