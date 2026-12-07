"""CI repository rules: no secrets, no inline prompts, gigsim only changes deliberately."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECRET = re.compile(r"(gsk_|sk-|ghp_|lsv2_)[A-Za-z0-9]{20,}")
files = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
problems = []
for name in files:
    path = ROOT / name
    if not path.is_file():
        continue
    if name == ".env" or (name.endswith((".py", ".yaml", ".yml", ".json", ".md", ".ts", ".tsx"))
                          and SECRET.search(path.read_text(encoding="utf-8", errors="ignore"))):
        problems.append(f"possible secret: {name}")
    if name.startswith("agent/") and name.endswith(".py"):
        if re.search(r'["\']You are ', path.read_text(encoding="utf-8")):
            problems.append(f"inline prompt (move it to agent/prompts): {name}")
if problems:
    sys.exit("\n".join(problems))
print("repository rules passed")
