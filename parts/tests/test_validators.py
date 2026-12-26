from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from parts.validators import capacitor as capacitor_validators
from parts.validators import microcontroller as microcontroller_validators
from parts.validators import part as part_validators
from parts.validators import resistor as resistor_validators


class NonEmptyStringTests(SimpleTestCase):
    def test_accepts_text(self) -> None:
        part_validators.non_empty_string_validator("Yageo")

    def test_rejects_empty_and_blank_strings(self) -> None:
        for value in ("", "   ", "\n\t"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                part_validators.non_empty_string_validator(value)

    def test_rejects_non_strings(self) -> None:
        for value in (None, 1, ["pn"]):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                part_validators.non_empty_string_validator(value)


class ResistorValueTests(SimpleTestCase):
    def test_accepts_documented_examples(self) -> None:
        for value in ("0", "3.3", "330", "10k", "1M"):
            with self.subTest(value=value):
                resistor_validators.resistor_value_validator(value)

    def test_accepts_uppercase_k_and_surrounding_whitespace(self) -> None:
        for value in ("10K", " 4.7k ", "0.5M"):
            with self.subTest(value=value):
                resistor_validators.resistor_value_validator(value)

    def test_rejects_malformed_values(self) -> None:
        for value in (
            "",
            "k",
            "k10",
            "10 k",
            "10kk",
            "1G",
            "abc",
            "3.3.3",
            "-1k",
            "1e3",
        ):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                resistor_validators.resistor_value_validator(value)

    def test_rejects_non_strings(self) -> None:
        for value in (None, 330, 3.3):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                resistor_validators.resistor_value_validator(value)

    def test_parses_to_ohms(self) -> None:
        expected = {
            "0": 0.0,
            "3.3": 3.3,
            "330": 330.0,
            "10k": 10_000.0,
            "1M": 1_000_000.0,
        }
        for value, ohms in expected.items():
            with self.subTest(value=value):
                self.assertEqual(resistor_validators.parse_resistance(value), ohms)

    def test_parse_rejects_malformed_values(self) -> None:
        with self.assertRaises(ValidationError):
            resistor_validators.parse_resistance("ten k")

    def test_format_round_trips(self) -> None:
        expected = {
            0.0: "0",
            3.3: "3.3",
            330.0: "330",
            10_000.0: "10k",
            1_000_000.0: "1M",
        }
        for ohms, text in expected.items():
            with self.subTest(ohms=ohms):
                self.assertEqual(resistor_validators.format_resistance(ohms), text)
                self.assertEqual(resistor_validators.parse_resistance(text), ohms)

    def test_format_handles_missing_values(self) -> None:
        self.assertEqual(resistor_validators.format_resistance(None), "")


class CapacitorValueTests(SimpleTestCase):
    def test_accepts_documented_examples(self) -> None:
        for value in ("100p", "4.7n", "100n", "1u", "0.1uF"):
            with self.subTest(value=value):
                capacitor_validators.capacitance_value_validator(value)

    def test_rejects_malformed_values(self) -> None:
        for value in ("", "n", "n100", "100 n", "100nn", "ten n", "-1u"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                capacitor_validators.capacitance_value_validator(value)

    def test_rejects_non_strings(self) -> None:
        for value in (None, 100, 1e-7):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                capacitor_validators.capacitance_value_validator(value)

    def test_parses_to_farads(self) -> None:
        expected = {
            "100p": 100e-12,
            "4.7n": 4.7e-9,
            "100n": 100e-9,
            "1u": 1e-6,
            "0.1uF": 0.1e-6,
        }
        for value, farads in expected.items():
            with self.subTest(value=value):
                self.assertAlmostEqual(
                    capacitor_validators.parse_capacitance(value), farads
                )

    def test_format_round_trips(self) -> None:
        expected = {
            100e-12: "100p",
            4.7e-9: "4.7n",
            100e-9: "100n",
            4.7e-6: "4.7u",
        }
        for farads, text in expected.items():
            with self.subTest(farads=farads):
                self.assertEqual(capacitor_validators.format_capacitance(farads), text)
                self.assertAlmostEqual(
                    capacitor_validators.parse_capacitance(text), farads
                )

    def test_format_handles_missing_values(self) -> None:
        self.assertEqual(capacitor_validators.format_capacitance(None), "")

    def test_capacitance_code(self) -> None:
        expected = {100e-9: "100N", 4.7e-6: "4U7", 10e-12: "10P"}
        for farads, code in expected.items():
            with self.subTest(farads=farads):
                self.assertEqual(capacitor_validators.capacitance_code(farads), code)

    def test_capacitance_bounds(self) -> None:
        for value in (1e-12, 100e-9, 1):
            with self.subTest(value=value):
                capacitor_validators.capacitance_f_validator(value)
        for value in (0, -1e-9, 1.01, "100n", None, True):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                capacitor_validators.capacitance_f_validator(value)

    def test_voltage_bounds(self) -> None:
        for value in (1, 50, 10_000):
            with self.subTest(value=value):
                capacitor_validators.voltage_v_validator(value)
        for value in (0, -1, 10_001, "50", None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                capacitor_validators.voltage_v_validator(value)

    def test_dielectric_names(self) -> None:
        for value in ("C0G", "X7R", " x5r ", "electrolytic", "TANTALUM"):
            with self.subTest(value=value):
                capacitor_validators.dielectric_validator(value)
        for value in ("X9R", "", None, 7):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                capacitor_validators.dielectric_validator(value)


class MicrocontrollerValidatorTests(SimpleTestCase):
    def test_text_fields_accept_names(self) -> None:
        microcontroller_validators.processor_validator("ARM Cortex-M33")
        microcontroller_validators.oscillator_validator("external crystal")
        microcontroller_validators.package_validator("LQFP-64")

    def test_text_fields_reject_blank_and_non_strings(self) -> None:
        for validator in (
            microcontroller_validators.processor_validator,
            microcontroller_validators.oscillator_validator,
            microcontroller_validators.package_validator,
        ):
            for value in ("", "   ", None, 32):
                with (
                    self.subTest(validator=validator.__name__, value=value),
                    self.assertRaises(ValidationError),
                ):
                    validator(value)

    def test_processor_count_bounds(self) -> None:
        for value in (1, 2, 16):
            with self.subTest(value=value):
                microcontroller_validators.processor_count_validator(value)
        for value in (0, 17, 1.5, "2", None, True):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                microcontroller_validators.processor_count_validator(value)

    def test_speed_bounds(self) -> None:
        for value in (0.001, 150, 5000):
            with self.subTest(value=value):
                microcontroller_validators.speed_mhz_validator(value)
        for value in (0, -1, 5001, "150", None, True):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                microcontroller_validators.speed_mhz_validator(value)

    def test_memory_bounds(self) -> None:
        for value in (1, 640, 1_000_000):
            with self.subTest(value=value):
                microcontroller_validators.program_memory_kb_validator(value)
                microcontroller_validators.ram_kb_validator(value)
        for value in (0, 1_000_001, "640", None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                microcontroller_validators.program_memory_kb_validator(value)
                microcontroller_validators.ram_kb_validator(value)

    def test_uart_bounds(self) -> None:
        for value in (0, 8, 64):
            with self.subTest(value=value):
                microcontroller_validators.uart_count_validator(value)
        for value in (-1, 65, 1.5, "8", None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                microcontroller_validators.uart_count_validator(value)

    def test_gpio_bounds(self) -> None:
        for value in (0, 64, 2048):
            with self.subTest(value=value):
                microcontroller_validators.gpio_count_validator(value)
        for value in (-1, 2049, 1.5, "64", None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                microcontroller_validators.gpio_count_validator(value)

    def test_peripherals_are_normalized(self) -> None:
        cleaned = microcontroller_validators.clean_peripherals(
            [
                {"name": " ADC ", "count": 1.0, "precision_bits": 16.0},
                {"name": "UART", "count": 2},
            ]
        )
        self.assertEqual(
            cleaned,
            [
                {"name": "ADC", "count": 1, "precision_bits": 16},
                {"name": "UART", "count": 2},
            ],
        )

    def test_adc_and_dac_require_precision(self) -> None:
        for name in ("ADC", "DAC", "adc"):
            with (
                self.subTest(name=name),
                self.assertRaises(ValidationError),
            ):
                microcontroller_validators.clean_peripherals(
                    [{"name": name, "count": 1}]
                )

    def test_rejects_malformed_peripheral_arrays(self) -> None:
        for value in (
            "ADC",
            {"name": "ADC"},
            None,
            ["ADC"],
            [{"name": "", "count": 1}],
            [{"name": "UART", "count": 0}],
            [{"name": "UART", "count": 1.5}],
            [{"name": "UART", "count": 1, "precision_bits": 8}],
            [{"name": "UART", "count": 1, "channels": 4}],
        ):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                microcontroller_validators.clean_peripherals(value)

    def test_formats_peripherals_for_kicad(self) -> None:
        self.assertEqual(
            microcontroller_validators.format_peripherals(
                [
                    {"name": "ADC", "count": 1, "precision_bits": 16},
                    {"name": "UART", "count": 8},
                ]
            ),
            "1x ADC (16-bit), 8x UART",
        )
        self.assertEqual(microcontroller_validators.format_peripherals(None), "")


class KiCadLibraryIdTests(SimpleTestCase):
    def test_accepts_library_part_ids(self) -> None:
        for value in (
            "Device:R",
            "Resistors:ResistorName",
            "Resistor_SMD:R_0603_1608Metric",
            "MyLib:Part-1.2+3",
        ):
            with self.subTest(value=value):
                part_validators.kicad_library_id_validator(value)

    def test_tolerates_surrounding_whitespace(self) -> None:
        part_validators.kicad_library_id_validator("  Device:R\t")

    def test_rejects_malformed_ids(self) -> None:
        for value in (
            "",
            "Device",
            "Device:",
            ":R",
            "Device:R:S",
            "Device R",
            "Device :R",
        ):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                part_validators.kicad_library_id_validator(value)

    def test_rejects_non_strings(self) -> None:
        for value in (None, 42):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                part_validators.kicad_library_id_validator(value)


class NumericRangeTests(SimpleTestCase):
    def test_power_bounds(self) -> None:
        for value in (0.001, 0.1, 100):
            with self.subTest(value=value):
                resistor_validators.power_w_validator(value)
        for value in (0, -1, 100.01, "0.1", None, True):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                resistor_validators.power_w_validator(value)

    def test_tolerance_bounds(self) -> None:
        for value in (0.01, 1, 10):
            with self.subTest(value=value):
                resistor_validators.tolerance_pc_validator(value)
        for value in (0, -1, 10.01, "1", None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                resistor_validators.tolerance_pc_validator(value)

    def test_temperature_coefficient_bounds(self) -> None:
        for value in (1, 25, 3900):
            with self.subTest(value=value):
                resistor_validators.temperature_coef_ppm_validator(value)
        for value in (0, -50, "25", None):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                resistor_validators.temperature_coef_ppm_validator(value)
