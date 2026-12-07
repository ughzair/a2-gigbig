"""Check a running docker compose stack: worker run, restart, exactly-once, degraded mode.

Usage: python scripts/stack_check.py   (after docker compose up). Writes
evals/results/stack_check.json.
"""
import json
import subprocess
import time

import httpx

BASE = "http://localhost:8000"
COMPOSE = ["docker", "compose", "-f", "infra/docker-compose.yml"]


def wait(check, seconds=180):
    end = time.time() + seconds
    while time.time() < end:
        try:
            value = check()
            if value:
                return value
        except httpx.HTTPError:
            pass
        time.sleep(2)
    raise SystemExit("timed out")


def main():
    result = {}
    wait(lambda: httpx.get(f"{BASE}/api/health").status_code == 200)
    token = httpx.post(f"{BASE}/api/auth/login", json={
        "email": "reviewer@gigbid.local", "password": "review-gigbid-2026"},
        timeout=60).json()["token"]
    c = httpx.Client(base_url=BASE, headers={"Authorization": f"Bearer {token}"}, timeout=180)
    c.post("/api/jobs/scan").raise_for_status()

    def waiting():
        jobs = c.get("/api/jobs").json()
        busy = any(j["status"] in ("new", "analysing") for j in jobs)
        return [j for j in jobs if j["status"] == "awaiting_approval"] if not busy else None

    jobs = wait(waiting, 400)
    result["waiting_for_approval"] = len(jobs)
    job = jobs[0]["job_id"]
    subprocess.run([*COMPOSE, "kill", "web"], check=True)
    subprocess.run([*COMPOSE, "start", "web"], check=True)
    wait(lambda: c.get("/api/health").status_code == 200)
    first = c.post(f"/api/jobs/{job}/decision", json={"action": "approve"}).json()
    again = c.post(f"/api/jobs/{job}/decision", json={"action": "approve"}).status_code
    result["after_restart"] = {"first": first["status"], "second_http": again}
    subprocess.run([*COMPOSE, "stop", "marketplace-mcp"], check=True)
    result["marketplace_down_scan_http"] = c.post("/api/jobs/scan").status_code
    result["marketplace_down_health"] = c.get("/api/health").json()["marketplace"]
    subprocess.run([*COMPOSE, "start", "marketplace-mcp"], check=True)
    result["recovered_scan_http"] = wait(
        lambda: c.post("/api/jobs/scan").status_code == 200 and 200)
    print(result)
    with open("evals/results/stack_check.json", "w") as f:
        json.dump(result, f, indent=1)


if __name__ == "__main__":
    main()
