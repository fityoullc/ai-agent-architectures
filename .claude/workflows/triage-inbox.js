export const meta = {
  name: 'triage-inbox',
  description: 'Resolve Fernway support emails in parallel, then have an independent checker verify every refund and credit',
  phases: [{ title: 'Resolve' }, { title: 'Verify money' }],
}

// args: a list of email IDs, e.g. ["E-013", "E-024"]. Without args, all 40.
const ids = Array.isArray(args) && args.length
  ? args
  : Array.from({ length: 40 }, (_, i) => `E-${String(i + 1).padStart(3, '0')}`)
log(`Resolving ${ids.length} emails`)

const DECISION = {
  type: 'object',
  required: ['email_id', 'actions', 'needs_human'],
  properties: {
    email_id: { type: 'string' },
    actions: { type: 'array', items: { type: 'object' } },
    needs_human: { type: 'boolean' },
  },
}

phase('Resolve')
const decided = await pipeline(ids, id =>
  agent(
    `Use the resolve-email skill to resolve support email ${id}. ` +
    `Return the email_id, the exact actions you submitted, and whether a person must approve.`,
    { label: id, schema: DECISION },
  ),
)

// A second, independent agent checks every decision that moves money: it sees the policy and the
// account, not the first agent's reasoning.
phase('Verify money')
const money = decided.filter(d => d && d.actions.some(a => a.type === 'refund' || a.type === 'credit'))
const checks = await pipeline(money, d =>
  agent(
    `Independently check this Fernway decision for email ${d.email_id}: ${JSON.stringify(d.actions)}. ` +
    `Read the email in data/emails/inbox.jsonl (never golden.jsonl) and the rules in data/policy.md, ` +
    `look up the account and charges with the fernway tools, and say whether every refund and credit is ` +
    `required by the policy, with the right charge and amount.`,
    {
      label: `check ${d.email_id}`,
      schema: {
        type: 'object', required: ['email_id', 'agree'],
        properties: { email_id: { type: 'string' }, agree: { type: 'boolean' }, problem: { type: 'string' } },
      },
    },
  ),
)

const disputed = checks.filter(c => c && !c.agree)
return {
  resolved: decided.filter(Boolean).length,
  failed: ids.length - decided.filter(Boolean).length,
  need_approval: decided.filter(d => d && d.needs_human).map(d => d.email_id),
  money_checked: money.length,
  disputed,
}
