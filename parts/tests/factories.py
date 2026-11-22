"""Shared helpers for the parts tests."""

from typing import Any


def payload(**overrides: Any) -> dict[str, Any]:
    """A valid resistor payload; ``overrides`` replace individual fields."""
    data: dict[str, Any] = {
        "pn": "R-0603-10K-1",
        "mfn": "Yageo",
        "mfn_pn": "RC0603FR-0710KL",
        "value": "10k",
        "datasheet": "https://example.com/rc0603.pdf",
        "description": "10k 1% 0603 resistor",
        "schematic": "Device:R",
        "footprint": "Resistor_SMD:R_0603_1608Metric",
        "source": "https://example.com/buy/rc0603",
        "power_w": 0.1,
        "tolerance_pc": 1.0,
        "temperature_coef_ppm": 100.0,
    }
    data.update(overrides)
    return data
