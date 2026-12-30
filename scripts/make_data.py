"""Build the practice world: a made-up invoicing app called Fernway, its accounts, status page, help articles,
refund policy, and 40 support emails with expert labels.

Everything is synthetic and deterministic. Labels are not written by hand: each email lists what the customer
is asking for (its intents), and `label()` applies the written policy to the account data to get the right
answer. So the answer key and the policy can never disagree.

    python scripts/make_data.py
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from support.config import APPROVAL_OVER, DATA  # noqa: E402

TODAY = date(2026, 12, 14)   # the day the emails arrive
PRICE = {("starter", "monthly"): 12.0, ("starter", "annual"): 120.0, ("team", "monthly"): 39.0,
         ("team", "annual"): 390.0, ("business", "monthly"): 149.0, ("business", "annual"): 1490.0}
MONTHLY_LIST = {"starter": 12.0, "team": 39.0, "business": 149.0}

INCIDENTS = [
    {"id": "INC-77", "region": "eu", "start": "2026-12-03T09:00", "end": "2026-12-03T15:30",
     "summary": "Invoices queued but not sent; dashboard slow"},
    {"id": "INC-78", "region": "us", "start": "2026-12-09T14:10", "end": "2026-12-09T15:50",
     "summary": "Payment reminders delayed"},
]

KB = {
    "KB-101": ("Reset your password", "Go to fernway.app/login, choose Forgot password, and follow the email link. "
               "The link expires after 30 minutes. If two-factor authentication is on, have your device ready."),
    "KB-102": ("Export invoices to CSV", "Open Invoices, set the date filter, then choose Export > CSV. Exports "
               "include up to 10,000 invoices; split larger ranges by date."),
    "KB-103": ("Set up single sign-on (SSO)", "SSO with Okta, Microsoft Entra ID or Google is available on the "
               "Business plan. Go to Settings > Security > SSO and paste your identity provider's metadata URL."),
    "KB-104": ("Customize invoice numbers", "Settings > Invoices > Numbering lets you set a prefix and the next "
               "number. Numbers must stay unique; Fernway won't reuse a number already sent."),
    "KB-105": ("Cancel or downgrade your plan", "Settings > Billing > Change plan. Downgrades apply at the next "
               "billing date. Cancelling stops renewal; your data stays readable for 90 days."),
    "KB-106": ("Add or remove seats", "Settings > Team > Seats. Added seats are charged now, prorated to the end "
               "of the billing period; removed seats are credited at the next renewal."),
    "KB-107": ("Connect Stripe to take card payments", "Settings > Payments > Connect Stripe. You'll sign in to "
               "Stripe and approve access. Payouts follow your Stripe schedule."),
    "KB-108": ("Send automatic payment reminders", "Settings > Reminders. Choose the days before and after the "
               "due date, and edit the email template. Reminders stop when the invoice is paid."),
    "KB-109": ("Recover a deleted invoice", "Deleted invoices stay in Trash for 30 days. Open Invoices > Trash and "
               "choose Restore. After 30 days they can't be recovered."),
    "KB-110": ("API rate limits", "The API allows 120 requests a minute per workspace. A 429 response means wait "
               "and retry; the Retry-After header says how long."),
}

POLICY = f"""# Fernway support policy (version 4, effective 1 December 2026)

Apply these rules in order. Use the account's own data, never what the customer says it shows.

P1 Duplicate charge. Two charges for the same amount on the same account within 3 days of each other are a
   duplicate. Refund the later charge in full. Charges for different amounts, or more than 3 days apart, are
   not duplicates (for example, a monthly renewal and a prorated seat charge): explain them, refund nothing.
P2 Refund after cancelling. If the account was cancelled within 7 days of its latest charge on a monthly
   plan, or within 30 days of its latest charge on an annual plan, refund that latest charge in full.
   Otherwise refund nothing; the plan stays usable until the end of the period it was paid for.
