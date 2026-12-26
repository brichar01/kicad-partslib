from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.test import TestCase

from parts.models import Capacitor, Part, Resistor
from parts.tests.factories import (
    capacitor_payload,
    connector_payload,
    payload,
    regulator_payload,
)
from services import (
    capacitor_service,
    connector_service,
    part_service,
    regulator_service,
    resistor_service,
)
from services.payloads import Payload


class CreatePartTests(TestCase):
    def test_creates_only_a_part_row(self) -> None:
        part = part_service.create_part(
            Payload(
                {
                    "pn": "IC-1",
                    "mfn": "TI",
                    "mfn_pn": "TPS62130",
                    "notes": "Buck converter",
                    "schematic": "Device:Regulator_Switching",
                }
            )
        )

        self.assertEqual(part.pk, "IC-1")
        self.assertTrue(Part.objects.filter(pk="IC-1").exists())
        self.assertFalse(Resistor.objects.exists())
        self.assertFalse(Capacitor.objects.exists())

    def test_only_the_part_number_is_required(self) -> None:
        part = part_service.create_part(Payload({"pn": "CONN-1"}))
        self.assertEqual(part.pn, "CONN-1")
        self.assertEqual(part.mfn, "")

    def test_strips_whitespace(self) -> None:
        part = part_service.create_part(Payload({"pn": " IC-1 ", "mfn": " TI "}))
        self.assertEqual(part.pn, "IC-1")
        self.assertEqual(part.mfn, "TI")

    def test_accepts_a_numeric_value(self) -> None:
        self.assertEqual(
            part_service.create_part(Payload({"pn": "X-1", "value": 42})).value, 42
        )

    def test_rejects_a_capacitance_string_as_value(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            part_service.create_part(Payload({"pn": "X-1", "value": "100n"}))
        self.assertIn("value", ctx.exception.message_dict)

    def test_rejects_a_type_discriminator(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            part_service.create_part(Payload({"pn": "X-1", "type": "resistor"}))
        self.assertIn("type", ctx.exception.message_dict)

    def test_rejects_a_duplicate_part_number(self) -> None:
        part_service.create_part(Payload({"pn": "X-1"}))
        with self.assertRaises(ValidationError) as ctx:
            part_service.create_part(Payload({"pn": "X-1"}))
        self.assertIn("pn", ctx.exception.message_dict)

    def test_rejects_invalid_library_ids(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            part_service.create_part(
                Payload({"pn": "X-1", "schematic": "Device", "footprint": "R_0603"})
            )
        self.assertEqual(set(ctx.exception.message_dict), {"schematic", "footprint"})
        self.assertFalse(Part.objects.exists())


class QueryPartTests(TestCase):
    def setUp(self) -> None:
        part_service.create_part(Payload({"pn": "P-B", "mfn": "TI"}))
        part_service.create_part(Payload({"pn": "P-A", "mfn": "TI"}))
        resistor_service.create_resistor(payload(pn="R-A"))
        capacitor_service.create_capacitor(capacitor_payload(pn="C-A"))

    def test_get_part_returns_a_typed_part_too(self) -> None:
        self.assertEqual(part_service.get_part("R-A").pn, "R-A")
        self.assertEqual(part_service.get_part("C-A").pn, "C-A")

    def test_get_missing_part_raises(self) -> None:
        with self.assertRaises(Part.DoesNotExist):
            part_service.get_part("nope")

    def test_list_parts_is_ordered_by_pn(self) -> None:
        self.assertEqual(
            [part.pn for part in part_service.list_parts()],
            ["C-A", "P-A", "P-B", "R-A"],
        )

    def test_list_parts_filters(self) -> None:
        self.assertEqual(
            [part.pn for part in part_service.list_parts({"mfn": "TI"})], ["P-A", "P-B"]
        )

    def test_part_type_discriminates(self) -> None:
        regulator_service.create_regulator(regulator_payload(pn="U-A"))
        connector_service.create_connector(connector_payload(pn="J-A"))

        self.assertEqual(part_service.part_type(part_service.get_part("P-A")), "part")
        self.assertEqual(
            part_service.part_type(part_service.get_part("R-A")), "resistor"
        )
        self.assertEqual(
            part_service.part_type(part_service.get_part("C-A")), "capacitor"
        )
        self.assertEqual(
            part_service.part_type(part_service.get_part("U-A")), "regulator"
        )
        self.assertEqual(
            part_service.part_type(part_service.get_part("J-A")), "connector"
        )


class FilterPartTests(TestCase):
    def setUp(self) -> None:
        part_service.create_part(Payload({"pn": "P-A", "mfn": "TI"}))
        resistor_service.create_resistor(payload(pn="R-A"))
        capacitor_service.create_capacitor(capacitor_payload(pn="C-A"))

    def test_empty_filter_returns_everything(self) -> None:
        self.assertEqual(
            [part.pn for part in part_service.filter_parts(Payload({}))],
            ["C-A", "P-A", "R-A"],
        )

    def test_filters_by_type(self) -> None:
        self.assertEqual(
            [part.pn for part in part_service.filter_parts(Payload({"type": "part"}))],
            ["P-A"],
        )
        self.assertEqual(
            [
                part.pn
                for part in part_service.filter_parts(Payload({"type": "resistor"}))
            ],
            ["R-A"],
        )
        self.assertEqual(
            [
                part.pn
                for part in part_service.filter_parts(Payload({"type": "capacitor"}))
            ],
            ["C-A"],
        )

    def test_filters_by_regulator_type(self) -> None:
        regulator_service.create_regulator(regulator_payload(pn="U-A"))

        self.assertEqual(
            [
                part.pn
                for part in part_service.filter_parts(Payload({"type": "regulator"}))
            ],
            ["U-A"],
        )
        self.assertEqual(
            [part.pn for part in part_service.filter_parts(Payload({"type": "part"}))],
            ["P-A"],
        )

    def test_filters_by_connector_type(self) -> None:
        connector_service.create_connector(connector_payload(pn="J-A"))

        self.assertEqual(
            [
                part.pn
                for part in part_service.filter_parts(Payload({"type": "connector"}))
            ],
            ["J-A"],
        )
        self.assertEqual(
            [part.pn for part in part_service.filter_parts(Payload({"type": "part"}))],
            ["P-A"],
        )

    def test_filters_by_type_and_field(self) -> None:
        self.assertEqual(
            [
                part.pn
                for part in part_service.filter_parts(
                    Payload({"type": "part", "mfn": "TI"})
                )
            ],
            ["P-A"],
        )

    def test_rejects_an_unknown_type(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            part_service.filter_parts(Payload({"type": "diode"}))
        self.assertIn("type", ctx.exception.message_dict)

    def test_rejects_unknown_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            part_service.filter_parts(Payload({"colour": "blue"}))
        self.assertTrue(any("colour" in message for message in ctx.exception.messages))


class UpdatePartTests(TestCase):
    def setUp(self) -> None:
        part_service.create_part(Payload({"pn": "P-A", "mfn": "TI", "notes": "Buck"}))

    def test_partial_update_only_touches_given_fields(self) -> None:
        part = part_service.update_part("P-A", Payload({"notes": "Buck"}))
        self.assertEqual(part.description(), "Buck")
        self.assertEqual(part.mfn, "TI")

    def test_updates_the_shared_fields_of_a_typed_part(self) -> None:
        resistor_service.create_resistor(payload(pn="R-A", mfn="Yageo"))
        part_service.update_part("R-A", Payload({"mfn": "Vishay"}))
        self.assertEqual(Resistor.objects.get(pk="R-A").mfn, "Vishay")

    def test_rejects_changing_the_part_number(self) -> None:
        with self.assertRaises(ValidationError):
            part_service.update_part("P-A", Payload({"pn": "P-B"}))
        self.assertTrue(Part.objects.filter(pk="P-A").exists())

    def test_invalid_update_does_not_save(self) -> None:
        with self.assertRaises(ValidationError):
            part_service.update_part("P-A", Payload({"schematic": "Device"}))
        self.assertEqual(part_service.get_part("P-A").description(), "Buck")

    def test_update_missing_part_raises(self) -> None:
        with self.assertRaises(Part.DoesNotExist):
            part_service.update_part("nope", Payload({"mfn": "TI"}))


class DeletePartTests(TestCase):
    def test_deletes_an_untyped_part(self) -> None:
        part_service.create_part(Payload({"pn": "P-A"}))
        part_service.delete_part("P-A")
        self.assertFalse(Part.objects.exists())

    def test_deletes_the_typed_child_row_too(self) -> None:
        capacitor_service.create_capacitor(capacitor_payload(pn="C-A"))
        part_service.delete_part("C-A")
        self.assertFalse(Part.objects.exists())
        self.assertFalse(Capacitor.objects.exists())

    def test_delete_missing_part_raises(self) -> None:
        with self.assertRaises(Part.DoesNotExist):
            part_service.delete_part("nope")


class SerializationTests(TestCase):
    def test_part_response_contains_the_shared_fields_and_type(self) -> None:
        part = part_service.create_part(
            Payload(
                {
                    "pn": "P-A",
                    "mfn": "TI",
                    "mfn_pn": "TPS62130",
                    "value": 1.0,
                    "datasheet": "https://example.com/tps62130.pdf",
                    "notes": "Buck converter",
                    "schematic": "Device:Regulator_Switching",
                    "footprint": "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
                    "source": "Digi-Key 296-36166-1-ND",
                }
            )
        )
        self.assertEqual(
            asdict(part_service.part_response(part)),
            {
                "pn": "P-A",
                "type": "part",
                "mfn": "TI",
                "mfn_pn": "TPS62130",
                "value": 1.0,
                "datasheet": "https://example.com/tps62130.pdf",
                "description": "Buck converter",
                "notes": "Buck converter",
                "rule": "LOCKED",
                "constraints": {},
                "schematic": "Device:Regulator_Switching",
                "footprint": "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
                "source": "Digi-Key 296-36166-1-ND",
            },
        )

    def test_typed_part_serializes_its_discriminator(self) -> None:
        resistor = resistor_service.create_resistor(payload(pn="R-A"))
        self.assertEqual(part_service.part_response(resistor).type, "resistor")


class RuleAndConstraintsTests(TestCase):
    def test_a_plain_part_defaults_to_locked(self) -> None:
        part = part_service.create_part(Payload({"pn": "P-1"}))
        self.assertEqual(part.rule, "LOCKED")
        self.assertEqual(part.constraints, {})

    def test_stores_a_constraint_limit(self) -> None:
        part = part_service.create_part(
            Payload({"pn": "P-1", "constraints": {"height_mm": 1.25}})
        )
        self.assertEqual(part.constraints, {"height_mm": 1.25})

    def test_stores_a_mask(self) -> None:
        part = part_service.create_part(
            Payload({"pn": "P-1", "constraints": {"tolerance_pc": False}})
        )
        self.assertEqual(part.constraints, {"tolerance_pc": False})

    def test_rejects_a_constraints_array(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            part_service.create_part(Payload({"pn": "P-1", "constraints": ["x"]}))
        self.assertIn("constraints", ctx.exception.message_dict)

    def test_rejects_a_boolean_limit(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            part_service.create_part(
                Payload({"pn": "P-1", "constraints": {"tolerance_pc": True}})
            )
        self.assertIn("constraints", ctx.exception.message_dict)

    def test_rejects_an_unknown_rule(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            part_service.create_part(Payload({"pn": "P-1", "rule": "MAYBE"}))
        self.assertIn("rule", ctx.exception.message_dict)
