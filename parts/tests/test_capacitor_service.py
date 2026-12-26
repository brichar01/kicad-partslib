from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.test import TestCase

from parts.models import Capacitor, Part
from parts.tests.factories import capacitor_payload
from services import capacitor_service
from services.payloads import Payload


class CreateCapacitorTests(TestCase):
    def test_creates_part_and_capacitor_rows(self) -> None:
        capacitor = capacitor_service.create_capacitor(capacitor_payload())

        self.assertEqual(capacitor.pk, "C-0603-100N-50-X7R-10")
        self.assertTrue(Part.objects.filter(pk="C-0603-100N-50-X7R-10").exists())
        self.assertTrue(Capacitor.objects.filter(pk="C-0603-100N-50-X7R-10").exists())
        self.assertAlmostEqual(capacitor.capacitance_f or 0.0, 100e-9)
        self.assertEqual(capacitor.voltage_v, 50.0)
        self.assertEqual(capacitor.tolerance_pc, 10.0)
        self.assertEqual(capacitor.dielectric, "X7R")

    def test_strips_whitespace(self) -> None:
        capacitor = capacitor_service.create_capacitor(
            capacitor_payload(pn=" C-1 ", mfn=" KEMET ")
        )
        self.assertEqual(capacitor.pn, "C-1")
        self.assertEqual(capacitor.mfn, "KEMET")

    def test_accepts_numeric_capacitance_in_farads(self) -> None:
        capacitor = capacitor_service.create_capacitor(
            capacitor_payload(capacitance_f=4.7e-6)
        )
        self.assertEqual(capacitor.capacitance_f, 4.7e-6)

    def test_accepts_value_alias(self) -> None:
        data = capacitor_payload()
        del data["capacitance_f"]
        data["value"] = "4.7u"

        capacitor = capacitor_service.create_capacitor(data)
        self.assertAlmostEqual(capacitor.capacitance_f or 0.0, 4.7e-6)

    def test_normalizes_the_dielectric(self) -> None:
        capacitor = capacitor_service.create_capacitor(
            capacitor_payload(dielectric=" x7r ")
        )
        self.assertEqual(capacitor.dielectric, "X7R")

    def test_source_is_optional(self) -> None:
        capacitor = capacitor_service.create_capacitor(capacitor_payload(source=""))
        self.assertEqual(capacitor.source, "")

    def test_reports_every_invalid_field_at_once(self) -> None:
        data = capacitor_payload(
            pn="",
            mfn="   ",
            capacitance_f="ten n",
            voltage_v=0,
            tolerance_pc=101,
            dielectric="X9R",
            schematic="benri-projects",
            footprint="C_0603",
        )
        with self.assertRaises(ValidationError) as ctx:
            capacitor_service.create_capacitor(data)

        self.assertEqual(
            set(ctx.exception.message_dict),
            {
                "pn",
                "mfn",
                "capacitance_f",
                "voltage_v",
                "tolerance_pc",
                "dielectric",
                "schematic",
                "footprint",
            },
        )
        self.assertFalse(Part.objects.exists())

    def test_reports_missing_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            capacitor_service.create_capacitor(Payload({"pn": "only-pn"}))

        missing = set(ctx.exception.message_dict)
        self.assertIn("mfn", missing)
        self.assertIn("voltage_v", missing)
        self.assertIn("tolerance_pc", missing)

    def test_rejects_duplicate_part_number(self) -> None:
        capacitor_service.create_capacitor(capacitor_payload())
        with self.assertRaises(ValidationError) as ctx:
            capacitor_service.create_capacitor(capacitor_payload())
        self.assertIn("pn", ctx.exception.message_dict)

    def test_rejects_non_numeric_numbers(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            capacitor_service.create_capacitor(capacitor_payload(voltage_v="50"))
        self.assertIn("voltage_v", ctx.exception.message_dict)


class QueryCapacitorTests(TestCase):
    def setUp(self) -> None:
        capacitor_service.create_capacitor(
            capacitor_payload(pn="C-B", capacitance_f="1u")
        )
        capacitor_service.create_capacitor(
            capacitor_payload(pn="C-A", capacitance_f="2.2u")
        )

    def test_get_capacitor(self) -> None:
        self.assertEqual(capacitor_service.get_capacitor("C-A").pn, "C-A")

    def test_get_missing_capacitor_raises(self) -> None:
        with self.assertRaises(Capacitor.DoesNotExist):
            capacitor_service.get_capacitor("nope")

    def test_list_capacitors_is_ordered_by_pn(self) -> None:
        self.assertEqual(
            [c.pn for c in capacitor_service.list_capacitors()], ["C-A", "C-B"]
        )

    def test_list_capacitors_filters(self) -> None:
        self.assertEqual(
            [c.pn for c in capacitor_service.list_capacitors({"dielectric": "X7R"})],
            ["C-A", "C-B"],
        )
        self.assertEqual(capacitor_service.list_capacitors({"dielectric": "C0G"}), [])


class UpdateCapacitorTests(TestCase):
    def setUp(self) -> None:
        capacitor_service.create_capacitor(capacitor_payload())

    def test_partial_update_only_touches_given_fields(self) -> None:
        capacitor = capacitor_service.update_capacitor(
            "C-0603-100N-50-X7R-10", Payload({"capacitance_f": "4.7u"})
        )
        self.assertAlmostEqual(capacitor.capacitance_f or 0.0, 4.7e-6)
        self.assertEqual(capacitor.mfn, "KEMET")
        stored = Capacitor.objects.get(pk="C-0603-100N-50-X7R-10")
        self.assertAlmostEqual(stored.capacitance_f or 0.0, 4.7e-6)

    def test_invalid_update_does_not_save(self) -> None:
        with self.assertRaises(ValidationError):
            capacitor_service.update_capacitor(
                "C-0603-100N-50-X7R-10", Payload({"dielectric": "X9R", "mfn": ""})
            )
        self.assertEqual(
            capacitor_service.get_capacitor("C-0603-100N-50-X7R-10").mfn,
            "KEMET",
        )

    def test_full_update_requires_all_fields(self) -> None:
        with self.assertRaises(ValidationError):
            capacitor_service.update_capacitor(
                "C-0603-100N-50-X7R-10",
                Payload({"pn": "C-0603-100N-50-X7R-10"}),
                partial=False,
            )

    def test_update_missing_capacitor_raises(self) -> None:
        with self.assertRaises(Capacitor.DoesNotExist):
            capacitor_service.update_capacitor("nope", Payload({"capacitance_f": "1u"}))


class DeleteCapacitorTests(TestCase):
    def test_deletes_both_rows(self) -> None:
        capacitor_service.create_capacitor(capacitor_payload())
        capacitor_service.delete_capacitor("C-0603-100N-50-X7R-10")
        self.assertFalse(Capacitor.objects.exists())
        self.assertFalse(Part.objects.exists())

    def test_delete_missing_capacitor_raises(self) -> None:
        with self.assertRaises(Capacitor.DoesNotExist):
            capacitor_service.delete_capacitor("nope")


class FilterCapacitorTests(TestCase):
    def setUp(self) -> None:
        capacitor_service.create_capacitor(
            capacitor_payload(pn="C-A", capacitance_f="1u")
        )
        capacitor_service.create_capacitor(
            capacitor_payload(
                pn="C-B",
                capacitance_f="2.2u",
                mfn="Murata",
                voltage_v=25.0,
                tolerance_pc=5.0,
                dielectric="C0G",
                series="GRM",
            )
        )

    def test_empty_filter_returns_everything(self) -> None:
        self.assertEqual(
            [c.pn for c in capacitor_service.filter_capacitors(Payload({}))],
            ["C-A", "C-B"],
        )

    def test_filters_by_capacitance(self) -> None:
        self.assertEqual(
            [
                c.pn
                for c in capacitor_service.filter_capacitors(
                    Payload({"capacitance_f": "2.2u"})
                )
            ],
            ["C-B"],
        )

    def test_filters_by_multiple_fields(self) -> None:
        self.assertEqual(
            [
                c.pn
                for c in capacitor_service.filter_capacitors(
                    Payload({"mfn": "Murata", "dielectric": "C0G"})
                )
            ],
            ["C-B"],
        )

    def test_filters_by_number(self) -> None:
        self.assertEqual(
            [
                c.pn
                for c in capacitor_service.filter_capacitors(
                    Payload({"tolerance_pc": 5.0})
                )
            ],
            ["C-B"],
        )

    def test_no_match_returns_empty_list(self) -> None:
        self.assertEqual(
            capacitor_service.filter_capacitors(Payload({"pn": "nope"})), []
        )

    def test_rejects_unknown_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            capacitor_service.filter_capacitors(Payload({"colour": "blue", "foo": 1}))
        messages = ctx.exception.messages
        self.assertTrue(any("colour" in message for message in messages))
        self.assertTrue(any("foo" in message for message in messages))

    def test_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            capacitor_service.filter_capacitors(
                Payload({"capacitance_f": "ten n", "voltage_v": 0})
            )
        self.assertEqual(
            set(ctx.exception.message_dict), {"capacitance_f", "voltage_v"}
        )


class SerializationTests(TestCase):
    def test_capacitor_response_contains_all_fields(self) -> None:
        capacitor = capacitor_service.create_capacitor(capacitor_payload())
        data = asdict(capacitor_service.capacitor_response(capacitor))
        self.assertAlmostEqual(data.pop("capacitance_f"), 100e-9)
        self.assertEqual(
            data,
            {
                "pn": "C-0603-100N-50-X7R-10",
                "mfn": "KEMET",
                "mfn_pn": "C0603C104K5RACTU",
                "voltage_v": 50.0,
                "tolerance_pc": 10.0,
                "dielectric": "X7R",
                "series": "KEMET C1002 X7R",
                "package": "0603",
                "esr_ohm": None,
                "height_mm": None,
                "ripple_current_a": None,
                "endurance_hours": None,
                "operating_temperature_min_c": None,
                "operating_temperature_max_c": None,
                "datasheet": "https://example.com/c1002.pdf",
                "description": "CAP 100nF 50V X7R 10% 0603",
                "notes": "100nF 50V X7R 0603 ceramic capacitor",
                "rule": "SPEC_OK",
                "constraints": {},
                "schematic": "benri-projects:GENERIC_CAPACITOR",
                "footprint": "",
                "source": "Digi-Key 399-C0603C104K5RACTUCT-ND",
            },
        )


class RuleTests(TestCase):
    def test_ceramics_default_to_spec_ok(self) -> None:
        capacitor = capacitor_service.create_capacitor(capacitor_payload())
        self.assertEqual(capacitor.rule, "SPEC_OK")

    def test_electrolytics_default_to_locked(self) -> None:
        capacitor = capacitor_service.create_capacitor(
            capacitor_payload(
                pn="C-D6.3L5.5-100U-50-ELEC-20",
                dielectric="ELECTROLYTIC",
                capacitance_f="100u",
            )
        )
        self.assertEqual(capacitor.rule, "LOCKED")

    def test_rejects_an_esr_of_zero(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            capacitor_service.create_capacitor(capacitor_payload(esr_ohm=0.0))
        self.assertIn("esr_ohm", ctx.exception.message_dict)

    def test_rejects_a_max_temperature_below_the_minimum(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            capacitor_service.create_capacitor(
                capacitor_payload(
                    operating_temperature_min_c=105.0,
                    operating_temperature_max_c=85.0,
                )
            )
        self.assertIn("operating_temperature_max_c", ctx.exception.message_dict)
