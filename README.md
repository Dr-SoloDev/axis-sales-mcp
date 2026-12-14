# Sales MCP — Standalone

[![License: MIT](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-blue?style=flat-square)](pyproject.toml)
[![MCP](https://img.shields.io/badge/MCP-stdio-orange?style=flat-square)](#2-run-it-in-1-minute-for-developers)
[![Tools](https://img.shields.io/badge/tools-15-%23FF6B35?style=flat-square)](#tools-by-workflow)
[![Version](https://img.shields.io/badge/version-v1.1-blue?style=flat-square)](#tools-by-workflow)

> **Analyze sales data from files on your machine, draft follow-up messages,
> and never send anything without human approval.**

A standalone MCP server for AI agents (Claude Desktop, OpenCode, and other
MCP clients). It works fully offline: no built-in LLM, no network calls, and
all data stays in JSON files on your own machine.

[![Sales MCP cover](media/cover.jpg)](media/cover.jpg)

**Author:** Amnat Chaisirum · X: [@AChaisirum](https://x.com/AChaisirum)

> **Safety boundary:** This server drafts messages and analyzes deals. It
> sends nothing, touches no external CRM, and approves no pricing or
> contracts. Every result carries `requires_human_review: true`.

## Contents

- [Why use it (for everyone)](#1-why-use-it-for-everyone)
- [Start in 1 minute (for developers)](#2-run-it-in-1-minute-for-developers)
- [Tools by workflow](#tools-by-workflow)
- [Data contract](#data-contract)
- [Safety rules](#safety-rules)
- [Project structure](#project-structure)
- [Vision and roadmap](#vision-and-roadmap)
- [Part of AXIS Framework](#part-of-axis-framework)
- [Provenance](#provenance)
- [License](#license)

## 1. Why use it (for everyone)

- **AI helps think, the human presses send.** The server can only draft
  messages and analyze data — it never emails or messages a customer itself.
- **Your data does not leak.** Everything runs locally; customer data is
  never sent to an external server.
- **Numbers are exact, not made up.** Pipeline totals and deal status are
  computed deterministically from your own files.
- **Everything is verifiable.** Drafts and per-lead memory notes carry a
  `sha256` stamp, so any later edit is detectable.

### How it fits together (workflow)

```text
[ JSON data files on your machine ]
            │
            ▼
[ Sales MCP (15 tools) ] ──▶ [ AI agent reads, checks, drafts ]
            │                            │
            │                            ▼
            │              Drafts & recommendations (stored locally)
            │                            │
            └──────────────▶ Human reviews and approves every send
```

## 2. Run it in 1 minute (for developers)

**Step 1 — Prepare your data folder and install**

```bash
mkdir -p my_sales && cp data/*.json my_sales/
pip install .
```

**Step 2 — Point your AI client (e.g. Claude Desktop) at it**

```json
{
  "mcpServers": {
    "sales": {
      "command": "python3",
      "args": ["/path/to/repo/mcp_server.py"],
      "env": { "SALES_MCP_WORKSPACE": "/path/to/my_sales" }
    }
  }
}
```

Prefer the installed entrypoint instead? The package also provides the
`axis-sales-mcp` console script, which reads the same
`SALES_MCP_WORKSPACE` environment variable. Without the variable, the
server defaults to `./sales` next to where it runs. See
[Data contract](#data-contract) for the workspace layout.

## Tools by workflow

Grouped by the order work actually happens — so both humans and agents can
pick the right tool quickly. Full specifications (exact input schemas and
return shapes) are in [`TOOLS.md`](TOOLS.md).

### 1 · Monitor & forecast — see the pipeline honestly

| Tool | Inputs | What it does |
|:-----|:-------|:-------------|
| `sales_pipeline_summary` | — | Totals by stage/owner/email status, weighted pipeline, open vs closed (honest zeros on an empty pipeline) |
| `sales_forecast` | `month: str = ""` | Weighted open pipeline + won amount against the `targets.json` monthly target (`coverage` is `null` when the target is 0) |
| `sales_deal_health` | `deal_id: str` | One deal: stage, idle days, next step, risk flags (`no_next_step`, `stale`, `no_amount`) |
| `sales_stale_deals` | `days: int = 14` | Open deals untouched for more than N days, stalest first |
| `sales_followup_debt` *(v1.1)* | `days: int = 14` | Follow-up debt list: no next step, never touched, stale touch, or deadline within 7 days — sorted by value |

### 2 · Data & memory — clean records, per-lead context

| Tool | Inputs | What it does |
|:-----|:-------|:-------------|
| `sales_import_deals` *(v1.1)* | `deals: list[dict]` | Merge deals into `pipeline.json` by id (e.g. read by an agent from Sellbird). Invalid entries are reported in `errors[]`; do-not-contact addresses are skipped, never stored |
| `sales_lead_memory` *(v1.1)* | `deal_id: str`, `mode: str = "read"`, `note: str = ""` | Per-lead append-only memory at `leads/<slug>.md` with SHA-256 — never overwrites existing notes |
| `sales_log_activity` | `deal_id: str`, `kind: str`, `note: str` | Append one activity line (note/call/email/meeting/proposal; logging an `email` records that a human emailed — this server sends nothing) |
| `sales_signals` | — | Read-only schema-v2 signal catalog; invalid rows are reported, never silently dropped, and nothing is written |

### 3 · Draft, check & respond — always awaiting human approval

| Tool | Inputs | What it does |
|:-----|:-------|:-------------|
| `sales_draft_followup` *(v1.1)* | `deal_id: str`, `tone: str = "professional"` | Drafts a follow-up from the deal + lead memory and stores it under `drafts/`. Stored only, **never sent** (`sent: false`, status `awaiting_owner_approval`) |
| `sales_pre_send_check` | `deal_id: str`, `subject: str = ""`, `body: str = ""` | Deterministic pre-send gate: verified-email, subject/body presence and length, do-not-contact match, unfilled merge tags, banned phrases, link count, opt-out wording (warns on word count, invisible characters, exclamation marks). Advisory only (`send: false`) |
| `sales_reply_triage` *(v1.1)* | `request_text: str` | Classifies an inbound reply (`interested`, `pricing_question`, `objection`, `unsubscribe`, `info_request`, …) and flags prompt-injection attempts (EN + Thai patterns) |
| `sales_objection_prep` *(v1.1)* | `objection_text: str`, `deal_id: str = ""` | Classifies the objection (price/timing/competitor/trust/contract) with risk level and advisory playbook points; legal objections escalate to `attorney_or_owner` |
| `sales_translate_value` *(v1.1)* | `brief_text: str` | Extractive (no LLM): builds a value-proposition draft only from phrases present in your brief, and reports missing elements instead of inventing them |

### 4 · Department

| Tool | Inputs | What it does |
|:-----|:-------|:-------------|
| `sales_department_info` | — | Department head, the 3 specialists, scope, data root, and the control rule |

## Data contract

Workspace layout (`SALES_MCP_WORKSPACE`, default `./sales`):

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

## Safety rules

> *"We don't choose the fastest path — we choose the safest path.
> Speed without control, in business, is catastrophe."*
>
> *"Having brakes doesn't slow us down — it lets us dare to accelerate
> faster, because we know we can stop ourselves at any moment. It may
> not be the safest way, but we remain in control. The decision stays
> with us."*

1. **No network.** No external connections, no API calls, no built-in LLM.
2. **Draft-only communication.** `sales_draft_followup` returns
   `sent: false` and stores the draft with status
   `awaiting_owner_approval`; `sales_pre_send_check` returns `send: false`
   and is advisory only — **nothing is ever sent by this server.**
3. **Strict workspace.** Writes stay inside `SALES_MCP_WORKSPACE`; deal ids
   are slugified (1–64 chars, no path separators or `..`) before they ever
   become file names, and only appends happen to history files.

- ❌ **No sending** — communication tools are advisory or draft-only, and no
  function in this server opens a network connection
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
├── TOOLS.md                      # full tool specifications (shipped vs proposed)
├── media/
│   └── cover.jpg                 # hero cover image (also the social-preview style art)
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

## Vision and roadmap

Today this build covers the sales workflow of AXIS Framework's Sales
department. The roadmap grows **specialist agent teams per domain**
(starting with discovery, proposal, and account-strategy specialists),
deepening workflow by workflow. Sales MCP is **not** a replacement for
salespeople or lawyers: its ideal user is the professional — or the
prepared builder — who stays in charge of every decision. Full statement:
[`ROADMAP.md`](ROADMAP.md).

## Part of AXIS Framework

Sales MCP was developed for use within AXIS Framework / SoloCorp OS (Sales
department), and was extracted as a standalone repository for the future MCP
catalog/marketplace. The AXIS Framework source repository is
[github.com/Dr-SoloDev/axis-framework](https://github.com/Dr-SoloDev/axis-framework).

## Provenance

Extracted from SoloCorp OS (`axis_mcp/departments/sales_mcp.py`) — a faithful
thin re-implementation: signatures, JSON shapes, and safety wording are
identical to the original in every case. The parts removed are the imports
tied to the monorepo (`axis_mcp.paths` / `axis_mcp.bus_store` /
`axis_mcp.runtime_freshness`), replaced with an env workspace + stdlib
`json.dumps` — because a standalone public repo cannot import `axis_mcp`.
The v1.1 tools (`sales_import_deals`, `sales_followup_debt`,
`sales_lead_memory`, `sales_draft_followup`, `sales_reply_triage`,
`sales_translate_value`, `sales_objection_prep`) were built for this
standalone release on top of that base.

## License

MIT — see [`LICENSE`](LICENSE). Copyright (c) 2026 Amnat Chaisirum.
