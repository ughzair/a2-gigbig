"""API-level flows against GigSim: approve exactly once, edit, reject, degraded mode, tenancy."""
import json

import httpx
from fastapi.testclient import TestClient

from apps.api.main import app


def sign_up(client, email="a@test.io", persona="ai_engineer"):
    r = client.post("/api/auth/register",
                    json={"email": email, "password": "password123", "persona": persona})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def waiting_jobs(client, auth):
    client.post("/api/jobs/scan", headers=auth)
    return [j for j in client.get("/api/jobs", headers=auth).json()
            if j["status"] == "awaiting_approval"]


def test_approve_submits_exactly_once_and_survives_restart(world):
    from gigsim import app as gigsim

    with TestClient(app) as client:
        auth = sign_up(client)
        job = waiting_jobs(client, auth)[0]["job_id"]
    with TestClient(app) as client:  # a new app instance: state comes from the checkpointer
        r = client.post(f"/api/jobs/{job}/decision", headers=auth, json={"action": "approve"})
        assert r.json()["status"] == "submitted"
        again = client.post(f"/api/jobs/{job}/decision", headers=auth,
                            json={"action": "approve"})
        assert again.status_code == 409
    state = json.loads(gigsim.STATE.read_text())
    assert len(state["proposals"]) == 1


def test_edit_is_rechecked_then_style_rule_is_promoted(world):
    with TestClient(app) as client:
        auth = sign_up(client)
        jobs = waiting_jobs(client, auth)[:2]
        for job in jobs:
            url = f"/api/jobs/{job['job_id']}"
            draft = client.get(url, headers=auth).json()["data"]["draft"]["cover_letter"]
            edited = draft.split(". ", 1)[1] + " Message me on WhatsApp."
            r = client.post(url + "/decision", headers=auth,
                            json={"action": "edit", "cover_letter": edited})
            assert r.json()["status"] == "awaiting_approval"
            data = client.get(url, headers=auth).json()["data"]
            assert "WhatsApp" not in data["draft"]["cover_letter"]
        style = client.get("/api/memory", headers=auth).json()["style"]
        assert any(s["rule"] == "cut_first_sentence" for s in style)


def test_reject_and_tenant_isolation(world):
    with TestClient(app) as client:
        auth = sign_up(client)
        job = waiting_jobs(client, auth)[0]["job_id"]
        other = sign_up(client, "b@test.io")
        assert client.get(f"/api/jobs/{job}", headers=other).status_code == 404
        assert client.get("/api/jobs", headers=other).json() == []
        r = client.post(f"/api/jobs/{job}/decision", headers=auth,
                        json={"action": "reject", "reason": "too small"})
        assert r.json()["status"] == "rejected"
        assert client.get("/api/analytics", headers=auth).json()["rejections"]


def test_degraded_mode_when_marketplace_is_down(world, monkeypatch):
    from mcp_servers.marketplace import server
    from mcp_servers.marketplace.adapters.gigsim import GigSimAdapter

    def down(request):
        raise httpx.ConnectError("down")

    with TestClient(app) as client:
        auth = sign_up(client)
        monkeypatch.setattr(server, "_adapter", GigSimAdapter(httpx.MockTransport(down)))
        assert client.post("/api/jobs/scan", headers=auth).status_code == 503
        assert client.get("/api/health").json()["marketplace"] == "unavailable"


def test_client_reply_needs_approval(world):
    with TestClient(app) as client:
        auth = sign_up(client)
        threads = []
        for job in waiting_jobs(client, auth):
            client.post(f"/api/jobs/{job['job_id']}/decision", headers=auth,
                        json={"action": "approve"})
        from gigsim import app as gigsim

        gigsim.tick(0)
        client.post("/api/sync", headers=auth)
        threads = client.get("/api/messages", headers=auth).json()
        assert threads, "at least one simulated client should reply"
        t = threads[0]
        assert t["status"] == "awaiting_approval"
        r = client.post(f"/api/messages/{t['proposal_id']}/decision", headers=auth,
                        json={"action": "approve"})
        assert r.json()["status"] == "sent"