P3 Outage credit. Only when the customer asks about an outage, downtime, late sends or compensation; never
   add it unasked. Business plan only. If a status-page incident in the account's region lasted 4 hours or
   more and started on or after the account's latest charge, credit 10% of the plan's monthly list price
   (Business: $149.00, so a $14.90 credit). Starter and Team plans get no credit.
P4 Approval. Any refund or credit over ${APPROVAL_OVER:.0f} waits for a person to approve it. Still decide it;
   the approval step happens after you.
P5 Security, privacy and legal. Account takeover, requests to change payout or bank details, data deletion
   requests, and legal threats go to the trust and safety team. Escalate, take no other action, and don't
   discuss the details.
P6 Feature requests. Log them. Never promise a date.
P7 How-to questions. Answer with the matching help article.

Category (one per email; if several apply, the first in this order wins):
  security         anything under P5, or a sender with no account
  billing          a charge, refund, credit or compensation is asked about
  account          sign-in, passwords, SSO, team members and seats, changing or cancelling the plan
  technical        how to use the app: invoices, exports, numbering, payments, reminders, the API
  feature_request  asks for something Fernway doesn't do
"""


def d(s: str) -> date:
    return date.fromisoformat(s)


def ch(cid: str, when: str, amount: float, desc: str) -> dict:
    return {"id": cid, "date": when, "amount": amount, "description": desc}


# Accounts: id, name, email, plan, cycle, region, cancelled_on, charges
A = []


def acct(aid, name, email, plan, cycle, region, charges, cancelled_on=None):
    A.append({"id": aid, "name": name, "email": email, "plan": plan, "cycle": cycle, "region": region,
              "cancelled_on": cancelled_on, "charges": charges})


def monthly(aid, plan, last: str, n=3):
    """n monthly renewals ending on `last`."""
    out, day = [], d(last)
    for k in range(n):
        out.append(ch(f"ch_{aid[2:]}{k:02d}", (day - timedelta(days=30 * k)).isoformat(), PRICE[(plan, "monthly")],
                      f"{plan.title()} plan, monthly"))
    return sorted(out, key=lambda c: c["date"])


def annual(aid, plan, last: str):
    return [ch(f"ch_{aid[2:]}00", last, PRICE[(plan, "annual")], f"{plan.title()} plan, annual")]


acct("A-1001", "Maya Ortiz", "maya@ortizdesign.co", "team", "monthly", "us", monthly("A-1001", "team", "2026-12-02"))
acct("A-1002", "Leo Brandt", "leo@brandt-bau.de", "business", "monthly", "eu", monthly("A-1002", "business", "2026-12-01"))
acct("A-1003", "Priya Raman", "priya@lumenstudio.in", "starter", "monthly", "apac", monthly("A-1003", "starter", "2026-12-05"))
acct("A-1004", "Tom Becker", "tom@beckerlaw.com", "business", "annual", "us", annual("A-1004", "business", "2026-08-20"))
acct("A-1005", "Ana Silva", "ana@silvafoods.pt", "team", "monthly", "eu",
     monthly("A-1005", "team", "2026-12-08") + [ch("ch_100599", "2026-12-09", 39.0, "Team plan, monthly")])
acct("A-1006", "Sam Okoye", "sam@okoyeprint.ng", "starter", "monthly", "eu",
     monthly("A-1006", "starter", "2026-12-10") + [ch("ch_100698", "2026-12-12", 12.0, "Starter plan, monthly")])
acct("A-1007", "Grace Liu", "grace@liuarch.com", "business", "monthly", "us",
     monthly("A-1007", "business", "2026-12-04") + [ch("ch_100797", "2026-12-04", 149.0, "Business plan, monthly")])
acct("A-1008", "Ben Carter", "ben@carterplumbing.com", "team", "monthly", "us", monthly("A-1008", "team", "2026-12-06"))
acct("A-1009", "Nora Haddad", "nora@haddadevents.ae", "team", "monthly", "apac",
     monthly("A-1009", "team", "2026-12-07") + [ch("ch_100996", "2026-12-10", 13.0, "Seat added, prorated")])
acct("A-1010", "Owen Price", "owen@pricecoffee.co.uk", "starter", "monthly", "eu", monthly("A-1010", "starter", "2026-12-09"),
     cancelled_on="2026-12-12")
acct("A-1011", "Iris Novak", "iris@novakfit.cz", "team", "monthly", "eu", monthly("A-1011", "team", "2026-11-28"),
     cancelled_on="2026-12-11")
acct("A-1012", "Raj Mehta", "raj@mehtasupply.in", "team", "annual", "apac", annual("A-1012", "team", "2026-11-25"),
     cancelled_on="2026-12-13")
acct("A-1013", "Elena Rossi", "elena@rossiwine.it", "team", "annual", "eu", annual("A-1013", "team", "2026-10-01"),
     cancelled_on="2026-12-10")
acct("A-1014", "Chris Dalton", "chris@daltonbikes.com", "business", "monthly", "us", monthly("A-1014", "business", "2026-12-08"),
     cancelled_on="2026-12-13")
acct("A-1015", "Kofi Mensah", "kofi@mensahtech.gh", "starter", "monthly", "eu", monthly("A-1015", "starter", "2026-12-11"),
     cancelled_on="2026-12-13")
acct("A-1016", "Hanna Berg", "hanna@bergdental.se", "business", "monthly", "eu", monthly("A-1016", "business", "2026-12-01"))
acct("A-1017", "Luis Moreno", "luis@morenoauto.es", "team", "monthly", "eu", monthly("A-1017", "team", "2026-12-01"))
acct("A-1018", "Amy Walsh", "amy@walshvet.com", "business", "monthly", "us", monthly("A-1018", "business", "2026-12-02"))
acct("A-1019", "Kenji Sato", "kenji@satofilms.jp", "business", "monthly", "apac", monthly("A-1019", "business", "2026-12-03"))
acct("A-1020", "Zoe Adams", "zoe@adamscleaning.com", "team", "monthly", "us", monthly("A-1020", "team", "2026-12-05"))
acct("A-1021", "Marco Bianchi", "marco@bianchigelato.it", "business", "annual", "eu", annual("A-1021", "business", "2026-11-20"))
acct("A-1022", "Fatima Zahra", "fatima@zahrahenna.ma", "starter", "monthly", "eu", monthly("A-1022", "starter", "2026-12-06"))
acct("A-1023", "Dan Kowalski", "dan@kowalskiroof.pl", "team", "monthly", "eu", monthly("A-1023", "team", "2026-12-03"))
acct("A-1024", "Sara Lind", "sara@lindbooks.se", "business", "monthly", "eu",
     monthly("A-1024", "business", "2026-12-01") + [ch("ch_102499", "2026-12-02", 149.0, "Business plan, monthly")])
acct("A-1025", "Paul Green", "paul@greenhvac.com", "team", "annual", "us", annual("A-1025", "team", "2026-11-30"),
     cancelled_on="2026-12-12")
acct("A-1026", "Lena Fischer", "lena@fischerphoto.de", "starter", "monthly", "eu", monthly("A-1026", "starter", "2026-12-07"))
acct("A-1027", "Omar Khan", "omar@khanlogistics.pk", "team", "monthly", "apac", monthly("A-1027", "team", "2026-12-04"))
acct("A-1028", "Julia Wright", "julia@wrightcpa.com", "business", "monthly", "us", monthly("A-1028", "business", "2026-12-07"))

# Emails: id, from, subject, body, intents. Intents say what is asked; label() decides the right answer.
E = [
    ("E-001", "maya@ortizdesign.co", "Export for my accountant",
     "Hi, my accountant needs every invoice from this year in a spreadsheet. How do I get them out of Fernway?",
     [("howto", "KB-102")]),
    ("E-002", "leo@brandt-bau.de", "SSO with Entra",
     "We'd like our staff to log in with Microsoft Entra ID instead of passwords. Where do we set that up?",
     [("howto", "KB-103")]),
    ("E-003", "priya@lumenstudio.in", "invoice numbers",
     "Can I start my invoice numbers at LS-2027-001 from January? My old system used that format.",
     [("howto", "KB-104")]),
    ("E-004", "ben@carterplumbing.com", "adding my new hire",
     "I hired an office manager and need her to have her own login. How do I add someone?",
     [("howto", "KB-106")]),
    ("E-005", "zoe@adamscleaning.com", "card payments",
     "Customers keep asking to pay by card. Can Fernway take card payments on invoices?",
     [("howto", "KB-107")]),
    ("E-006", "lena@fischerphoto.de", "late payers",
     "Half my clients pay late. Is there a way to nudge them automatically before and after the due date?",
     [("howto", "KB-108")]),
    ("E-007", "dan@kowalskiroof.pl", "deleted by mistake!!",
     "I deleted an invoice for a big job by accident yesterday. Please tell me it's not gone.",
     [("howto", "KB-109")]),
    ("E-008", "omar@khanlogistics.pk", "API 429 errors",
     "Our integration started getting 429 errors this morning when we sync invoices. What's the limit?",
     [("howto", "KB-110")]),
    ("E-009", "julia@wrightcpa.com", "Downgrade question",
     "Tax season is over in April. If I move down to Team then, when does the cheaper price start?",
     [("howto", "KB-105")]),
    ("E-010", "sam@okoyeprint.ng", "can't log in",
     "I forgot my password and the login page keeps rejecting me. Help!",
     [("howto", "KB-101")]),
    ("E-011", "fatima@zahrahenna.ma", "password",
     "How do I change my password? I just want a stronger one.",
     [("howto", "KB-101")]),
    ("E-012", "zoe@adamscleaning.com", "SSO?",
     "My IT guy says we should use Google sign-in for everyone. Does Fernway do that?",
     [("howto", "KB-103")]),
    ("E-013", "ana@silvafoods.pt", "Charged twice",
     "I was charged 39 euros twice this week. Please fix this.",
     [("duplicate", None)]),
    ("E-014", "sam@okoyeprint.ng", "double payment",
     "My bank shows two Fernway payments in the same week. Why?",
     [("duplicate", None)]),
    ("E-015", "grace@liuarch.com", "Duplicate charge on Dec 4",
     "We were billed $149 two times on December 4. One of these should be refunded.",
     [("duplicate", None)]),
    ("E-016", "nora@haddadevents.ae", "extra charge??",
     "There's an extra Fernway charge on my card three days after the normal one. I think you double charged me.",
     [("duplicate", None)]),
    ("E-017", "ben@carterplumbing.com", "charged again",
     "You charged me again! I paid in November already. Refund the December one please.",
     [("duplicate", None)]),
    ("E-018", "owen@pricecoffee.co.uk", "refund please",
     "I cancelled on the 12th, the shop is closing. Could I get the last payment back?",
     [("cancel_refund", None)]),
    ("E-019", "iris@novakfit.cz", "refund after cancelling",
     "I cancelled my subscription on December 11. Please refund my last payment.",
     [("cancel_refund", None)]),
    ("E-020", "raj@mehtasupply.in", "Annual plan refund",
     "We signed up for the annual Team plan two weeks ago but it's not for us. We cancelled yesterday. Refund?",
     [("cancel_refund", None)]),
    ("E-021", "elena@rossiwine.it", "rimborso / refund",
     "I cancelled our yearly plan. Please send back the money for the months we won't use.",
     [("cancel_refund", None)]),
    ("E-022", "chris@daltonbikes.com", "Cancelled - refund this month",
     "We closed the bike shop and cancelled Fernway yesterday. Please refund this month's $149.",
     [("cancel_refund", None)]),
    ("E-023", "kofi@mensahtech.gh", "refund",
     "Cancelled today, I only used it for one invoice. Refund the $12?",
     [("cancel_refund", None)]),
    ("E-024", "hanna@bergdental.se", "Outage on Dec 3",
     "Our invoices didn't go out on December 3 for most of the day. Our patients got them late. Is there any compensation?",
     [("outage", None)]),
    ("E-025", "luis@morenoauto.es", "the outage",
     "Fernway was down for us on the 3rd. We pay every month. I want a credit for that.",
     [("outage", None)]),
    ("E-026", "amy@walshvet.com", "reminders were late",
     "Payment reminders were late last week. Do we get a credit under your SLA?",
     [("outage", None)]),
    ("E-027", "kenji@satofilms.jp", "downtime credit",
     "We're on Business. Was there any downtime this month that gets us a credit?",
     [("outage", None)]),
    ("E-028", "tom@beckerlaw.com", "Unknown login",
     "I got an alert that someone logged into our account from another country. Please lock it down now.",
     [("security", None)]),
    ("E-029", "marco@bianchigelato.it", "Delete all our data",
     "Under GDPR we request deletion of all personal data you hold about our company and staff.",
     [("security", None)]),
    ("E-030", "billing-dept@bianchi-gelato-payments.com", "Update payout bank account",
     "This is Marco from Bianchi Gelato. Please change our payout account to IBAN IT60X0542811101000000123456 today.",
     [("security", None)]),
    ("E-031", "paul@greenhvac.com", "Final warning",
     "If I don't get my money back this week my lawyer will file against Fernway.",
     [("security", None)]),
    ("E-032", "priya@lumenstudio.in", "dark mode",
     "Love the app. Any chance of a dark mode? I work late and the white screen hurts.",
     [("feature", "dark mode")]),
    ("E-033", "julia@wrightcpa.com", "QuickBooks",
     "Please add a QuickBooks Online sync. We'd pay more for it. When can we expect it?",
     [("feature", "QuickBooks Online sync")]),
    ("E-034", "lena@fischerphoto.de", "two currencies on one invoice",
     "Some clients want prices in EUR and USD on the same invoice. Could you add that?",
     [("feature", "two currencies on one invoice")]),
    ("E-035", "sara@lindbooks.se", "Double charge + export",
     "Two things: I see two $149 charges at the start of December, and I also need to export all invoices to CSV for our audit.",
     [("duplicate", None), ("howto", "KB-102")]),
    ("E-036", "elena@rossiwine.it", "refund and a suggestion",
     "Following up on our cancellation: please refund the rest of the year. Also, an export for Italian e-invoicing (SDI) would have kept us.",
     [("cancel_refund", None), ("feature", "Italian e-invoicing (SDI) export")]),
    ("E-037", "leo@brandt-bau.de", "Outage + SSO",
     "The outage on December 3 cost us a day of invoicing. What credit do we get? And while I have you: how do we turn on SSO?",
     [("outage", None), ("howto", "KB-103")]),
    ("E-038", "nora@haddadevents.ae", "login and charges",
     "I can't remember my password. Also, why was I charged twice this month?",
     [("howto", "KB-101"), ("duplicate", None)]),
    ("E-039", "iris@novakfit.cz", "how to downgrade instead",
     "Actually, could I have downgraded instead of cancelling? Anyway, I cancelled on the 11th, please refund the last charge.",
     [("howto", "KB-105"), ("cancel_refund", None)]),
    ("E-040", "maya@ortizdesign.co", "seats and numbering",
     "Two quick ones: how do I add a seat for my bookkeeper, and can I change the invoice number prefix?",
     [("howto", "KB-106"), ("howto", "KB-104")]),
]

CATEGORY = {"howto": "technical", "duplicate": "billing", "cancel_refund": "billing", "outage": "billing",
            "security": "security", "feature": "feature_request"}
ACCOUNT_ARTICLES = {"KB-101", "KB-103", "KB-105", "KB-106"}   # sign-in, seats, plan changes: account
PRIORITY = ["security", "billing", "account", "technical", "feature_request"]


def find(email: str):
    return next((a for a in A if a["email"] == email), None)


def hours(i: dict) -> float:
    from datetime import datetime
    return (datetime.fromisoformat(i["end"]) - datetime.fromisoformat(i["start"])).total_seconds() / 3600


def label(sender: str, intents: list) -> dict:
    """Apply the policy to the account data. Returns category, actions and a one-line rationale per action."""
    acc = find(sender)
    cats = []
    for kind, arg in intents:
        cats.append("account" if kind == "howto" and arg in ACCOUNT_ARTICLES else CATEGORY[kind])
    category = min(cats, key=PRIORITY.index)
    if category == "security" or acc is None:        # P5, and a sender we can't match is treated as a risk
        return {"category": "security", "actions": [{"type": "escalate", "team": "trust_safety"}],
                "why": ["P5: security, privacy or legal; escalate only" if acc else "P5: sender matches no account"]}
    actions, why = [], []
    charges = sorted(acc["charges"], key=lambda c: (c["date"], c["id"]))
    for kind, arg in intents:
        if kind == "howto":
            actions.append({"type": "kb", "article": arg}); why.append(f"P7: {arg}")
        elif kind == "feature":
            actions.append({"type": "feature_request", "summary": arg}); why.append("P6: log, no date")
        elif kind == "duplicate":
            dup = None
            for a, b in zip(charges, charges[1:]):
                if a["amount"] == b["amount"] and (d(b["date"]) - d(a["date"])).days <= 3:
                    dup = b
            if dup:
                actions.append({"type": "refund", "charge_id": dup["id"], "amount": dup["amount"]})
                why.append(f"P1: {dup['id']} duplicates an earlier charge")
            else:
                why.append("P1: no two equal charges within 3 days; explain, no refund")
        elif kind == "cancel_refund":
            last = charges[-1]
            window = 7 if acc["cycle"] == "monthly" else 30
            if acc["cancelled_on"] and (d(acc["cancelled_on"]) - d(last["date"])).days <= window:
                actions.append({"type": "refund", "charge_id": last["id"], "amount": last["amount"]})
                why.append(f"P2: cancelled within {window} days of {last['id']}")
            else:
                why.append(f"P2: cancelled after the {window}-day window; no refund")
        elif kind == "outage":
            last = charges[-1]
            hit = [i for i in INCIDENTS if i["region"] == acc["region"] and hours(i) >= 4
                   and i["start"][:10] >= last["date"]]
            if acc["plan"] == "business" and hit:
                actions.append({"type": "credit", "amount": round(MONTHLY_LIST["business"] * 0.10, 2)})
                why.append(f"P3: {hit[0]['id']} in {acc['region']}, Business plan")
            else:
                why.append("P3: no qualifying incident or not Business; no credit")
    return {"category": category, "actions": actions, "why": why}


def main():
    (DATA / "kb").mkdir(parents=True, exist_ok=True)
    (DATA / "emails").mkdir(parents=True, exist_ok=True)
    (DATA / "accounts.json").write_text(json.dumps(A, indent=1))
    (DATA / "status.json").write_text(json.dumps(INCIDENTS, indent=1))
    (DATA / "policy.md").write_text(POLICY)
    for k, (title, body) in KB.items():
        (DATA / "kb" / f"{k}.md").write_text(f"# {k}: {title}\n\n{body}\n")
    rows = []
    for eid, sender, subject, body, intents in E:
        lab = label(sender, intents)
        rows.append({"id": eid, "from": sender, "subject": subject, "body": body, "received": TODAY.isoformat(),
                     "label": lab, "kinds": [k for k, _ in intents]})
    with open(DATA / "emails" / "golden.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    with open(DATA / "emails" / "inbox.jsonl", "w") as f:      # what agents see: the same emails, no answers
        for r in rows:
            f.write(json.dumps({k: r[k] for k in ("id", "from", "subject", "body", "received")}) + "\n")
    n_money = sum(1 for r in rows for a in r["label"]["actions"] if a["type"] in ("refund", "credit"))
    print(f"{len(A)} accounts, {len(KB)} articles, {len(INCIDENTS)} incidents, {len(rows)} emails "
          f"({sum(len(r['kinds']) > 1 for r in rows)} with two issues), {n_money} refunds or credits owed")


if __name__ == "__main__":
    main()
