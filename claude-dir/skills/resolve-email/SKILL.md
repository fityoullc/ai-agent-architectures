---
name: resolve-email
description: Resolve one Fernway support email under the written policy and record the decision. Use when asked to handle, resolve or answer a support email by ID (E-001 to E-040).
---
# Resolve a Fernway support email

The email to resolve: $ARGUMENTS

1. Find it in data/emails/inbox.jsonl by its ID. Never open golden.jsonl: it holds the answer key.
2. Security first (policy P5). Account takeover, payout or bank-detail changes, data deletion or a legal threat: the only action is escalate to trust_safety. Go to step 5.
3. Act only on what the customer asks. Delegate:
   - billing questions to the billing-specialist subagent, with the email ID, the sender and the question;
   - how-to and sign-in questions to the help-specialist subagent.
   Independent questions can go to both at once.
4. Feature requests you handle yourself: one feature_request action each, no dates promised (P6).
5. Call mcp__fernway__submit_resolution once with email_id, sender, category, every action, and a short reply.
   Category: use the definitions at the end of data/policy.md.
   If it comes back "Not recorded", fix what it names and submit again.
6. Report in one line: the email ID, the actions, and whether a person must approve.
