# ADR 0001: One port behind one MCP server

Agents call only the Marketplace MCP server, and the server calls a `MarketplacePort` adapter
chosen by `marketplace.mode`. The graph therefore cannot tell GigSim from Upwork. The cost is one
extra hop. The Upwork tool names are mapped by configuration because they were not verified.
