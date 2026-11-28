"""Entry point for the kicad-partslib MCP server."""

from __future__ import annotations

import logging

from kicad_partslib_mcp import tools as _tools  # noqa: F401 - registers the tools
from kicad_partslib_mcp.app import SERVER_NAME, SERVER_VERSION, mcp

__all__ = ["SERVER_NAME", "SERVER_VERSION", "main", "mcp"]


def main() -> None:
    """Run the MCP server over stdio."""
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    mcp.run()


if __name__ == "__main__":
    main()
