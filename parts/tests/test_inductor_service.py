from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.test import TestCase

from parts.models import Inductor, Part
from parts.tests.factories import inductor_payload
from services import inductor_service, part_service
from services.payloads import Payload


class CreateInductorTests(TestCase):
    def test_creates_part_and_inductor_rows(self) -> None:
        inductor = inductor_service.create_inductor(inductor_payload())

        self.assertEqual(inductor.pk, "L-NRS4018T2R2")
        self.assertTrue(Part.objects.filter(pk="L-NRS4018T2R2").exists())
        self.assertTrue(Inductor.objects.filter(pk="L-NRS4018T2R2").exists())
        self.assertAlmostEqual(inductor.inductance_h, 2.2e-6)
        self.assertEqual(inductor.tolerance_pc, 20.0)
        self.assertEqual(inductor.current_rated_a, 2.2)
        self.assertEqual(inductor.current_saturation_a, 3.0)
        self.assertEqual(inductor.current_temp_rise_a, 2.2)
        self.assertEqual(inductor.dcr_ohm, 0.0504)
        self.assertEqual(inductor.self_resonant_frequency_hz, 60e6)
        self.assertEqual(inductor.operating_temperature_min_c, -25.0)
        self.assertEqual(inductor.operating_temperature_max_c, 125.0)
        self.assertEqual(inductor.terminal_count, 2)
        self.assertEqual(inductor.package, "SMD 4.0 x 4.0 x 1.8 mm")

    def test_strips_whitespace(self) -> None:
        inductor = inductor_service.create_inductor(
            inductor_payload(pn=" L-1 ", mfn=" Taiyo Yuden ")
        )
        self.assertEqual(inductor.pn, "L-1")
        self.assertEqual(inductor.mfn, "Taiyo Yuden")

    def test_accepts_numeric_inductance_in_henries(self) -> None:
        inductor = inductor_service.create_inductor(
            inductor_payload(inductance_h=4.7e-6)
        )
        self.assertEqual(inductor.inductance_h, 4.7e-6)

    def test_accepts_value_alias(self) -> None:
        data = inductor_payload()
        del data["inductance_h"]
        data["value"] = "4.7u"

        inductor = inductor_service.create_inductor(data)
        self.assertAlmostEqual(inductor.inductance_h, 4.7e-6)

    def test_optional_measurements_are_not_required(self) -> None:
        data = inductor_payload()
        for field in (
            "current_saturation_a",
            "current_temp_rise_a",
            "dcr_ohm",
            "self_resonant_frequency_hz",
            "operating_temperature_min_c",
            "operating_temperature_max_c",
        ):
            del data[field]

        inductor = inductor_service.create_inductor(data)
        self.assertIsNone(inductor.current_saturation_a)
        self.assertIsNone(inductor.dcr_ohm)
        self.assertIsNone(inductor.self_resonant_frequency_hz)
        self.assertIsNone(inductor.operating_temperature_min_c)

    def test_terminal_count_defaults_to_two(self) -> None:
        data = inductor_payload()
        del data["terminal_count"]

        inductor = inductor_service.create_inductor(data)
        self.assertEqual(inductor.terminal_count, 2)

    def test_reports_every_invalid_field_at_once(self) -> None:
        data = inductor_payload(
            pn="",
            mfn="   ",
            inductance_h="two point two",
            tolerance_pc=101,
            current_rated_a=0,
            current_saturation_a=0,
            current_temp_rise_a=0,
            dcr_ohm=0,
            self_resonant_frequency_hz=0,
            operating_temperature_min_c=-300,
            operating_temperature_max_c=2000,
            terminal_count=0,
            package="",
            schematic="benri-projects",
            footprint="L_4x4",
        )
        with self.assertRaises(ValidationError) as ctx:
            inductor_service.create_inductor(data)

        self.assertEqual(
            set(ctx.exception.message_dict),
            {
                "pn",
                "mfn",
                "inductance_h",
                "tolerance_pc",
                "current_rated_a",
                "current_saturation_a",
                "current_temp_rise_a",
                "dcr_ohm",
                "self_resonant_frequency_hz",
                "operating_temperature_min_c",
                "operating_temperature_max_c",
                "terminal_count",
                "schematic",
                "footprint",
            },
        )
        self.assertFalse(Part.objects.exists())

    def test_reports_missing_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            inductor_service.create_inductor(Payload({"pn": "only-pn"}))

        missing = set(ctx.exception.message_dict)
        for field in (
            "mfn",
            "mfn_pn",
            "datasheet",
            "description",
            "schematic",
            "inductance_h",
            "tolerance_pc",
            "current_rated_a",
        ):
            self.assertIn(field, missing)

    def test_rejects_a_max_temperature_below_the_minimum(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            inductor_service.create_inductor(
                inductor_payload(
                    operating_temperature_min_c=125.0,
                    operating_temperature_max_c=-25.0,
                )
            )
        self.assertIn("operating_temperature_max_c", ctx.exception.message_dict)

    def test_rejects_non_numeric_numbers(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            inductor_service.create_inductor(inductor_payload(current_rated_a="2.2"))
        self.assertIn("current_rated_a", ctx.exception.message_dict)

    def test_rejects_duplicate_part_number(self) -> None:
        inductor_service.create_inductor(inductor_payload())
        with self.assertRaises(ValidationError) as ctx:
            inductor_service.create_inductor(inductor_payload())
        self.assertIn("pn", ctx.exception.message_dict)


class QueryInductorTests(TestCase):
    def setUp(self) -> None:
        inductor_service.create_inductor(
            inductor_payload(pn="L-B", inductance_h="4.7u")
        )
        inductor_service.create_inductor(inductor_payload(pn="L-A", inductance_h="1u"))

    def test_get_inductor(self) -> None:
        self.assertEqual(inductor_service.get_inductor("L-A").pn, "L-A")

    def test_get_missing_inductor_raises(self) -> None:
        with self.assertRaises(Inductor.DoesNotExist):
            inductor_service.get_inductor("nope")

    def test_list_inductors_is_ordered_by_pn(self) -> None:
        self.assertEqual(
            [inductor.pn for inductor in inductor_service.list_inductors()],
            ["L-A", "L-B"],
        )

    def test_list_inductors_filters(self) -> None:
        self.assertEqual(
            [
                inductor.pn
                for inductor in inductor_service.list_inductors({"inductance_h": 1e-6})
            ],
            ["L-A"],
        )


class UpdateInductorTests(TestCase):
    def setUp(self) -> None:
        inductor_service.create_inductor(inductor_payload())

    def test_partial_update_only_touches_given_fields(self) -> None:
        inductor = inductor_service.update_inductor(
            "L-NRS4018T2R2",
            Payload({"current_rated_a": 2.5, "package": "SMD 4.0 x 4.0 x 2.0 mm"}),
        )
        self.assertEqual(inductor.current_rated_a, 2.5)
        self.assertEqual(inductor.package, "SMD 4.0 x 4.0 x 2.0 mm")
        self.assertEqual(inductor.mfn, "Taiyo Yuden")

    def test_invalid_update_does_not_save(self) -> None:
        with self.assertRaises(ValidationError):
            inductor_service.update_inductor(
                "L-NRS4018T2R2", Payload({"tolerance_pc": 101, "mfn": ""})
            )
        self.assertEqual(
            inductor_service.get_inductor("L-NRS4018T2R2").mfn,
            "Taiyo Yuden",
        )

    def test_full_update_requires_all_fields(self) -> None:
        with self.assertRaises(ValidationError):
            inductor_service.update_inductor(
                "L-NRS4018T2R2",
                Payload({"pn": "L-NRS4018T2R2"}),
                partial=False,
            )

    def test_update_missing_inductor_raises(self) -> None:
        with self.assertRaises(Inductor.DoesNotExist):
            inductor_service.update_inductor("nope", Payload({"inductance_h": "1u"}))


class DeleteInductorTests(TestCase):
    def test_deletes_both_rows(self) -> None:
        inductor_service.create_inductor(inductor_payload())
        inductor_service.delete_inductor("L-NRS4018T2R2")
        self.assertFalse(Inductor.objects.exists())
        self.assertFalse(Part.objects.exists())

    def test_delete_missing_inductor_raises(self) -> None:
        with self.assertRaises(Inductor.DoesNotExist):
            inductor_service.delete_inductor("nope")


class FilterInductorTests(TestCase):
    def setUp(self) -> None:
        inductor_service.create_inductor(inductor_payload(pn="L-A", inductance_h="1u"))
        inductor_service.create_inductor(
            inductor_payload(
                pn="L-B",
                inductance_h="2.2u",
                mfn="Murata",
                tolerance_pc=10.0,
                current_rated_a=3.0,
                package="SMD 5.0 x 5.0 x 2.0 mm",
                series="LQH",
            )
        )

    def test_empty_filter_returns_everything(self) -> None:
        self.assertEqual(
            [i.pn for i in inductor_service.filter_inductors(Payload({}))],
            ["L-A", "L-B"],
        )

    def test_filters_by_inductance(self) -> None:
        self.assertEqual(
            [
                i.pn
                for i in inductor_service.filter_inductors(
                    Payload({"inductance_h": "2.2u"})
                )
            ],
            ["L-B"],
        )

    def test_filters_by_multiple_fields(self) -> None:
        self.assertEqual(
            [
                i.pn
                for i in inductor_service.filter_inductors(
                    Payload({"mfn": "Murata", "tolerance_pc": 10.0})
                )
            ],
            ["L-B"],
        )

    def test_rejects_unknown_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            inductor_service.filter_inductors(Payload({"colour": "blue"}))
        self.assertTrue(any("colour" in message for message in ctx.exception.messages))


class SerializationTests(TestCase):
    def test_inductor_response_contains_all_fields(self) -> None:
        inductor = inductor_service.create_inductor(inductor_payload())
        data = asdict(inductor_service.inductor_response(inductor))

        self.assertAlmostEqual(data.pop("inductance_h"), 2.2e-6)
        self.assertEqual(data["current_rated_a"], 2.2)
        self.assertEqual(data["dcr_ohm"], 0.0504)
        self.assertEqual(
            part_service.part_response(inductor).type,
            "inductor",
        )
