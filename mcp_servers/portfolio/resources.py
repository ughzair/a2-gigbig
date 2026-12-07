"""Resource templates so a host can load full items."""
import json

from mcp_servers.portfolio import tools


def register(mcp) -> None:
    @mcp.resource("portfolio://case/{item_id}")
    def case(item_id: str) -> str:
        """Full text of a case study or other portfolio item."""
        return tools.item(_persona(item_id), item_id)["text"]

    @mcp.resource("portfolio://proposal/{item_id}")
    def proposal(item_id: str) -> str:
        """A past proposal with its outcome."""
        return json.dumps(tools.item(_persona(item_id), item_id))


def _persona(item_id: str) -> str:
    head = item_id.split("-")[0]
    return head if "_" in head else tools.default_persona()
