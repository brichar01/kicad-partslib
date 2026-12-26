"""Catalogue tools exposed over MCP.

Every tool is a thin wrapper over one REST endpoint. Results use the shared
envelope: ``{"ok": True, "status": ..., **payload}`` on success, or
``{"ok": False, "status": ..., "error": ..., "errors": ..., "retryable": ...}``
on failure. HTTP errors are returned, not raised, so the agent can inspect the
field-keyed validation errors.
"""

from __future__ import annotations

from typing import Any, Literal
from urllib.parse import quote

from kicad_partslib_mcp.app import mcp
from kicad_partslib_mcp.client import PartslibError, request

#: Which catalogue resource an endpoint belongs to.
ResourceKind = Literal[
    "part",
    "resistor",
    "capacitor",
    "microcontroller",
    "regulator",
    "inductor",
    "connector",
]

Payload = dict[str, Any]


def _success(status: int, data: Any) -> Payload:
    if isinstance(data, dict):
        return {"ok": True, "status": status, **data}

    return {"ok": True, "status": status, "data": data}


def _error(exc: PartslibError) -> Payload:
    return {
        "ok": False,
        "status": exc.status,
        "error": str(exc),
        "errors": exc.errors,
        "retryable": exc.retryable,
    }


async def _call(
    method: str,
    path: str,
    payload: Payload | None = None,
) -> Payload:
    try:
        status, data = await request(method, path, payload)
    except PartslibError as exc:
        return _error(exc)

    return _success(status, data)


def _part_path(kind: str, pn: str) -> str:
    return f"{kind}/{quote(pn, safe='')}"


@mcp.tool()
async def part_add(kind: ResourceKind, fields: Payload) -> Payload:
    """Create a part in the catalogue.

    ``kind="part"`` creates only the shared Part row (pn, mfn, mfn_pn, value,
    datasheet, notes, rule, constraints, schematic, footprint, source);
    ``"resistor"``, ``"capacitor"``, ``"microcontroller"``, ``"regulator"``,
    ``"inductor"`` and ``"connector"`` create the typed part and its child row.
    The description is rendered from the properties, not supplied. Typed
    payloads require mfn, mfn_pn, datasheet and schematic plus their own
    fields: resistor value/power_w/tolerance_pc/temperature_coef_ppm and
    optional package/construction, capacitor
    capacitance_f/voltage_v/tolerance_pc/dielectric/series plus optional
    package/esr_ohm/height_mm/ripple_current_a/endurance_hours/
    operating_temperature_min_c/operating_temperature_max_c, microcontroller
    processor/processor_count/speed_mhz/program_memory_kb/ram_kb/uart_count/
    gpio_count/peripherals/oscillator/package, regulator
    topology/input_voltage_min_v/input_voltage_max_v/output_voltage_min_v/
    output_voltage_max_v/output_current_max_a/package plus optional
    quiescent_current_a/efficiency_pc/switching_frequency_hz/dropout_voltage_v/
    output_count, inductor
    inductance_h/tolerance_pc/current_rated_a plus optional
    current_saturation_a/current_temp_rise_a/dcr_ohm/self_resonant_frequency_hz/
    operating_temperature_min_c/operating_temperature_max_c/terminal_count/
    package/series, or connector family/positions plus optional
    rows/levels/pitch_mm/mounting/orientation/current_a/voltage_v/contact_finish/
    mating_cycles/operating_temperature_min_c/operating_temperature_max_c/
    wire_gauge_min_awg/wire_gauge_max_awg/wire_termination/locking/shielded/
    ip_rating/series/package/mating_pn.
    """
    return await _call("POST", f"{kind}/add", fields)


@mcp.tool()
async def part_list(kind: ResourceKind = "part") -> Payload:
    """List parts, ordered by part number.

    ``kind="part"`` lists every part with a read-only ``type`` discriminator of
    part, resistor, capacitor, microcontroller, regulator, inductor or connector.
    Use ``"resistor"``, ``"capacitor"``, ``"microcontroller"``, ``"regulator"``,
    ``"inductor"`` or ``"connector"`` to list only that type with its typed
    fields.
    """
    return await _call("GET", f"{kind}/list")


@mcp.tool()
async def part_filter(kind: ResourceKind, filters: Payload) -> Payload:
    """Return parts matching every supplied field exactly.

    ``filters`` uses the payload field names for the resource. For
    ``kind="part"`` the keys are the shared fields plus ``type``
    (part, resistor, capacitor, microcontroller, regulator, inductor or
    connector); unknown keys are reported in ``errors``. Resistance values
    accept strings such as
    ``"10k"``, capacitance values accept strings such as ``"100n"`` and
    inductance values accept strings such as ``"2.2u"``.
    """
    return await _call("POST", f"{kind}/filter", filters)


@mcp.tool()
async def part_get(kind: ResourceKind, pn: str) -> Payload:
    """Read one part by part number.

    ``kind="part"`` returns the shared fields plus the ``type`` discriminator
    for any part; use the typed kinds for the type-specific fields.
    """
    return await _call("GET", _part_path(kind, pn))


@mcp.tool()
async def part_update(kind: ResourceKind, pn: str, fields: Payload) -> Payload:
    """Patch the supplied fields of one part, leaving the others unchanged.

    ``pn`` must match the existing part number. Use ``part_add`` to create a
    part and ``part_replace`` to replace every supplied field.
    """
    return await _call("PATCH", _part_path(kind, pn), fields)


@mcp.tool()
async def part_replace(kind: ResourceKind, pn: str, fields: Payload) -> Payload:
    """Replace a part's fields with a full payload (HTTP PUT).

    Typed resources require their full required field set, as with
    ``part_add``. Use ``part_update`` for a partial change.
    """
    return await _call("PUT", _part_path(kind, pn), fields)


@mcp.tool()
async def part_delete(kind: ResourceKind, pn: str) -> Payload:
    """Delete one part and, for a typed part, its child row."""
    try:
        status, data = await request("DELETE", _part_path(kind, pn))
    except PartslibError as exc:
        return _error(exc)

    if status == 204:
        return {"ok": True, "status": status, "deleted": pn, "resource": kind}
    return _success(status, data)


@mcp.tool()
async def partslib_schema() -> Payload:
    """Return the OpenAPI document describing every endpoint, payload and field."""
    return await _call("GET", "openapi.json")


@mcp.tool()
async def kicad_ping() -> Payload:
    """Check the KiCad HTTP library endpoint and its expected payload keys."""
    return await _call("GET", "kicad-api/v1/")


@mcp.tool()
async def kicad_categories() -> Payload:
    """List the libraries KiCad shows in its Symbol Chooser."""
    return await _call("GET", "kicad-api/v1/categories.json")


@mcp.tool()
async def kicad_category_parts(category_id: str) -> Payload:
    """List the KiCad payload for every part in one category.

    Category ``1`` is resistors, ``2`` is capacitors, ``3`` is
    microcontrollers, ``4`` is generic parts with no type-specific library,
    ``5`` is regulators, ``6`` is inductors and ``7`` is connectors. These are
    the summaries KiCad uses to materialise its symbol cache.
    """
    return await _call(
        "GET",
        f"kicad-api/v1/parts/category/{quote(category_id, safe='')}.json",
    )


@mcp.tool()
async def kicad_part(pn: str) -> Payload:
    """Read the full KiCad payload for one part number."""
    return await _call(
        "GET",
        f"kicad-api/v1/parts/{quote(pn, safe='')}.json",
    )
