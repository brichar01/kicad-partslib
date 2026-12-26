"""MCP application instance and server metadata."""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

SERVER_NAME = "partslib"
SERVER_VERSION = "0.1.0"

mcp = MCPServer(
    SERVER_NAME,
    version=SERVER_VERSION,
    instructions=(
        "Read and write the kicad-partslib catalogue through its REST API. "
        "The Django service must be reachable at PARTSLIB_URL "
        "(default http://localhost:8000). "
        "Tools return an envelope: {ok: true, status, ...payload} on success, "
        "or {ok: false, status, error, errors, retryable} on failure. "
        "Use part_add(kind='capacitor'|'resistor'|'microcontroller'|'part') to "
        "create a part; "
        "kind='part' creates only the shared Part row, while the typed kinds "
        "also write the child row. part_list(kind='part') lists every part with "
        "a type discriminator, and part_get/part_update/part_delete(kind='part') "
        "operate on any part regardless of type. "
        "Resistor value fields accept strings such as '10k'; capacitor "
        "capacitance_f accepts strings such as '100n'; a raw part value is a "
        "number. Schematic and footprint identifiers must exist in the "
        "configured KiCad libraries."
    ),
)
