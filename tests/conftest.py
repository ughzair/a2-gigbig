"""Isolated state for every test; GigSim runs in-process; no LLM and no network."""
import os
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["MODEL_PROFILE"] = "offline"
os.environ["GIGSIM_ERROR_RATE"] = "0"
os.environ.pop("REDIS_URL", None)
os.environ.pop("DATABASE_URL", None)


@pytest.fixture
def world(tmp_path, monkeypatch):
    for key, name in [("STATE_DIR", ""), ("AUDIT_LOG", "audit.jsonl"),
                      ("WORKSPACE_STATE", "ws.json"), ("UPLOAD_DIR", "uploads")]:
        monkeypatch.setenv(key, str(tmp_path / name))
    from apps.api import db
    from gigsim import app as gigsim
    from mcp_servers.marketplace import server
    from mcp_servers.marketplace.adapters.gigsim import GigSimAdapter

    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(gigsim, "STATE", tmp_path / "gigsim.json")
    monkeypatch.setattr(server, "_adapter", GigSimAdapter(httpx.ASGITransport(app=gigsim.app)))
    return tmp_path
