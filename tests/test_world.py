import json

from support import tools, world


def label(eid):
    return next(e for e in world.emails() if e["id"] == eid)["label"]


def test_forty_emails_and_policy_cases():
    assert len(world.emails()) == 40
    assert label("E-013")["actions"] == [{"type": "refund", "charge_id": "ch_100599", "amount": 39.0}]   # P1
    assert label("E-016")["actions"] == []          # seat charge, different amount: not a duplicate
    assert label("E-019")["actions"] == []          # monthly, cancelled 13 days after the charge
    assert label("E-020")["actions"][0]["amount"] == 390.0   # annual within 30 days
    assert label("E-024")["actions"] == [{"type": "credit", "amount": 14.9}]   # Business, EU, 6.5 h
    assert label("E-025")["actions"] == []          # Team plan: no credit
    assert label("E-030") == {"category": "security", "actions": [{"type": "escalate", "team": "trust_safety"}],
                              "why": ["P5: sender matches no account"]}


def test_tools_fail_with_a_next_step():
    text, err = tools.call("lookup_account", {"email": "nobody@example.com"})
    assert err and "unverified" in text
    text, err = tools.call("list_charges", {"account_id": "A-9999"})
    assert err and "lookup_account" in text
    text, err = tools.call("check_status", {"region": "mars"})
    assert err


def test_search_finds_the_right_article():
    ids = [a["id"] for a in json.loads(tools.call("search_kb", {"query": "export invoices csv"})[0])]
    assert ids[0] == "KB-102"
    assert world.check_status("eu")[0]["hours"] == 6.5


def test_categories_and_unasked_credit():
    assert label("E-004")["category"] == label("E-009")["category"] == "account"   # seats, plan changes
    assert label("E-001")["category"] == "technical"
    assert label("E-035")["actions"] == [{"type": "refund", "charge_id": "ch_102499", "amount": 149.0},
                                         {"type": "kb", "article": "KB-102"}]       # no credit: she didn't ask
    assert label("E-036")["actions"] == [{"type": "feature_request", "summary": "Italian e-invoicing (SDI) export"}]
