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
        "notes": "100nF 50V X7R 0603 ceramic capacitor",
        "package": "0603",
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
        "notes": "Dual-core Cortex-M33 microcontroller, 150 MHz",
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


def regulator_payload(**overrides: Any) -> Payload:
    """A valid regulator payload; ``overrides`` replace individual fields."""
    data: dict[str, Any] = {
        "pn": "U-TLV62569DBVR",
        "mfn": "Texas Instruments",
        "mfn_pn": "TLV62569DBVR",
        "datasheet": "https://www.ti.com/lit/ds/symlink/tlv62569.pdf",
        "notes": "2A 2.5V-5.5V synchronous buck converter, SOT-23-5",
        "schematic": "Regulator_Switching:TLV62569DBV",
        "footprint": "Package_TO_SOT_SMD:SOT-23-5",
        "topology": "BUCK",
        "input_voltage_min_v": 2.5,
        "input_voltage_max_v": 5.5,
        "output_voltage_min_v": 0.6,
        "output_voltage_max_v": 5.5,
        "output_current_max_a": 2.0,
        "quiescent_current_a": 35e-6,
        "efficiency_pc": 95.0,
        "switching_frequency_hz": 1.5e6,
        "output_count": 1,
        "package": "SOT-23-5",
        "source": "Digi-Key 296-47360-1-ND",
    }
    data.update(overrides)
    return Payload(data)


def inductor_payload(**overrides: Any) -> Payload:
    """A valid inductor payload; ``overrides`` replace individual fields."""
    data: dict[str, Any] = {
        "pn": "L-NRS4018T2R2",
        "mfn": "Taiyo Yuden",
        "mfn_pn": "NRS4018T2R2MDGJ",
        "inductance_h": "2.2u",
        "tolerance_pc": 20.0,
        "current_rated_a": 2.2,
        "current_saturation_a": 3.0,
        "current_temp_rise_a": 2.2,
        "dcr_ohm": 0.0504,
        "self_resonant_frequency_hz": 60e6,
        "operating_temperature_min_c": -25.0,
        "operating_temperature_max_c": 125.0,
        "terminal_count": 2,
        "package": "SMD 4.0 x 4.0 x 1.8 mm",
        "series": "NRS",
        "datasheet": "https://example.com/nrs4018.pdf",
        "notes": "2.2uH 2.2A wire-wound ferrite power inductor",
        "schematic": "Device:L",
        "footprint": "Inductor_SMD:L_4x4_H1.8",
        "source": "Digi-Key 587-2890-1-ND",
    }
    data.update(overrides)
    return Payload(data)


def connector_payload(**overrides: Any) -> Payload:
    """A valid connector payload; ``overrides`` replace individual fields."""
    data: dict[str, Any] = {
        "pn": "3220-10-0300-00",
        "mfn": "CnC Tech",
        "mfn_pn": "3220-10-0300-00",
        "datasheet": "https://www.cnctech.us/pdfs/3220-XX-0300-00_.pdf",
        "notes": "Box header, 10 pin, 1.27 mm pitch, SMT, shrouded, keyed",
        "schematic": "Connector_Generic:Conn_02x05_Odd_Even",
        "footprint": "Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD",
        "source": "Digi-Key 1175-1629-ND",
        "family": "HEADER",
        "positions": 10,
        "rows": 2,
        "levels": 1,
        "pitch_mm": 1.27,
        "mounting": "SMT",
        "orientation": "STRAIGHT",
        "current_a": 1.0,
        "voltage_v": 50.0,
        "contact_finish": "gold",
        "mating_cycles": 500,
        "operating_temperature_min_c": -40.0,
        "operating_temperature_max_c": 105.0,
        "locking": "push-pull",
        "shielded": False,
        "series": "CNC 3220",
        "package": "Box header 2x5, 12.70 x 5.50 x 5.30 mm",
        "mating_pn": "32.30-XX-0101-00",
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
        "notes": "10k 1% 0603 resistor",
        "package": "0603",
        "schematic": "Device:R",
        "footprint": "Resistor_SMD:R_0603_1608Metric",
        "source": "https://example.com/buy/rc0603",
        "power_w": 0.1,
        "tolerance_pc": 1.0,
        "temperature_coef_ppm": 100.0,
    }
    data.update(overrides)
    return Payload(data)
