from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.test import TestCase

from parts.models import Part, Regulator
from parts.tests.factories import regulator_payload
from services import part_service, regulator_service
from services.payloads import Payload


class CreateRegulatorTests(TestCase):
    def test_creates_part_and_regulator_rows(self) -> None:
        regulator = regulator_service.create_regulator(regulator_payload())

        self.assertEqual(regulator.pk, "U-TLV62569DBVR")
        self.assertTrue(Part.objects.filter(pk="U-TLV62569DBVR").exists())
        self.assertTrue(Regulator.objects.filter(pk="U-TLV62569DBVR").exists())
        self.assertEqual(regulator.topology, "BUCK")
        self.assertEqual(regulator.input_voltage_min_v, 2.5)
        self.assertEqual(regulator.input_voltage_max_v, 5.5)
        self.assertEqual(regulator.output_voltage_min_v, 0.6)
        self.assertEqual(regulator.output_voltage_max_v, 5.5)
        self.assertEqual(regulator.output_current_max_a, 2.0)
        self.assertEqual(regulator.quiescent_current_a, 35e-6)
        self.assertEqual(regulator.efficiency_pc, 95.0)
        self.assertEqual(regulator.switching_frequency_hz, 1.5e6)
        self.assertEqual(regulator.output_count, 1)
        self.assertEqual(regulator.package, "SOT-23-5")

    def test_strips_whitespace(self) -> None:
        regulator = regulator_service.create_regulator(
            regulator_payload(pn=" U-1 ", mfn=" Texas Instruments ")
        )
        self.assertEqual(regulator.pn, "U-1")
        self.assertEqual(regulator.mfn, "Texas Instruments")

    def test_normalizes_the_topology(self) -> None:
        regulator = regulator_service.create_regulator(
            regulator_payload(topology=" buck ")
        )
        self.assertEqual(regulator.topology, "BUCK")

    def test_source_is_optional(self) -> None:
        regulator = regulator_service.create_regulator(regulator_payload(source=""))
        self.assertEqual(regulator.source, "")

    def test_output_count_defaults_to_one(self) -> None:
        data = regulator_payload()
        del data["output_count"]

        regulator = regulator_service.create_regulator(data)
        self.assertEqual(regulator.output_count, 1)

    def test_optional_measurements_are_not_required(self) -> None:
        data = regulator_payload()
        for field in (
            "quiescent_current_a",
            "efficiency_pc",
            "switching_frequency_hz",
        ):
            del data[field]

        regulator = regulator_service.create_regulator(data)
        self.assertIsNone(regulator.quiescent_current_a)
        self.assertIsNone(regulator.efficiency_pc)
        self.assertIsNone(regulator.switching_frequency_hz)
        self.assertIsNone(regulator.dropout_voltage_v)

    def test_reports_every_invalid_field_at_once(self) -> None:
        data = regulator_payload(
            pn="",
            mfn="   ",
            topology="diode",
            input_voltage_min_v=0,
            input_voltage_max_v=0,
            output_voltage_min_v=0,
            output_voltage_max_v=0,
            output_current_max_a=0,
            quiescent_current_a=0,
            efficiency_pc=101,
            switching_frequency_hz=0,
            dropout_voltage_v=-1,
            output_count=0,
            package="",
            schematic="benri-projects",
            footprint="SOT-23-5",
        )
        with self.assertRaises(ValidationError) as ctx:
            regulator_service.create_regulator(data)

        self.assertEqual(
            set(ctx.exception.message_dict),
            {
                "pn",
                "mfn",
                "topology",
                "input_voltage_min_v",
                "input_voltage_max_v",
                "output_voltage_min_v",
                "output_voltage_max_v",
                "output_current_max_a",
                "quiescent_current_a",
                "efficiency_pc",
                "switching_frequency_hz",
                "dropout_voltage_v",
                "output_count",
                "package",
                "schematic",
                "footprint",
            },
        )
        self.assertFalse(Part.objects.exists())

    def test_reports_missing_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            regulator_service.create_regulator(Payload({"pn": "only-pn"}))

        missing = set(ctx.exception.message_dict)
        for field in (
            "mfn",
            "mfn_pn",
            "datasheet",
            "description",
            "schematic",
            "footprint",
            "topology",
            "input_voltage_min_v",
            "input_voltage_max_v",
            "output_voltage_min_v",
            "output_voltage_max_v",
            "output_current_max_a",
            "package",
        ):
            self.assertIn(field, missing)

    def test_rejects_an_input_max_below_the_minimum(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            regulator_service.create_regulator(
                regulator_payload(input_voltage_min_v=12.0, input_voltage_max_v=5.0)
            )
        self.assertIn("input_voltage_max_v", ctx.exception.message_dict)

    def test_rejects_an_output_max_below_the_minimum(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            regulator_service.create_regulator(
                regulator_payload(output_voltage_min_v=3.3, output_voltage_max_v=1.8)
            )
        self.assertIn("output_voltage_max_v", ctx.exception.message_dict)

    def test_rejects_fractional_output_counts(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            regulator_service.create_regulator(regulator_payload(output_count=1.5))
        self.assertIn("output_count", ctx.exception.message_dict)

    def test_rejects_non_numeric_numbers(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            regulator_service.create_regulator(
                regulator_payload(input_voltage_max_v="5.5")
            )
        self.assertIn("input_voltage_max_v", ctx.exception.message_dict)

    def test_rejects_duplicate_part_number(self) -> None:
        regulator_service.create_regulator(regulator_payload())
        with self.assertRaises(ValidationError) as ctx:
            regulator_service.create_regulator(regulator_payload())
        self.assertIn("pn", ctx.exception.message_dict)


class QueryRegulatorTests(TestCase):
    def setUp(self) -> None:
        regulator_service.create_regulator(regulator_payload(pn="U-B", topology="LDO"))
        regulator_service.create_regulator(regulator_payload(pn="U-A", topology="BUCK"))

    def test_get_regulator(self) -> None:
        self.assertEqual(regulator_service.get_regulator("U-A").pn, "U-A")

    def test_get_missing_regulator_raises(self) -> None:
        with self.assertRaises(Regulator.DoesNotExist):
            regulator_service.get_regulator("nope")

    def test_list_regulators_is_ordered_by_pn(self) -> None:
        self.assertEqual(
            [regulator.pn for regulator in regulator_service.list_regulators()],
            ["U-A", "U-B"],
        )

    def test_list_regulators_filters(self) -> None:
        self.assertEqual(
            [
                regulator.pn
                for regulator in regulator_service.list_regulators({"topology": "LDO"})
            ],
            ["U-B"],
        )


class UpdateRegulatorTests(TestCase):
    def setUp(self) -> None:
        regulator_service.create_regulator(regulator_payload())

    def test_partial_update_only_touches_given_fields(self) -> None:
        regulator = regulator_service.update_regulator(
            "U-TLV62569DBVR",
            Payload({"efficiency_pc": 94.0, "package": "SOT-563"}),
        )
        self.assertEqual(regulator.efficiency_pc, 94.0)
        self.assertEqual(regulator.package, "SOT-563")
        self.assertEqual(regulator.topology, "BUCK")

    def test_invalid_update_does_not_save(self) -> None:
        with self.assertRaises(ValidationError):
            regulator_service.update_regulator(
                "U-TLV62569DBVR", Payload({"topology": "diode", "output_count": 0})
            )
        self.assertEqual(
            regulator_service.get_regulator("U-TLV62569DBVR").topology, "BUCK"
        )

    def test_full_update_requires_all_fields(self) -> None:
        with self.assertRaises(ValidationError):
            regulator_service.update_regulator(
                "U-TLV62569DBVR",
                Payload({"pn": "U-TLV62569DBVR"}),
                partial=False,
            )

    def test_update_missing_regulator_raises(self) -> None:
        with self.assertRaises(Regulator.DoesNotExist):
            regulator_service.update_regulator("nope", Payload({"efficiency_pc": 94.0}))


class DeleteRegulatorTests(TestCase):
    def test_deletes_both_rows(self) -> None:
        regulator_service.create_regulator(regulator_payload())
        regulator_service.delete_regulator("U-TLV62569DBVR")
        self.assertFalse(Regulator.objects.exists())
        self.assertFalse(Part.objects.exists())

    def test_delete_missing_regulator_raises(self) -> None:
        with self.assertRaises(Regulator.DoesNotExist):
            regulator_service.delete_regulator("nope")


class FilterRegulatorTests(TestCase):
    def setUp(self) -> None:
        regulator_service.create_regulator(
            regulator_payload(pn="U-A", topology="BUCK", mfn="Texas Instruments")
        )
        regulator_service.create_regulator(
            regulator_payload(
                pn="U-B",
                topology="LDO",
                mfn="Analog Devices",
                mfn_pn="LT3045",
                input_voltage_max_v=20.0,
                output_voltage_min_v=0.5,
                output_voltage_max_v=15.0,
                output_current_max_a=0.5,
                package="DFN-12",
            )
        )

    def test_empty_filter_returns_everything(self) -> None:
        self.assertEqual(
            [
                regulator.pn
                for regulator in regulator_service.filter_regulators(Payload({}))
            ],
            ["U-A", "U-B"],
        )

    def test_filters_by_topology(self) -> None:
        self.assertEqual(
            [
                regulator.pn
                for regulator in regulator_service.filter_regulators(
                    Payload({"topology": "LDO"})
                )
            ],
            ["U-B"],
        )

    def test_filters_by_manufacturer(self) -> None:
        self.assertEqual(
            [
                regulator.pn
                for regulator in regulator_service.filter_regulators(
                    Payload({"mfn": "Texas Instruments"})
                )
            ],
            ["U-A"],
        )

    def test_rejects_unknown_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            regulator_service.filter_regulators(Payload({"colour": "blue"}))
        self.assertTrue(any("colour" in message for message in ctx.exception.messages))


class SerializationTests(TestCase):
    def test_regulator_response_contains_the_typed_fields(self) -> None:
        regulator = regulator_service.create_regulator(regulator_payload())
        self.assertEqual(
            asdict(regulator_service.regulator_response(regulator))["topology"],
            "BUCK",
        )
        self.assertEqual(
            part_service.part_response(regulator).type,
            "regulator",
        )
