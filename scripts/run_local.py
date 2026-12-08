"""Start GigSim and the API (MCP servers in-process). Open http://localhost:8000"""
import os
import signal
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")  # before the defaults below, so .env can override them
env = os.environ | {"PYTHONPATH": str(ROOT)}
env.setdefault("REVIEWER_EMAIL", "reviewer@gigbid.local")
env.setdefault("REVIEWER_PASSWORD", "review-gigbid-2026")
port = env.get("PORT", "8000")
procs = [subprocess.Popen([sys.executable, "-m", "uvicorn", *args], cwd=ROOT, env=env) for args in (
    ["gigsim.app:app", "--port", "8081"],
    ["apps.api.main:app", "--host", env.get("HOST", "127.0.0.1"), "--port", port])]
try:
    for p in procs:
        p.wait()
except KeyboardInterrupt:
    for p in procs:
        p.send_signal(signal.SIGTERM)
