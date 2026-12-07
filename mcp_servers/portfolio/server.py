"""Portfolio MCP server (read-only). Works in Claude Desktop, Cursor or any MCP host."""
from __future__ import annotations

from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from mcp_servers.common import serve
from mcp_servers.portfolio import prompts, resources, tools

mcp = FastMCP("gigbid-portfolio", stateless_http=True)
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True,
                       openWorldHint=False)


class Evidence(BaseModel):
    id: str
    type: str
    title: str
    source: str
    date: str
    outcome: str
    industry: str
    text: str
    skills_detected: list[str]


class EvidenceList(BaseModel):
    items: list[Evidence]


class Skills(BaseModel):
    skills: list[str]


class Filters(BaseModel):
    types: list[Literal["case_study", "repo_readme", "code", "review", "proposal", "cv"]] = []
    industry: str = ""


@mcp.tool(annotations=READ)
def search_evidence(
    requirement: Annotated[str, Field(min_length=2, max_length=500,
                                      description="One requirement, not a whole job post")],
    k: Annotated[int, Field(ge=1, le=20)] = 5,
    filters: Filters | None = None, persona: str = "",
) -> EvidenceList:
    """Find portfolio items that prove one requirement. Call once per requirement."""
    f = filters or Filters()
    return EvidenceList(items=tools.search(persona or tools.default_persona(), requirement, k,
                                           list(f.types), f.industry))


@mcp.tool(annotations=READ)
def get_case_study(id: str, persona: str = "") -> Evidence:
    """Load the full text of one portfolio item by its id."""
    return Evidence(**tools.item(persona or tools.default_persona(), id))


@mcp.tool(annotations=READ)
def list_skills(persona: str = "") -> Skills:
    """List every skill the portfolio can show evidence for."""
    return Skills(skills=tools.skills(persona or tools.default_persona()))


resources.register(mcp)
prompts.register(mcp)


def main() -> None:
    serve(mcp, 8101)


if __name__ == "__main__":
    main()
