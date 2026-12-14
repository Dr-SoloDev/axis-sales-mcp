"""Standalone smoke tests for axis-sales-mcp: stdio ClientSession.

Runnable two ways:
    python -m pytest tests/test_sales_mcp_standalone.py   (if pytest is installed)
    python tests/test_sales_mcp_standalone.py              (plain script, stdlib only)

Reuses the interpreter running this file (e.g. /tmp/opencode/legal-venv, which
carries the pinned mcp==2.3.0) to launch the server over stdio. All temp
workspaces live in TemporaryDirectory and are cleaned up automatically.
The workspace is seeded from the repo data/ templates (copied, not mutated).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SERVER = REPO / "mcp_server.py"
DATA = REPO / "data"
# Launch the server with the legal venv interpreter when present (it carries
# the pinned mcp==2.3.0), even if this test process runs under another python.
_VENV_PYTHON = Path("/tmp/opencode/legal-venv/bin/python")
SERVER_PYTHON = str(_VENV_PYTHON) if _VENV_PYTHON.is_file() else sys.executable

EXPECTED_TOOLS = {
    "sales_department_info",
    "sales_pipeline_summary",
    "sales_deal_health",
    "sales_stale_deals",
    "sales_forecast",
    "sales_log_activity",
    "sales_pre_send_check",
    "sales_signals",
    "sales_import_deals",
    "sales_followup_debt",
    "sales_lead_memory",
    "sales_draft_followup",
    "sales_reply_triage",
    "sales_translate_value",
    "sales_objection_prep",
}


def _seeded_workspace(tmp: str) -> str:
    for name in ("pipeline.json", "targets.json", "signals.json", "suppressions.json"):
        shutil.copy(DATA / name, Path(tmp, name))
    return tmp


def _session(workspace: str):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=SERVER_PYTHON,
        args=[str(SERVER)],
        cwd=str(REPO),
        env={**os.environ, "SALES_MCP_WORKSPACE": workspace},
    )
    return ClientSession, stdio_client, params


def _payload(result) -> dict:
    content = getattr(result, "content", None) or []
    if content and hasattr(content[0], "text"):
        return json.loads(content[0].text)
    structured = getattr(result, "structuredContent", None)
    assert structured is not None, f"no content in tool result: {result!r}"
    return structured


async def _call_each(workspace: str, calls: list[tuple[str, dict]]) -> dict:
    ClientSession, stdio_client, params = _session(workspace)
    out: dict[str, dict] = {}
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for name, args in calls:
                out[name] = _payload(await session.call_tool(name, args))
    return out


async def _tool_names(workspace: str) -> set[str]:
    ClientSession, stdio_client, params = _session(workspace)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            return {tool.name for tool in listed.tools}


def test_tool_list():
    with tempfile.TemporaryDirectory() as tmp:
        names = asyncio.run(_tool_names(_seeded_workspace(tmp)))
    assert names == EXPECTED_TOOLS, names


def test_pipeline_summary_empty_zeros():
    with tempfile.TemporaryDirectory() as tmp:
        out = asyncio.run(
            _call_each(_seeded_workspace(tmp), [("sales_pipeline_summary", {})])
        )
    payload = out["sales_pipeline_summary"]
    assert payload["status"] == "ok"
    assert payload["deals"] == 0
    assert payload["open_deals"] == 0
    assert payload["total_amount_usd"] == 0.0
    assert payload["weighted_amount_usd"] == 0.0
    assert payload["won_amount_usd"] == 0.0
    assert payload["lost_amount_usd"] == 0.0
    assert all(v["count"] == 0 for v in payload["by_stage"].values())


def test_import_then_followup_debt():
    with tempfile.TemporaryDirectory() as tmp:
        ws = _seeded_workspace(tmp)
        out = asyncio.run(
            _call_each(
                ws,
                [
                    (
                        "sales_import_deals",
                        {
                            "deals": [
                                {
                                    "id": "D-001",
                                    "company": "Acme Example",
                                    "stage": "lead",
                                    "value_usd": 1500,
                                }
                            ]
                        },
                    ),
                    ("sales_followup_debt", {"days": 14}),
                ],
            )
        )
    imported = out["sales_import_deals"]
    assert imported["status"] == "ok", imported
    assert imported["imported"] == 1
    assert imported["total_deals"] == 1
    assert imported["requires_human_review"] is True
    debt = out["sales_followup_debt"]
    assert debt["count"] >= 1
    item = next(i for i in debt["items"] if i["deal_id"] == "D-001")
    # Import stamps updated_at=now, so the debt reason is the empty next
    # step (a never-touched deal without updated_at would also carry
    # "no_touch_recorded", but an imported one does not).
    assert "no_next_step" in item["reasons"]
    assert item["amount_usd"] == 1500.0
    assert debt["requires_human_review"] is True


def test_lead_memory_append_and_read_sha256():
    with tempfile.TemporaryDirectory() as tmp:
        ws = _seeded_workspace(tmp)
        out = asyncio.run(
            _call_each(
                ws,
                [
                    (
                        "sales_lead_memory",
                        {
                            "deal_id": "D-001",
                            "mode": "append",
                            "note": "Prefers email on Tuesdays.",
                        },
                    ),
                    ("sales_lead_memory", {"deal_id": "D-001", "mode": "read"}),
                ],
            )
        )
        # second call overwrote the first in the dict; re-read via file instead
        memory_file = Path(ws, "leads", "d-001.md")
        assert memory_file.is_file()
        file_sha = hashlib.sha256(memory_file.read_bytes()).hexdigest()
    read = out["sales_lead_memory"]
    assert read["status"] == "ok"
    assert read["exists"] is True
    assert "Prefers email on Tuesdays." in read["content"]
    assert read["sha256"] == file_sha
    assert read["requires_human_review"] is True


def test_draft_followup_awaiting():
    with tempfile.TemporaryDirectory() as tmp:
        ws = _seeded_workspace(tmp)
        out = asyncio.run(
            _call_each(
                ws,
                [
                    (
                        "sales_import_deals",
                        {
                            "deals": [
                                {
                                    "id": "D-002",
                                    "company": "Beta Example",
                                    "stage": "proposal",
                                    "value_usd": 2000,
                                    "next_step": "send revised quote",
                                }
                            ]
                        },
                    ),
                    ("sales_draft_followup", {"deal_id": "D-002", "tone": "brief"}),
                ],
            )
        )
        draft = out["sales_draft_followup"]
        assert draft["status"] == "awaiting_owner_approval"
        assert draft["sent"] is False
        assert draft["requires_human_review"] is True
        drafts = sorted(Path(ws, "drafts").glob("d-002-*.md"))
        assert len(drafts) == 1
        assert hashlib.sha256(drafts[0].read_bytes()).hexdigest() == draft["sha256"]
        assert "send revised quote" in draft["draft_text"]


def test_objection_contract_legal_escalation():
    with tempfile.TemporaryDirectory() as tmp:
        ws = _seeded_workspace(tmp)
        out = asyncio.run(
            _call_each(
                ws,
                [
                    (
                        "sales_objection_prep",
                        {
                            "objection_text": "Our legal team must review the contract and NDA before anyone signs.",
                            "deal_id": "D-001",
                        },
                    )
                ],
            )
        )
    payload = out["sales_objection_prep"]
    assert payload["status"] == "ok"
    assert payload["category"] == "contract_legal"
    assert payload["legal_flag"] is True
    assert payload["risk_level"] == "high"
    assert payload["recommended_escalation"] == "attorney_or_owner"
    assert payload["requires_human_review"] is True
    assert payload["advisory"] is True


ALL_TESTS = [
    test_tool_list,
    test_pipeline_summary_empty_zeros,
    test_import_then_followup_debt,
    test_lead_memory_append_and_read_sha256,
    test_draft_followup_awaiting,
    test_objection_contract_legal_escalation,
]


if __name__ == "__main__":
    failures = 0
    for fn in ALL_TESTS:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - script runner reports all
            failures += 1
            print(f"FAIL {fn.__name__}: {exc!r}")
        else:
            print(f"PASS {fn.__name__}")
    print(f"{len(ALL_TESTS) - failures}/{len(ALL_TESTS)} passed")
    sys.exit(1 if failures else 0)
