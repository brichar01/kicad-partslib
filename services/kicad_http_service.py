"""KiCad HTTP part database payloads.

KiCad's HTTP symbol libraries (see the developer docs, "HTTP Libraries") poll a
REST-like API: the root URL lists the endpoint keys, then the library asks for
the categories, the parts in a category, and one detailed part. Every value in
the payload has to be a string, including ids, numbers and booleans.
"""

from __future__ import annotations

from collections.abc import Callable

from parts.models import (
    Capacitor,
    Connector,
    Inductor,
    Microcontroller,
    Part,
    Regulator,
    Resistor,
)
from parts.validators.capacitor import format_capacitance
from parts.validators.inductor import format_inductance
from parts.validators.microcontroller import format_peripherals
from parts.validators.resistor import format_resistance

RESISTOR_CATEGORY_ID = "1"
CAPACITOR_CATEGORY_ID = "2"
MICROCONTROLLER_CATEGORY_ID = "3"
PART_CATEGORY_ID = "4"
REGULATOR_CATEGORY_ID = "5"
INDUCTOR_CATEGORY_ID = "6"
CONNECTOR_CATEGORY_ID = "7"

CATEGORIES: dict[str, dict[str, str]] = {
    RESISTOR_CATEGORY_ID: {
        "name": "Resistors",
        "description": "Resistors from the part library",
    },
    CAPACITOR_CATEGORY_ID: {
        "name": "Capacitors",
        "description": "Capacitors from the part library",
    },
    MICROCONTROLLER_CATEGORY_ID: {
        "name": "Microcontrollers",
        "description": "Microcontrollers from the part library",
    },
    PART_CATEGORY_ID: {
        "name": "Parts",
        "description": "Parts without a type-specific library",
    },
    REGULATOR_CATEGORY_ID: {
        "name": "Regulators",
        "description": "Regulators from the part library",
    },
    INDUCTOR_CATEGORY_ID: {
        "name": "Inductors",
        "description": "Inductors from the part library",
    },
    CONNECTOR_CATEGORY_ID: {
        "name": "Connectors",
        "description": "Connectors from the part library",
    },
}

