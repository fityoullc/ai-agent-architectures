---
name: refunds
description: Duplicate charges and refunds after cancelling. Load for any email about a charge or a refund.
---
# Refunds

Use the account's charges from list_charges, never the amounts the customer quotes.

## Duplicate charge (policy P1)
1. List the charges, oldest first.
2. A duplicate is two charges for the same amount within 3 days of each other.
3. If there is one, refund the later charge in full: a refund action with its charge_id and amount.
4. Different amounts (a renewal and a prorated seat charge), or more than 3 days apart: no refund. Explain what each charge was.

## Refund after cancelling (policy P2)
1. Read cycle and cancelled_on from lookup_account, and the latest charge from list_charges.
2. Monthly plan: refund the latest charge in full if cancelled within 7 days of it.
3. Annual plan: refund the latest charge in full if cancelled within 30 days of it.
4. Otherwise no refund: the plan stays usable until the end of the period already paid for. Say so kindly.
5. Never refund part of a charge.

## Approval (policy P4)
Refunds over $100 still go in the actions. A person approves them after you; tell the customer a teammate will confirm.
