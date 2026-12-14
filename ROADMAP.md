# Roadmap — AXIS Sales MCP

> For reviewers and future contributors: where the project stands, what the
> specialist team looks like, and what gets built next (in order).

## Current state (v1.1)

15 tools shipped and tested: pipeline summary/health/forecast, signals,
activity logging, a deterministic pre-send gate with suppression lists,
real store-backed matters/deals (`pipeline.json`), follow-up debt
detection, per-lead memory (append-only, SHA-256), draft-only follow-ups
(`awaiting_owner_approval`, never sends), reply triage with
prompt-injection flags, extractive value translation, and objection
preparation with legal escalation flags. Every response carries
`requires_human_review: true`. Sending mail stays with the human in their
own inbox tools (e.g. Sellbird Dashboard approval) — by design.

## Specialist team (in AXIS Framework)

The server is the tool layer; the **Sales department** in AXIS Framework is
the team that wields it — head **Sales** plus three specialists, each with a
full SOUL charter (upgraded to the complete library editions in
`profiles/11-sales/sales/team/`):

| Specialist | Owns | Primary tools today |
|---|---|---|
| Deal Strategist | MEDDPICC qualification, competitive positioning, win plans | `sales_deal_health`, `sales_objection_prep` |
| Pipeline Analyst | Pipeline health, velocity, forecast accuracy, at-risk detection | `sales_pipeline_summary`, `sales_forecast`, `sales_followup_debt` |
| Outbound Strategist | ICP, buying signals, multi-channel sequences | `sales_signals`, `sales_pre_send_check`, `sales_draft_followup` |

### Next specialists to add (v1.2 queue, in order)

| Candidate | Adds | First tool candidate |
|---|---|---|
| Discovery Coach | Elite discovery: question design, current-state mapping, call structure | `sales_discovery_prep` |
| Proposal Strategist | RFP/opportunity → win narrative and proposal outline | extends `sales_translate_value` |
| Account Strategist | Post-sale expansion: stakeholder maps, QBRs, net revenue retention | expansion signals inside `sales_followup_debt` |

### Deferred until there is real technical/POC demand

- **Sales Engineer** — technical discovery, demo engineering, POC scoping.
  Activates when AXIS sells technical products that need hands-on demos.
- **Sales Coach** — rep development, pipeline-review facilitation, call
  coaching. Activates when the team (human or agent) is large enough to coach.

## Skills vs plugins vs MCP (how capabilities are added)

- **Skills** (knowledge playbooks loaded on demand) — the right home for
  specialist methodologies: discovery questions, objection frames, proposal
  structure. Cheap, no install, versioned in git.
- **MCP tools** (this server) — deterministic functions with typed I/O and
  guardrails. Anything that must *run* and *return verifiable output*
  becomes a tool here.
- **Plugins** (host-level hooks) — only when behavior must happen inside
  the host at runtime (e.g. auto-start checks on session events). Deliberately
  avoided for now: MCP + skills cover the roadmap without host coupling.

Rule of thumb: *knowledge → skill, function → MCP tool, host behavior → plugin.*

## Later (v2 themes)

- Deadline calculator from deal dates (proposed, not yet implemented).
- Hosted/managed deployment and automation templates as commercial packs
  (the MIT server stays open; scoring models, enrichment data, and industry
  playbook libraries are the proprietary layer — see License note in README).
- Additional jurisdictions deepen the Legal-side pattern first; Sales
  playbooks follow per market.
