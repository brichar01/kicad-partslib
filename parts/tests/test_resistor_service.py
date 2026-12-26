from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.test import TestCase

from parts.models import Part, Resistor
from parts.tests.factories import payload
from services import resistor_service
from services.payloads import Payload


class CreateResistorTests(TestCase):
    def test_creates_part_and_resistor_rows(self) -> None:
        resistor = resistor_service.create_resistor(payload())

        self.assertEqual(resistor.pk, "R-0603-10K-1")
        self.assertTrue(Part.objects.filter(pk="R-0603-10K-1").exists())
        self.assertTrue(Resistor.objects.filter(pk="R-0603-10K-1").exists())
        self.assertEqual(resistor.value, 10_000.0)
        self.assertEqual(resistor.power_w, 0.1)
        self.assertEqual(resistor.tolerance_pc, 1.0)
        self.assertEqual(resistor.temperature_coef_ppm, 100.0)

    def test_strips_whitespace(self) -> None:
        resistor = resistor_service.create_resistor(payload(pn=" PN-1 ", mfn=" Yageo "))
        self.assertEqual(resistor.pn, "PN-1")
        self.assertEqual(resistor.mfn, "Yageo")

    def test_accepts_numeric_value_without_suffix(self) -> None:
        resistor = resistor_service.create_resistor(payload(value="330"))
        self.assertEqual(resistor.value, 330.0)

    def test_source_is_optional(self) -> None:
        data = payload(source="")
        resistor = resistor_service.create_resistor(data)
        self.assertEqual(resistor.source, "")

    def test_reports_every_invalid_field_at_once(self) -> None:
        data = payload(
            pn="",
            mfn="   ",
            value="ten k",
            schematic="Device",
            footprint="R_0603",
            power_w=0,
            tolerance_pc=11,
            temperature_coef_ppm=-1,
        )
        with self.assertRaises(ValidationError) as ctx:
            resistor_service.create_resistor(data)

        self.assertEqual(
            set(ctx.exception.message_dict),
            {
                "pn",
                "mfn",
                "value",
                "schematic",
                "footprint",
                "power_w",
                "tolerance_pc",
                "temperature_coef_ppm",
            },
        )
        self.assertFalse(Part.objects.exists())

    def test_reports_missing_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            resistor_service.create_resistor(Payload({"pn": "only-pn"}))

        missing = set(ctx.exception.message_dict)
        self.assertIn("mfn", missing)
        self.assertIn("value", missing)
        self.assertIn("power_w", missing)

    def test_rejects_duplicate_part_number(self) -> None:
        resistor_service.create_resistor(payload())
        with self.assertRaises(ValidationError) as ctx:
            resistor_service.create_resistor(payload())
        self.assertIn("pn", ctx.exception.message_dict)

    def test_rejects_non_numeric_numbers(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            resistor_service.create_resistor(payload(power_w="0.1"))
        self.assertIn("power_w", ctx.exception.message_dict)


class QueryResistorTests(TestCase):
    def setUp(self) -> None:
        resistor_service.create_resistor(payload(pn="R-B", value="1k"))
        resistor_service.create_resistor(payload(pn="R-A", value="2.2k"))

    def test_get_resistor(self) -> None:
        self.assertEqual(resistor_service.get_resistor("R-A").pn, "R-A")

    def test_get_missing_resistor_raises(self) -> None:
        with self.assertRaises(Resistor.DoesNotExist):
            resistor_service.get_resistor("nope")

    def test_list_resistors_is_ordered_by_pn(self) -> None:
        self.assertEqual(
            [r.pn for r in resistor_service.list_resistors()], ["R-A", "R-B"]
        )

    def test_list_resistors_filters(self) -> None:
        self.assertEqual(
            [r.pn for r in resistor_service.list_resistors({"schematic": "Device:R"})],
            ["R-A", "R-B"],
        )
        self.assertEqual(resistor_service.list_resistors({"schematic": "Device:C"}), [])


class UpdateResistorTests(TestCase):
    def setUp(self) -> None:
        resistor_service.create_resistor(payload())

    def test_partial_update_only_touches_given_fields(self) -> None:
        resistor = resistor_service.update_resistor(
            "R-0603-10K-1", Payload({"value": "4.7k"})
        )
        self.assertEqual(resistor.value, 4700.0)
        self.assertEqual(resistor.mfn, "Yageo")
        self.assertEqual(Resistor.objects.get(pk="R-0603-10K-1").value, 4700.0)

    def test_invalid_update_does_not_save(self) -> None:
        with self.assertRaises(ValidationError):
            resistor_service.update_resistor(
                "R-0603-10K-1", Payload({"value": "1G", "mfn": ""})
            )
        self.assertEqual(
            resistor_service.get_resistor("R-0603-10K-1").mfn,
            "Yageo",
        )

    def test_full_update_requires_all_fields(self) -> None:
        with self.assertRaises(ValidationError):
            resistor_service.update_resistor(
                "R-0603-10K-1", Payload({"pn": "R-0603-10K-1"}), partial=False
            )

    def test_update_missing_resistor_raises(self) -> None:
        with self.assertRaises(Resistor.DoesNotExist):
            resistor_service.update_resistor("nope", Payload({"value": "1k"}))


class DeleteResistorTests(TestCase):
    def test_deletes_both_rows(self) -> None:
        resistor_service.create_resistor(payload())
        resistor_service.delete_resistor("R-0603-10K-1")
        self.assertFalse(Resistor.objects.exists())
        self.assertFalse(Part.objects.exists())

    def test_delete_missing_resistor_raises(self) -> None:
        with self.assertRaises(Resistor.DoesNotExist):
            resistor_service.delete_resistor("nope")


class FilterResistorTests(TestCase):
    def setUp(self) -> None:
        resistor_service.create_resistor(payload(pn="R-A", value="1k"))
        resistor_service.create_resistor(
            payload(
                pn="R-B",
                value="2.2k",
                mfn="Vishay",
                power_w=0.25,
                tolerance_pc=5.0,
                temperature_coef_ppm=200.0,
                schematic="Device:R_Small",
            )
        )

    def test_empty_filter_returns_everything(self) -> None:
        self.assertEqual(
            [r.pn for r in resistor_service.filter_resistors(Payload({}))],
            ["R-A", "R-B"],
        )

    def test_filters_by_value_in_ohms(self) -> None:
        self.assertEqual(
            [
                r.pn
                for r in resistor_service.filter_resistors(Payload({"value": "2.2k"}))
            ],
            ["R-B"],
        )

    def test_filters_by_multiple_fields(self) -> None:
        self.assertEqual(
            [
                r.pn
                for r in resistor_service.filter_resistors(
                    Payload({"mfn": "Vishay", "schematic": "Device:R_Small"})
                )
            ],
            ["R-B"],
        )

    def test_filters_by_number(self) -> None:
        self.assertEqual(
            [
                r.pn
                for r in resistor_service.filter_resistors(
                    Payload({"tolerance_pc": 5.0})
                )
            ],
            ["R-B"],
        )

    def test_no_match_returns_empty_list(self) -> None:
        self.assertEqual(resistor_service.filter_resistors(Payload({"pn": "nope"})), [])

    def test_rejects_unknown_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            resistor_service.filter_resistors(Payload({"colour": "blue", "foo": 1}))
        messages = ctx.exception.messages
        self.assertTrue(any("colour" in message for message in messages))
        self.assertTrue(any("foo" in message for message in messages))

    def test_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            resistor_service.filter_resistors(Payload({"value": "ten k", "power_w": 0}))
        self.assertEqual(set(ctx.exception.message_dict), {"value", "power_w"})


class SerializationTests(TestCase):
    def test_resistor_response_contains_all_fields(self) -> None:
        resistor = resistor_service.create_resistor(payload())
        self.assertEqual(
            asdict(resistor_service.resistor_response(resistor)),
            {
                "pn": "R-0603-10K-1",
                "mfn": "Yageo",
                "mfn_pn": "RC0603FR-0710KL",
                "value": 10_000.0,
                "datasheet": "https://example.com/rc0603.pdf",
                "description": "RES 10k 1% 1/10W 0603 thick film 100ppm/K",
                "notes": "10k 1% 0603 resistor",
                "rule": "SPEC_OK",
                "constraints": {},
                "schematic": "Device:R",
                "footprint": "Resistor_SMD:R_0603_1608Metric",
                "source": "https://example.com/buy/rc0603",
                "power_w": 0.1,
                "tolerance_pc": 1.0,
                "temperature_coef_ppm": 100.0,
                "package": "0603",
                "construction": "THICK_FILM",
            },
        )


class RuleTests(TestCase):
    def test_thick_film_defaults_to_spec_ok(self) -> None:
        resistor = resistor_service.create_resistor(payload())
        self.assertEqual(resistor.rule, "SPEC_OK")

    def test_other_constructions_default_to_locked(self) -> None:
        resistor = resistor_service.create_resistor(
            payload(construction="CURRENT_SENSE")
        )
        self.assertEqual(resistor.rule, "LOCKED")

    def test_an_explicit_rule_wins(self) -> None:
        resistor = resistor_service.create_resistor(payload(rule="LOCKED"))
        self.assertEqual(resistor.rule, "LOCKED")

    def test_rejects_an_unknown_rule(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            resistor_service.create_resistor(payload(rule="MAYBE"))
        self.assertIn("rule", ctx.exception.message_dict)

    def test_accepts_a_lower_case_construction(self) -> None:
        resistor = resistor_service.create_resistor(payload(construction="thin_film"))
        self.assertEqual(resistor.construction, "THIN_FILM")

    def test_rejects_an_unknown_construction(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            resistor_service.create_resistor(payload(construction="CARBON"))
        self.assertIn("construction", ctx.exception.message_dict)
