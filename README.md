# Sales MCP — Standalone

[![License: MIT](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-blue?style=flat-square)](pyproject.toml)
[![MCP](https://img.shields.io/badge/MCP-stdio-orange?style=flat-square)](#mcp-client-config)
[![Tools](https://img.shields.io/badge/tools-15-%23FF6B35?style=flat-square)](#tools)

A standalone MCP server that answers pipeline questions from local files —
deal health, stale deals, forecast, follow-up debt, pre-send checks, reply
triage and objection prep — over stdio, with no LLM and no network calls.
It reads (and appends to) a small JSON data contract you own, drafts
follow-ups for a human to approve, and **sends nothing anywhere**.

**Author:** Amnat Chaisirum · X: [@AChaisirum](https://x.com/AChaisirum)

> **Safety boundary:** This tool never sends email or messages, never touches
> an external CRM, and never approves pricing or contracts. Drafts are stored
> as `awaiting_owner_approval` with a `sha256`, and every v1.1 result carries
> `requires_human_review: true`. A human decides every send.

## Contents

- [Demo](#demo)
- [What is this](#what-is-this)
- [Install and run](#install-and-run)
- [MCP client config](#mcp-client-config)
- [Data contract](#data-contract)
- [Tools](#tools)
- [Safety boundary](#safety-boundary)
- [Project structure](#project-structure)
- [Part of AXIS Framework](#part-of-axis-framework)
- [Provenance](#provenance)
- [License](#license)

## Demo

Demo: planned — no demo video exists yet for this server.

## What is this

Sales MCP is the Sales department MCP from SoloCorp OS (original:
`axis_mcp/departments/sales_mcp.py`) extracted into a standalone repo for use
with any MCP client (Claude Desktop, OpenCode, other agent frameworks) over
**stdio transport**.

- 15 tools, deterministic (no LLM, no network, no API keys held)
- Pipeline numbers come only from your files — a missing file is reported as
  `missing_data`, never guessed
- Follow-up drafts and per-lead memory are written locally with a `sha256`,
  so they can be verified after the fact
- Permission scope: writes only inside the workspace data dir (slug +
  traversal guards on every file path it builds)

## Install and run

```bash
pip install .
export SALES_MCP_WORKSPACE=./sales
python3 mcp_server.py    # waits for an MCP client over stdio (do not type into this terminal)
```

First, seed an empty workspace from the templates (the server also creates
`pipeline.json` on first import, and `activities.jsonl` / `leads/` / `drafts/`
on first use):

```bash
mkdir -p sales && cp data/*.json sales/
```

Alternative — run through a clean venv:

```bash
python3 -m venv .venv && .venv/bin/pip install . && .venv/bin/axis-sales-mcp
```

## MCP client config

Let an AI agent call it:

```json
{
  "mcpServers": {
    "sales": {
      "command": "python3",
      "args": ["/absolute/path/to/axis-sales-mcp/mcp_server.py"],
      "env": {
        "SALES_MCP_WORKSPACE": "/absolute/path/to/axis-sales-mcp/sales"
      }
    }
  }
}
```

Workspace resolution: `SALES_MCP_WORKSPACE` → `SOLOCORP_WORKSPACE` → `./sales`
(relative to the folder the server runs from). The workspace is the **data
dir itself**: it holds `pipeline.json`, `targets.json`, `signals.json`,
optionally `suppressions.json`, plus runtime `activities.jsonl`, `leads/`,
and `drafts/`.

## Data contract

| File | Tracked template | Purpose |
|:-----|:--:|:--------|
| `pipeline.json` | `data/pipeline.json` | deals: `deal_id`, `account`, `stage`, `amount_usd`, `owner`, `next_step`, `email_status`, `email`, `updated_at` (optional raw extras such as `title`, `company`, `close_date` are preserved by import) |
| `targets.json` | `data/targets.json` | `monthly_target_usd` (0 until you set it; forecast coverage is then `null`) |
| `signals.json` | `data/signals.json` | signal catalog (schema v2) the Owner/CMO confirms; tools only read it |
| `suppressions.json` | `data/suppressions.json` | optional do-not-contact `emails` / `domains`; matched contacts are blocked and never imported |
| `activities.jsonl` | — (runtime, gitignored) | append-only activity log, one JSON object per line |

Stages: `lead` · `qualified` · `proposal` · `negotiation` · `won` · `lost`
(weights 0.10 · 0.25 · 0.50 · 0.75 · 1.00 · 0.00).
`email_status`: `verified` · `risky` · `guess` · `invalid` · `unknown`
(default `unknown`).

## Tools

| Tool | Inputs | What it does | Returns |
|:-----|:-------|:-------------|:--------|
| `sales_department_info` | — | Head, the 3 specialists, scope, data root | `{status, department, runtime, head, specialists[], scope, data_root, control_rule, requires_human_review}` |
| `sales_pipeline_summary` | — | Counts and value by stage/owner/email status, weighted pipeline, open vs closed, bad activity lines | `{status, deals, open_deals, total_amount_usd, weighted_amount_usd, won_amount_usd, lost_amount_usd, by_stage, by_owner[], by_email_status, bad_activity_lines, runtime}` or `{status:"error", error:"missing_data"\|"invalid_data"\|…}` zeros on an empty pipeline |
| `sales_deal_health` | `deal_id: str` | One deal: stage, idle days (last touch = latest activity or `updated_at`), next step, risk flags (`no_next_step`, `stale` >14d, `no_amount`) | `{status, deal, idle_days, probable, weighted_usd, flags, runtime}` or `{error:"deal_not_found"}` |
| `sales_stale_deals` | `days: int = 14` (clamped 1–365) | Open deals with no touch for more than N days, stalest first | `{status, threshold_days, count, deals[]}` |
| `sales_forecast` | `month: str = ""` (defaults to current `YYYY-MM`) | Weighted open pipeline + won against `targets.json` monthly target | `{status, month, target_usd, weighted_open_usd, won_usd, gap_usd, coverage}` (`coverage: null` when target is 0) |
| `sales_log_activity` | `deal_id: str`, `kind: str`, `note: str` | Appends one line to `activities.jsonl` — history is never edited. Kinds: `note` · `call` · `email` · `meeting` · `proposal` (logging an `email` activity records that a human emailed; this server sends nothing). Note ≤ 500 chars | `{status, logged, activity_id, record, path}` |
| `sales_pre_send_check` | `deal_id: str`, `subject: str = ""`, `body: str = ""` | Deterministic pre-send gate for one deal — advisory only (`send: false`). Blocks: unverified email, empty subject/body, multi-line subject, subject >80 or body >1200 chars, do-not-contact match, unfilled merge tags, banned phrases, >1 link, no opt-out wording. Warns: body >220 words, invisible characters (stripped before checking), exclamation marks | `{status, deal_id, ok, issues[], warnings[], checks[], send:false, note}` |
| `sales_signals` | — | Reads the schema-v2 signal catalog and validates every row (`code` UPPER_SNAKE, ISO-8601 `observed_at`, http(s) `source_url`, boolean `confirmed`); invalid rows are reported, never silently dropped. Never writes | `{status, schema_version:2, count, confirmed_count, with_code, observed_count, latest_observed_at, invalid_count, invalid[], signals[], note}` |
| `sales_import_deals` *(v1.1)* | `deals: list[dict]` (fields incl. `id`/`deal_id`, `title` or `company`/`account`, `stage`, `value_usd`/`amount`, `email`) | Merges deals (e.g. read by an agent from another system) into `pipeline.json` by id — later entries win. Invalid entries land in `errors[]`; do-not-contact addresses are skipped, never stored | `{status, department, imported, skipped, suppressed, errors[], total_deals, requires_human_review}` |
| `sales_followup_debt` *(v1.1)* | `days: int = 14` | Open deals needing follow-up: no next step, never touched, stale touch, or deadline within 7 days — sorted by value | `{status, department, threshold_days, count, total_value_at_risk, items[], requires_human_review}` |
| `sales_lead_memory` *(v1.1)* | `deal_id: str`, `mode: str = "read"`, `note: str = ""` | Per-lead append-only memory at `leads/<slug>.md` — never overwrites existing notes | read: `{status, exists, content, sha256}` · append: `{status, mode:"append", path, sha256, bytes}`, always `requires_human_review` |
| `sales_draft_followup` *(v1.1)* | `deal_id: str`, `tone: str = "professional"` (`professional` \| `brief` \| `friendly`) | Drafts a follow-up from the deal + lead memory and stores it at `drafts/<slug>-<timestamp>.md`. Stored only — **never sent** | `{status:"awaiting_owner_approval", deal_id, tone, draft_text, draft_path, sha256, requires_human_review, sent:false}` |
| `sales_reply_triage` *(v1.1)* | `request_text: str` | Keyword-classifies an inbound reply (`unsubscribe` → suppress, `objection`, `pricing_question`, `interested`, `info_request`, `other`, `empty`) and flags prompt-injection attempts (EN + Thai patterns) | `{status, department, intent, matched_signals[], prompt_injection_flag, suggested_next_action, requires_human_review, advisory}` |
| `sales_translate_value` *(v1.1)* | `brief_text: str` | Extractive (no LLM): pulls audience / benefit / feature phrases already present in a brief and reports what is missing (`audience`, `benefit`, `metric`) | `{status, department, audience_hints[], benefit_phrases[], feature_keywords[], missing_elements[], value_proposition_draft, requires_human_review, advisory}` |
| `sales_objection_prep` *(v1.1)* | `objection_text: str`, `deal_id: str = ""` | Classifies an objection (`contract_legal`, `price`, `competitor`, `trust`, `timing`, `other`) with risk level and advisory playbook points — never replies. Legal objections escalate to `attorney_or_owner` | `{status, department, deal_id, category, risk_level, playbook_points[], legal_flag, recommended_escalation, requires_human_review, advisory}` |

## Safety boundary

> **Sends nothing. Touches no external CRM. Approves no pricing or contracts.**
> A human approves every send and every deal decision.

- ❌ **No sending** — `sales_pre_send_check` is advisory (`send: false`),
  `sales_draft_followup` only stores a draft (`sent: false`), and nothing in
  this server opens a network connection
- ❌ **No pricing / contract approval** — objections touching contract or
  legal terms escalate to attorney/Owner review; pricing questions are
  flagged for a human, never quoted
- ✅ **Evidence-required** — lead-memory appends and follow-up drafts carry
  the `sha256` of the file content, so it can be re-verified that a file was
  not altered after creation
- ✅ **Append-only history** — `sales_log_activity` and `sales_lead_memory`
  only append; nothing edits or deletes history
- ✅ **Do-not-contact enforced** — suppressed emails/domains are blocked by
  the pre-send check and skipped (never stored) by `sales_import_deals`
- ✅ **Least privilege** — writes only under the workspace data dir; deal ids
  are slugified (1–64 chars, no path separators or `..`) before they ever
  become file names
- ✅ **Honest zeros** — missing/invalid data is reported as
  `missing_data` / `invalid_data`; an empty pipeline reports zeros, never
  invented deals
- ✅ **Local-first, offline** — stdlib + MCP SDK only, no LLM, holds no API keys

**Before any message drawn from this server is actually sent, a human must
review and approve it.**

## Project structure

```text
axis-sales-mcp/
├── mcp_server.py                 # the entire server (15 tools, stdio) — standalone, no other business logic
├── pyproject.toml                # name=axis-sales-mcp, single dependency: mcp==2.3.0 (Python >=3.10)
├── README.md                     # this file
├── SOUL.md                       # identity/scope of the Sales department (Sales head)
├── ROADMAP.md                    # specialist team plan + skills/tools/plugins policy
├── data/
│   ├── pipeline.json             # template: empty deals list (schema v1)
│   ├── targets.json              # template: monthly target 0 (set your own)
│   ├── signals.json              # template: empty signal catalog (schema v2)
│   └── suppressions.json         # template: empty do-not-contact list
├── tests/
│   └── test_sales_mcp_standalone.py  # stdio ClientSession smoke tests (15 tools)
├── LICENSE                       # MIT License
└── .gitignore                    # .venv, __pycache__, .env, sales/ + runtime files (leads/, drafts/, *.jsonl)
```

## Part of AXIS Framework

Sales MCP was developed for use within AXIS Framework / SoloCorp OS (Sales
department), and was extracted as a standalone repository for the future MCP
catalog/marketplace. The AXIS Framework source repository is
[github.com/Dr-SoloDev/axis-framework](https://github.com/Dr-SoloDev/axis-framework).

## Provenance

Extracted from SoloCorp OS (`axis_mcp/departments/sales_mcp.py`) — a faithful
thin re-implementation: signatures, JSON shapes, and safety wording are
identical to the original in every case. The parts removed are the imports
tied to the monorepo (`axis_mcp.paths` / `bus_store` / `runtime_freshness`),
replaced with an env workspace (`SALES_MCP_WORKSPACE` → `SOLOCORP_WORKSPACE`
→ `./sales`), stdlib `json` with the same encoding, and a static runtime
freshness stub. Thai keyword patterns are kept as unicode escapes so the
source stays ASCII-only while still matching Thai text at runtime. The
monorepo `profiles/11-sales/SOUL.md` charter is condensed into
[`SOUL.md`](SOUL.md).

## License

MIT — see [`LICENSE`](LICENSE). Copyright (c) 2026 Amnat Chaisirum.
