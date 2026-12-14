# Tools — AXIS Sales MCP

15 shipped tools (v1.1). Every response carries
`requires_human_review: true`. Communication tools are draft-only or
advisory and **never send anything**; sending stays with the human in
their own inbox tools.

## §A Shipped in this server (`mcp_server.py`, stdio)

| Tool | Inputs | Returns (key fields) | Guardrail |
|:-----|:-------|:---------------------|:----------|
| `sales_department_info` | — | head, specialists[], scope, data_root, control_rule | Descriptive only |
| `sales_pipeline_summary` | — | counts/value by stage & owner, weighted pipeline, open vs closed; honest zeros on empty pipeline | Read-only |
| `sales_deal_health` | `deal_id: str` | deal, idle_days, weighted_usd, flags (`no_next_step`, `stale`, `no_amount`) | Read-only |
| `sales_stale_deals` | `days: int = 14` (1–365) | open deals untouched longer than N days, stalest first | Read-only |
| `sales_forecast` | `month: str = ""` (YYYY-MM) | weighted open + won vs `targets.json` monthly target (`coverage: null` when target is 0) | Read-only arithmetic, no invented deals |
| `sales_log_activity` | `deal_id: str`, `kind: str`, `note: str` (≤500 chars) | appended record in `activities.jsonl` (kinds: note/call/email/meeting/proposal) | Append-only; logging `email` records a human send, this server sends nothing |
| `sales_pre_send_check` | `deal_id: str`, `subject: str = ""`, `body: str = ""` | checks[] + issues/warnings; `send: false` | Advisory gate: verified email, DNC match, merge tags, banned phrases, link count, lengths, opt-out wording |
| `sales_signals` | — | schema-v2 signal catalog with validation report | Read-only; invalid rows reported, never dropped silently |
| `sales_import_deals` *(v1.1)* | `deals: list[dict]` | merged into `pipeline.json` by id; `errors[]`, `suppressed` count | DNC addresses skipped, never stored |
| `sales_followup_debt` *(v1.1)* | `days: int = 14` | debt items (no next step / stale / deadline ≤7d) sorted by value + `total_value_at_risk` | Detection only |
| `sales_lead_memory` *(v1.1)* | `deal_id: str`, `mode: "read"\|"append"`, `note: str = ""` | per-lead `leads/<slug>.md`: read returns content+sha256; append returns path+sha256+bytes | Append-only, traversal-safe slugs |
| `sales_draft_followup` *(v1.1)* | `deal_id: str`, `tone: "professional"\|"brief"\|"friendly"` | draft stored under `drafts/`, `status: awaiting_owner_approval`, `sent: false` | Draft only — never sent |
| `sales_reply_triage` *(v1.1)* | `request_text: str` | intent (`unsubscribe`/`objection`/`pricing_question`/`interested`/`info_request`/`other`/`empty`), `prompt_injection_flag`, advisory next action | Advisory classification, not a decision |
| `sales_translate_value` *(v1.1)* | `brief_text: str` | extracted audience/benefit/feature phrases + `missing_elements`; draft assembled only from extracted text | Extractive, no LLM, invents nothing |
| `sales_objection_prep` *(v1.1)* | `objection_text: str`, `deal_id: str = ""` | category (`price`/`timing`/`competitor`/`trust`/`contract_legal`/`other`), risk level, playbook points, `legal_flag`, escalation | Advisory; legal objections escalate to attorney/Owner |

## §B Origin monorepo tools (not shipped here)

The Sales department in AXIS Framework also runs scheduled loops
(daily scans, briefings) from the host application. Those live in the
monorepo (`loop_runner/`), not in this standalone server — this repo
ships the callable tools only.

## §C Proposed (not yet implemented — labelled honestly)

| Tool (working name) | Purpose |
|:---------------------|:--------|
| `sales_deadline_calculator` | Compute notice/renewal windows from deal dates and surface them before they bite |
| `sales_lead_score` | Transparent weighted scoring from the fields already in the deal record (no black-box model) |

## §D Honest limitations

- `sales_pipeline_summary`/`sales_forecast` are only as real as
  `pipeline.json` — an empty pipeline honestly reports zeros.
- `sales_translate_value` is extractive templating, not copywriting:
  if the brief contains no audience or benefit phrase, it says so.
- `sales_reply_triage` and `sales_objection_prep` are keyword/rule-based
  advisory checks with false positives and negatives; a human decides.
- Lead scoring weights, enrichment data, and industry playbook libraries
  are **not** in this MIT repo — they are the planned commercial layer
  (see `ROADMAP.md`).
