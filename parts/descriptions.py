"""Property-derived part descriptions.

A typed part renders its description from its own stored fields, so the
description is deterministic: the same row always renders the same text, and
editing a property edits the text. The plain part has no typed properties, so
:meth:`parts.models.Part.description` falls back to its free-text ``notes``.

A field masked in ``constraints`` (value ``False``) is not part of the part's
substitution contract, so it is left out of the description too: the 0 Ω
resistors mask their tolerance, power and temperature coefficient and render as
``RES 0R 0402 thick film``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from parts.validators.capacitor import format_capacitance
from parts.validators.inductor import format_inductance
from parts.validators.resistor import format_resistance

if TYPE_CHECKING:
    from parts.models import (
        Capacitor,
        Connector,
        Inductor,
        Microcontroller,
        Part,
        Regulator,
        Resistor,
    )

#: Standard chip resistor power ratings, in watts, and the fraction printed for
#: them. A rating within 5 % of one of these prints as the fraction.
_POWER_RATINGS = (
    (0.03125, "1/32"),
    (0.05, "1/20"),
    (0.0625, "1/16"),
    (0.1, "1/10"),
    (0.125, "1/8"),
    (0.25, "1/4"),
    (0.5, "1/2"),
    (1.0, "1"),
    (2.0, "2"),
    (3.0, "3"),
    (5.0, "5"),
    (10.0, "10"),
)

#: Wording for the capacitor types whose dielectric column holds the type
#: rather than a ceramic class.
_CAPACITOR_TYPES = {
    "ELECTROLYTIC": "aluminium electrolytic",
    "TANTALUM": "tantalum",
}


def masked(part: Part, name: str) -> bool:
    """True when ``constraints`` masks ``name`` (``{"name": false}``)."""
    constraints = part.constraints
    if not isinstance(constraints, dict):
        return False

    return constraints.get(name) is False


def format_power(watts: float | None) -> str:
    """``0.0625`` becomes ``"1/16W"``; an odd value stays in watts."""
    if watts is None:
        return ""

    value = float(watts)
    for rating, label in _POWER_RATINGS:
        if abs(value - rating) <= rating * 0.05:
            return f"{label}W"

    return f"{value:g}W"


def describe_resistor(resistor: Resistor) -> str:
    """``RES 10k 1% 1/16W 0402 thick film 100ppm/K``."""
    return _join(
        "RES",
        _resistance(resistor),
        _percent(resistor, "tolerance_pc"),
        _token(resistor, "power_w", format_power),
        _token(resistor, "package", str),
        _token(resistor, "construction", _label),
        _token(resistor, "temperature_coef_ppm", lambda value: f"{value:g}ppm/K"),
    )


def describe_capacitor(capacitor: Capacitor) -> str:
    """``CAP 100nF 100V X7R 10% 0603``, plus ESR etc. when recorded."""
    return _join(
        "CAP",
        _capacitance(capacitor),
        _token(capacitor, "voltage_v", lambda value: f"{value:g}V"),
        _dielectric(capacitor),
        _percent(capacitor, "tolerance_pc"),
        _token(capacitor, "package", str),
        _token(capacitor, "esr_ohm", lambda value: f"ESR {_ohms(value)}"),
        _token(capacitor, "ripple_current_a", lambda value: f"ripple {value:g}A"),
        _token(capacitor, "endurance_hours", lambda value: f"{value}h"),
        _token(capacitor, "height_mm", lambda value: f"{value:g}mm high"),
    )


def describe_inductor(inductor: Inductor) -> str:
    """``IND 2.2uH 20% 2.2A Isat 3A DCR 50.4mΩ SMD 4.0 x 4.0 x 1.8 mm``."""
    return _join(
        "IND",
        _inductance(inductor),
        _percent(inductor, "tolerance_pc"),
        _token(inductor, "current_rated_a", lambda value: f"{value:g}A"),
        _token(inductor, "current_saturation_a", lambda value: f"Isat {value:g}A"),
        _token(inductor, "dcr_ohm", lambda value: f"DCR {_ohms(value)}"),
        _token(inductor, "package", str),
    )


def describe_regulator(regulator: Regulator) -> str:
    """``REG BUCK 2.5-5.5V in 0.6-5.5V out 2A SOT-23-5``."""
    return _join(
        "REG",
        _token(regulator, "topology", str),
        _range(regulator, "input_voltage_min_v", "input_voltage_max_v", "in"),
        _range(regulator, "output_voltage_min_v", "output_voltage_max_v", "out"),
        _token(regulator, "output_current_max_a", lambda value: f"{value:g}A"),
        _token(regulator, "package", str),
    )


def describe_microcontroller(microcontroller: Microcontroller) -> str:
    """``MCU Cortex-M33 180MHz 512KB flash 128KB RAM 52 GPIO LQFP-64``."""
    return _join(
        "MCU",
        _processor(microcontroller),
        _token(microcontroller, "speed_mhz", lambda value: f"{value:g}MHz"),
        _token(
            microcontroller, "program_memory_kb", lambda value: f"{value:g}KB flash"
        ),
        _token(microcontroller, "ram_kb", lambda value: f"{value:g}KB RAM"),
        _token(microcontroller, "gpio_count", lambda value: f"{value} GPIO"),
        _token(microcontroller, "package", str),
    )


def describe_connector(connector: Connector) -> str:
    """``CONN HEADER 3P 2.00mm THT straight 2A 100V PH``."""
    return _join(
        "CONN",
        _token(connector, "family", str),
        _positions(connector),
        _token(connector, "pitch_mm", lambda value: f"{value:.2f}mm"),
        _token(connector, "mounting", str),
        _token(connector, "orientation", _label),
        _token(connector, "current_a", lambda value: f"{value:g}A"),
        _token(connector, "voltage_v", lambda value: f"{value:g}V"),
        _token(connector, "series", str),
    )


def _join(*tokens: str) -> str:
    return " ".join(token for token in tokens if token)


def _token(part: Part, name: str, render: Callable[[Any], str]) -> str:
    """Render one field, unless it is missing or masked in ``constraints``."""
    value = getattr(part, name)

    if masked(part, name) or value is None or value == "":
        return ""

    return render(value)


def _label(value: object) -> str:
    """``CURRENT_SENSE`` becomes ``"current sense"``."""
    return str(value).replace("_", " ").lower()


def _percent(part: Part, name: str) -> str:
    return _token(part, name, lambda value: f"{value:g}%")


def _ohms(value: object) -> str:
    """``0.0504`` becomes ``"50.4mΩ"``; ``4700`` becomes ``"4.7kΩ"``."""
    resistance = float(value)  # type: ignore[arg-type]

    if resistance < 1:
        return f"{resistance * 1000:g}mΩ"

    return f"{format_resistance(resistance)}Ω"


def _resistance(resistor: Resistor) -> str:
    value = resistor.value

    if masked(resistor, "value") or value is None:
        return ""

    if value == 0:
        return "0R"

    return format_resistance(value)


def _capacitance(capacitor: Capacitor) -> str:
    value = capacitor.capacitance_f

    if masked(capacitor, "capacitance_f") or value is None:
        return ""

    dielectric = (capacitor.dielectric or "").upper()

    if dielectric in _CAPACITOR_TYPES:
        # Big can capacitors read best in plain microfarads: 1000uF, not 1mF.
        return f"{round(value * 1e6, 6):g}uF"

    return f"{format_capacitance(value)}F"


def _dielectric(capacitor: Capacitor) -> str:
    value = capacitor.dielectric

    if masked(capacitor, "dielectric") or not value:
        return ""

    return _CAPACITOR_TYPES.get(value.upper(), str(value))


def _inductance(inductor: Inductor) -> str:
    value = inductor.inductance_h

    if masked(inductor, "inductance_h") or value is None:
        return ""

    return f"{format_inductance(value)}H"


def _range(part: Part, low: str, high: str, direction: str) -> str:
    """Render a min-max voltage pair, e.g. ``2.5-5.5V in``."""
    bottom = _token(part, low, lambda value: f"{value:g}")
    top = _token(part, high, lambda value: f"{value:g}")

    if bottom and top:
        if bottom == top:
            return f"{bottom}V {direction}"

        return f"{bottom}-{top}V {direction}"

    single = bottom or top

    return f"{single}V {direction}" if single else ""


def _processor(microcontroller: Microcontroller) -> str:
    value = microcontroller.processor

    if masked(microcontroller, "processor") or not value:
        return ""

    count = microcontroller.processor_count

    if count is not None and count > 1:
        return f"{count}x {value}"

    return value


def _positions(connector: Connector) -> str:
    positions = connector.positions

    if masked(connector, "positions") or not positions:
        return ""

    rows = connector.rows

    if rows and rows > 1:
        return f"{positions}P {rows}x{positions // rows}"

    return f"{positions}P"
