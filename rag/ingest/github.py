"""Ingest repository READMEs and code through the GitHub MCP server (third party, read only).

Usage: python -m rag.ingest.github PERSONA owner/repo [path ...]
Needs GITHUB_TOKEN. Not tested in the submitted version because no token was configured.
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient

URL = "https://api.githubcopilot.com/mcp/"


async def fetch(repo: str, paths: list[str]) -> dict[str, str]:
    client = MultiServerMCPClient({"github": {
        "transport": "streamable_http", "url": URL,
        "headers": {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                    "X-MCP-Readonly": "true"}}})
    tools = {t.name: t for t in await client.get_tools()}
    owner, name = repo.split("/")
    out = {}
    for path in paths:
        result = await tools["get_file_contents"].ainvoke(
            {"owner": owner, "repo": name, "path": path})
        out[path] = str(result)
    return out


def main() -> None:
    persona, repo, *paths = sys.argv[1:]
    folder = Path(os.getenv("UPLOAD_DIR", "logs/uploads")) / persona
    folder.mkdir(parents=True, exist_ok=True)
    for path, text in asyncio.run(fetch(repo, paths or ["README.md"])).items():
        suffix = Path(path).suffix or ".md"
        target = folder / f"{repo.replace('/', '-')}-{Path(path).stem}{suffix}"
        target.write_text(text, encoding="utf-8")
        print("saved", target)


if __name__ == "__main__":
    main()
