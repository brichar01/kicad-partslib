"""KiCad HTTP part database payloads.

KiCad's HTTP symbol libraries (see the developer docs, "HTTP Libraries") poll a
REST-like API: the root URL lists the endpoint keys, then the library asks for
the categories, the parts in a category, and one detailed part. Every value in
the payload has to be a string, including ids, numbers and booleans.

Category ``1`` is the resistor library.
"""

from __future__ import annotations

from collections.abc import Callable

from parts.models import Resistor
from parts.validators.resistor import format_resistance

RESISTOR_CATEGORY_ID = "1"

CATEGORIES: dict[str, dict[str, str]] = {
    RESISTOR_CATEGORY_ID: {
        "name": "Resistors",
        "description": "Resistors from the part library",
    },
}

#: Category id -> loader for the parts belonging to it.
_CATEGORY_PARTS: dict[str, Callable[[], list[Resistor]]] = {
    RESISTOR_CATEGORY_ID: lambda: list(Resistor.objects.order_by("pn")),
}


def api_root() -> dict[str, str]:
    """The keys KiCad validates on ``{root-url}/{api-version}/``."""
    return {"categories": "", "parts": ""}


def categories() -> list[dict[str, str]]:
    """The categories KiCad shows as libraries in the Symbol Chooser."""
    return [
        {
            "id": category_id,
            "name": category["name"],
            "description": category["description"],
        }
        for category_id, category in CATEGORIES.items()
    ]


def parts_in_category(category_id: str) -> list[dict[str, object]] | None:
    """Part summaries for a category, or ``None`` if the category is unknown."""
    loader = _CATEGORY_PARTS.get(category_id)
    if loader is None:
        return None
    return [part_summary(resistor) for resistor in loader()]


def part(pn: str) -> dict[str, object] | None:
    """Detailed part payload, or ``None`` when the part number is unknown."""
    resistor = Resistor.objects.filter(pk=pn).first()
    if resistor is None:
        return None
    return part_detail(resistor)


def part_summary(resistor: Resistor) -> dict[str, object]:
    """One entry of ``parts/category/<id>.json``.

    ``symbolIdStr`` belongs in the summary, not only in the part detail: KiCad
    builds its symbol cache from the category listing and returns those cached
    symbols without asking for ``parts/<id>.json``, so a summary without the
    source symbol id yields symbols that carry the part fields but no body or
    pins.
    """
    return {
        "id": resistor.pn,
        "name": resistor.pn,
        "symbolIdStr": resistor.schematic,
        "description": resistor.description,
        "footprint_filters": _footprint_filters(resistor),
        "fields": _fields(resistor),
    }


def part_detail(resistor: Resistor) -> dict[str, object]:
    """The ``parts/<id>.json`` payload for one resistor."""
    return {
        "id": resistor.pn,
        "name": resistor.pn,
        "symbolIdStr": resistor.schematic,
        "description": resistor.description,
        "footprint_filters": _footprint_filters(resistor),
        "fields": _fields(resistor),
    }


def _footprint_filters(resistor: Resistor) -> list[str]:
    return [resistor.footprint] if resistor.footprint else []


def _fields(resistor: Resistor) -> dict[str, dict[str, str]]:
    """KiCad symbol fields, all values stringified."""
    fields: dict[str, dict[str, str]] = {
        "footprint": {"value": resistor.footprint, "visible": "False"},
        "datasheet": {"value": resistor.datasheet, "visible": "False"},
        "value": {"value": format_resistance(resistor.value)},
        "reference": {"value": "R"},
    }
    optional: tuple[tuple[str, object], ...] = (
        ("pn", resistor.pn),
        ("mfn", resistor.mfn),
        ("mfn_pn", resistor.mfn_pn),
        ("description", resistor.description),
        ("power_w", resistor.power_w),
        ("tolerance_pc", resistor.tolerance_pc),
        ("temperature_coef_ppm", resistor.temperature_coef_ppm),
        ("source", resistor.source),
    )
    for name, value in optional:
        if value is None or value == "":
            continue
        fields[name] = {"value": str(value), "visible": "False"}
    return fields
