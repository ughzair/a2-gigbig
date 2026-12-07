"""Loaders and chunkers. The hidden gold 'skills' field is deliberately dropped here."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEEP = ("id", "persona", "type", "project", "title", "text", "date", "industry", "outcome",
        "source")


def load_persona(persona: str) -> list[dict]:
    persona = persona.partition("@")[0]  # "persona@user" shares the base corpus
    path = ROOT / "data" / "personas" / persona / "items.jsonl"
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return [{k: r.get(k, "") for k in KEEP} for r in rows]


def load_file(persona: str, name: str, data: bytes, kind: str = "case_study") -> dict:
    """Turn an uploaded PDF, Markdown or code file into one portfolio item."""
    if name.lower().endswith(".pdf"):
        import io

        from pypdf import PdfReader

        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
        kind = "cv" if "cv" in name.lower() or "resume" in name.lower() else kind
    else:
        text = data.decode("utf-8", errors="replace")
        if name.lower().endswith((".py", ".ts", ".tsx", ".js", ".sql")):
            kind = "code"
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S).strip()
    stem = re.sub(r"\W+", "-", Path(name).stem).lower()
    return {"id": f"{persona}-up-{stem}", "persona": persona, "type": kind, "project": stem,
            "title": Path(name).stem, "text": text[:20000], "date": date.today().isoformat(),
            "industry": "", "outcome": "", "source": f"upload:{name}"}


def chunk(text: str, size: int = 400, overlap: int = 60) -> list[str]:
    text = text.strip()
    if len(text) <= size:
        return [text]
    return [text[i:i + size] for i in range(0, len(text) - overlap, size - overlap)]
