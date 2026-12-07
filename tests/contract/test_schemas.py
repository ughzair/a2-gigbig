"""Fails when a tool signature changes. Update on purpose with UPDATE_SNAPSHOTS=1."""
import json
import os
from pathlib import Path

import pytest

from mcp_servers.marketplace import server as marketplace
from mcp_servers.portfolio import server as portfolio
from mcp_servers.workspace import server as workspace

SNAPSHOTS = Path(__file__).parent / "snapshots"


@pytest.mark.parametrize("name,module", [("portfolio", portfolio), ("marketplace", marketplace),
                                         ("workspace", workspace)])
async def test_tool_schema_snapshot(name, module):
    current = {t.name: {"input": t.inputSchema, "output": t.outputSchema,
                        "annotations": t.annotations.model_dump(exclude_none=True)}
               for t in await module.mcp.list_tools()}
    path = SNAPSHOTS / f"{name}.json"
    if os.getenv("UPDATE_SNAPSHOTS"):
        SNAPSHOTS.mkdir(exist_ok=True)
        path.write_text(json.dumps(current, indent=1, sort_keys=True))
    assert current == json.loads(path.read_text()), f"{name} tool schema changed"