#: Category id -> loader for the parts belonging to it.
_CATEGORY_PARTS: dict[str, Callable[[], list[Part]]] = {
    RESISTOR_CATEGORY_ID: lambda: list(Resistor.objects.order_by("pn")),
    CAPACITOR_CATEGORY_ID: lambda: list(Capacitor.objects.order_by("pn")),
    MICROCONTROLLER_CATEGORY_ID: lambda: list(Microcontroller.objects.order_by("pn")),
    PART_CATEGORY_ID: lambda: list(
        Part.objects.filter(
            resistor__isnull=True,
            capacitor__isnull=True,
            microcontroller__isnull=True,
            regulator__isnull=True,
            inductor__isnull=True,
            connector__isnull=True,
        ).order_by("pn")
    ),
    REGULATOR_CATEGORY_ID: lambda: list(Regulator.objects.order_by("pn")),
    INDUCTOR_CATEGORY_ID: lambda: list(Inductor.objects.order_by("pn")),
    CONNECTOR_CATEGORY_ID: lambda: list(Connector.objects.order_by("pn")),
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
    return [part_summary(part) for part in loader()]


def part(pn: str) -> dict[str, object] | None:
    resistor = Resistor.objects.filter(pk=pn).first()
    if resistor is not None:
        return part_summary(resistor)

    capacitor = Capacitor.objects.filter(pk=pn).first()
    if capacitor is not None:
        return part_summary(capacitor)

    microcontroller = Microcontroller.objects.filter(pk=pn).first()
    if microcontroller is not None:
        return part_summary(microcontroller)

    regulator = Regulator.objects.filter(pk=pn).first()
    if regulator is not None:
        return part_summary(regulator)

    inductor = Inductor.objects.filter(pk=pn).first()
    if inductor is not None:
        return part_summary(inductor)

    connector = Connector.objects.filter(pk=pn).first()
    if connector is not None:
        return part_summary(connector)

    generic = Part.objects.filter(pk=pn).first()
    if generic is not None:
        return part_summary(generic)

    return None


def part_summary(part: Part) -> dict[str, object]:
    """One entry of ``parts/category/<id>.json``, also served as the detail.

    ``symbolIdStr`` belongs in the summary, not only in the part detail: KiCad
    builds its symbol cache from the category listing and returns those cached
    symbols without asking for ``parts/<id>.json``, so a summary without the
    source symbol id yields symbols that carry the part fields but no body or
    pins.
    """
    return {
        "id": part.pn,
        "name": part.pn,
        "symbolIdStr": part.schematic,
        "description": part.description(),
        "footprint_filters": _footprint_filters(part),
        "fields": _fields(part),
    }


def _footprint_filters(part: Part) -> list[str]:
    return [part.footprint] if part.footprint else []


def _fields(part: Part) -> dict[str, dict[str, str]]:
    """KiCad symbol fields, all values stringified.

    A generic part leaves ``reference`` out, so KiCad keeps the reference
    prefix of the source symbol (``J`` for a connector, ``U`` for an IC, ...)
    instead of the library forcing one prefix on every part in it.
    """
    reference: str | None
    if isinstance(part, Capacitor):
        value = format_capacitance(part.capacitance_f)
        reference = "C"
    elif isinstance(part, Microcontroller):
        value = part.mfn_pn or part.processor
        reference = "U"
    elif isinstance(part, Regulator):
        value = part.mfn_pn or part.pn
        reference = "U"
    elif isinstance(part, Inductor):
        value = format_inductance(part.inductance_h)
        reference = "L"
    elif isinstance(part, Connector):
        value = part.mfn_pn or part.pn
        reference = "J"
    elif isinstance(part, Resistor):
        value = format_resistance(part.value)
        reference = "R"
    else:
        value = part.mfn_pn or part.pn
        reference = None

    fields: dict[str, dict[str, str]] = {
        "footprint": {"value": part.footprint, "visible": "False"},
        "datasheet": {"value": part.datasheet, "visible": "False"},
        "value": {"value": value},
    }
    if reference is not None:
        fields["reference"] = {"value": reference}

    optional: tuple[tuple[str, object], ...] = (
        ("pn", part.pn),
        ("mfn", part.mfn),
        ("mfn_pn", part.mfn_pn),
        ("description", part.description()),
        ("source", part.source),
    )
    if isinstance(part, Capacitor):
        optional += (
            ("voltage_v", part.voltage_v),
            ("tolerance_pc", part.tolerance_pc),
            ("capacitor_type", part.dielectric),
            ("series", part.series),
            ("package", part.package),
            ("esr_ohm", part.esr_ohm),
            ("height_mm", part.height_mm),
            ("ripple_current_a", part.ripple_current_a),
            ("endurance_hours", part.endurance_hours),
            ("operating_temperature_min_c", part.operating_temperature_min_c),
            ("operating_temperature_max_c", part.operating_temperature_max_c),
        )
    elif isinstance(part, Resistor):
        optional += (
            ("power_w", part.power_w),
            ("tolerance_pc", part.tolerance_pc),
            ("temperature_coef_ppm", part.temperature_coef_ppm),
            ("package", part.package),
            ("construction", part.construction),
        )
    elif isinstance(part, Microcontroller):
        optional += (
            ("processor", part.processor),
            ("processor_count", part.processor_count),
            ("speed_mhz", part.speed_mhz),
            ("program_memory_kb", part.program_memory_kb),
            ("ram_kb", part.ram_kb),
            ("uart_count", part.uart_count),
            ("gpio_count", part.gpio_count),
            ("peripherals", format_peripherals(part.peripherals)),
            ("oscillator", part.oscillator),
            ("package", part.package),
        )
    elif isinstance(part, Regulator):
        optional += (
            ("topology", part.topology),
            ("input_voltage_min_v", part.input_voltage_min_v),
            ("input_voltage_max_v", part.input_voltage_max_v),
            ("output_voltage_min_v", part.output_voltage_min_v),
            ("output_voltage_max_v", part.output_voltage_max_v),
            ("output_current_max_a", part.output_current_max_a),
            ("quiescent_current_a", part.quiescent_current_a),
            ("efficiency_pc", part.efficiency_pc),
            ("switching_frequency_hz", part.switching_frequency_hz),
            ("dropout_voltage_v", part.dropout_voltage_v),
            ("output_count", part.output_count),
            ("package", part.package),
        )
    elif isinstance(part, Inductor):
        optional += (
            ("tolerance_pc", part.tolerance_pc),
            ("current_rated_a", part.current_rated_a),
            ("current_saturation_a", part.current_saturation_a),
            ("current_temp_rise_a", part.current_temp_rise_a),
            ("dcr_ohm", part.dcr_ohm),
            ("self_resonant_frequency_hz", part.self_resonant_frequency_hz),
            ("operating_temperature_min_c", part.operating_temperature_min_c),
            ("operating_temperature_max_c", part.operating_temperature_max_c),
            ("terminal_count", part.terminal_count),
            ("package", part.package),
            ("series", part.series),
        )
    elif isinstance(part, Connector):
        optional += (
            ("family", part.family),
            ("positions", part.positions),
            ("rows", part.rows),
            ("levels", part.levels),
            ("pitch_mm", part.pitch_mm),
            ("mounting", part.mounting),
            ("orientation", part.orientation),
            ("current_a", part.current_a),
            ("voltage_v", part.voltage_v),
            ("contact_finish", part.contact_finish),
            ("mating_cycles", part.mating_cycles),
            ("operating_temperature_min_c", part.operating_temperature_min_c),
            ("operating_temperature_max_c", part.operating_temperature_max_c),
            ("wire_gauge_min_awg", part.wire_gauge_min_awg),
            ("wire_gauge_max_awg", part.wire_gauge_max_awg),
            ("wire_termination", part.wire_termination),
            ("locking", part.locking),
            ("shielded", part.shielded),
            ("ip_rating", part.ip_rating),
            ("series", part.series),
            ("package", part.package),
            ("mating_pn", part.mating_pn),
        )

    for name, value in optional:
        if value is None or value == "":
            continue
        fields[name] = {"value": str(value), "visible": "False"}
    return fields
