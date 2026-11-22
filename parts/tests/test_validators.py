from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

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
