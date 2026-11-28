"""Shared helpers for the parts tests."""

from typing import Any

from services.payloads import Payload


def capacitor_payload(**overrides: Any) -> Payload:
    """A valid capacitor payload; ``overrides`` replace individual fields."""
    data: dict[str, Any] = {
        "pn": "C-0603-100N-50-X7R-10",
        "mfn": "KEMET",
        "mfn_pn": "C0603C104K5RACTU",
        "capacitance_f": "100n",
        "voltage_v": 50.0,
        "tolerance_pc": 10.0,
        "dielectric": "X7R",
        "series": "KEMET C1002 X7R",
        "datasheet": "https://example.com/c1002.pdf",
        "description": "100nF 50V X7R 0603 ceramic capacitor",
        "schematic": "benri-projects:GENERIC_CAPACITOR",
        "footprint": "",
        "source": "Digi-Key 399-C0603C104K5RACTUCT-ND",
    }
    data.update(overrides)
    return Payload(data)


def microcontroller_payload(**overrides: Any) -> Payload:
    """A valid microcontroller payload; ``overrides`` replace individual fields."""
    data: dict[str, Any] = {
        "pn": "U-LPC55S69-100-LQFP",
        "mfn": "NXP",
        "mfn_pn": "LPC55S69JBD100K",
        "datasheet": "https://example.com/lpc55s69.pdf",
        "description": "Dual-core Cortex-M33 microcontroller, 150 MHz",
        "schematic": "MCU_NXP_LPC:LPC55S69JBD100",
        "footprint": "Package_QFP:LQFP-100_14x14mm_P0.5mm",
        "processor": "ARM Cortex-M33",
        "processor_count": 2,
        "speed_mhz": 150.0,
        "program_memory_kb": 640.0,
        "ram_kb": 320.0,
        "uart_count": 8,
        "gpio_count": 64,
        "peripherals": [
            {"name": "ADC", "count": 1, "precision_bits": 16},
            {"name": "DAC", "count": 1, "precision_bits": 10},
            {"name": "UART", "count": 8},
            {"name": "SPI", "count": 9},
            {"name": "I2C", "count": 8},
        ],
        "oscillator": "internal RC",
        "package": "LQFP-100",
        "source": "Digi-Key 568-LPC55S69JBD100K-ND",
    }
    data.update(overrides)
    return Payload(data)


def payload(**overrides: Any) -> Payload:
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
    return Payload(data)
