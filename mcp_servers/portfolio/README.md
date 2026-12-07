# gigbid-portfolio-mcp

A read-only MCP server that answers one question: what in my portfolio proves this requirement?

## Install

```bash
uvx --from git+https://github.com/ughzair/a2-gigbig gigbid-portfolio-mcp
```

Claude Desktop or Cursor configuration:

```json
{
  "mcpServers": {
    "portfolio": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/ughzair/a2-gigbig", "gigbid-portfolio-mcp"],
      "env": {"PORTFOLIO_PERSONA": "my_profile", "PORTFOLIO_DIR": "/path/to/my/work"}
    }
  }
}
```

`PORTFOLIO_DIR` is a folder of Markdown, PDF, text or code files. Without it, the three synthetic
demo profiles are available (`ai_engineer`, `web_developer`, `data_analyst`). The first run
downloads small open embedding and reranker models.

## Surface

| Kind | Name |
|---|---|
| Tool | `search_evidence(requirement, k, filters)` |
| Tool | `get_case_study(id)` |
| Tool | `list_skills()` |
| Resource | `portfolio://case/{id}`, `portfolio://proposal/{id}` |
| Prompt | Answer a screening question from my portfolio |
| Prompt | Do I have proof for this job? |
