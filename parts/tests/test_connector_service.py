from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.test import TestCase

from parts.models import Connector, Part
from parts.tests.factories import connector_payload
from services import connector_service, part_service
from services.payloads import Payload


class CreateConnectorTests(TestCase):
    def test_creates_part_and_connector_rows(self) -> None:
        connector = connector_service.create_connector(connector_payload())

        self.assertEqual(connector.pk, "3220-10-0300-00")
        self.assertTrue(Part.objects.filter(pk="3220-10-0300-00").exists())
        self.assertTrue(Connector.objects.filter(pk="3220-10-0300-00").exists())
        self.assertEqual(connector.family, "HEADER")
        self.assertEqual(connector.positions, 10)
        self.assertEqual(connector.rows, 2)
        self.assertEqual(connector.levels, 1)
        self.assertEqual(connector.pitch_mm, 1.27)
        self.assertEqual(connector.mounting, "SMT")
        self.assertEqual(connector.orientation, "STRAIGHT")
        self.assertEqual(connector.current_a, 1.0)
        self.assertEqual(connector.voltage_v, 50.0)
        self.assertEqual(connector.contact_finish, "gold")
        self.assertEqual(connector.mating_cycles, 500)
        self.assertEqual(connector.operating_temperature_min_c, -40.0)
        self.assertEqual(connector.operating_temperature_max_c, 105.0)
        self.assertEqual(connector.locking, "push-pull")
        self.assertFalse(connector.shielded)
        self.assertEqual(connector.package, "Box header 2x5, 12.70 x 5.50 x 5.30 mm")
        self.assertEqual(connector.mating_pn, "32.30-XX-0101-00")

    def test_strips_whitespace(self) -> None:
        connector = connector_service.create_connector(
            connector_payload(pn=" C-1 ", mfn=" CnC Tech ")
        )
        self.assertEqual(connector.pn, "C-1")
        self.assertEqual(connector.mfn, "CnC Tech")

    def test_upper_cases_the_vocabularies(self) -> None:
        connector = connector_service.create_connector(
            connector_payload(
                family="header",
                mounting="smt",
                orientation="right_angle",
                ip_rating="ip67",
            )
        )
        self.assertEqual(connector.family, "HEADER")
        self.assertEqual(connector.mounting, "SMT")
        self.assertEqual(connector.orientation, "RIGHT_ANGLE")
        self.assertEqual(connector.ip_rating, "IP67")

    def test_geometry_defaults(self) -> None:
        data = connector_payload()
        for field in ("rows", "levels", "shielded", "ip_rating", "pitch_mm"):
            data.pop(field, None)

        connector = connector_service.create_connector(data)
        self.assertEqual(connector.rows, 1)
        self.assertEqual(connector.levels, 1)
        self.assertFalse(connector.shielded)
        self.assertEqual(connector.ip_rating, "")
        self.assertIsNone(connector.pitch_mm)

    def test_optional_measurements_are_not_required(self) -> None:
        data = connector_payload()
        for field in (
            "pitch_mm",
            "current_a",
            "voltage_v",
            "contact_finish",
            "mating_cycles",
            "operating_temperature_min_c",
            "operating_temperature_max_c",
            "wire_gauge_min_awg",
            "wire_gauge_max_awg",
            "wire_termination",
            "locking",
            "series",
            "package",
            "mating_pn",
        ):
            data.pop(field, None)

        connector = connector_service.create_connector(data)
        self.assertIsNone(connector.pitch_mm)
        self.assertIsNone(connector.current_a)
        self.assertIsNone(connector.mating_cycles)
        self.assertIsNone(connector.operating_temperature_min_c)
        self.assertIsNone(connector.wire_gauge_min_awg)
        self.assertEqual(connector.contact_finish, "")
        self.assertEqual(connector.mating_pn, "")

    def test_accepts_a_terminal_block_with_wire_gauges(self) -> None:
        connector = connector_service.create_connector(
            connector_payload(
                pn="282837-3",
                family="TERMINAL_BLOCK",
                positions=3,
                rows=1,
                pitch_mm=5.08,
                mounting="THT",
                wire_gauge_min_awg=16,
                wire_gauge_max_awg=28,
                wire_termination="screw - rising cage clamp",
                current_a=13.5,
                voltage_v=300.0,
            )
        )
        self.assertEqual(connector.family, "TERMINAL_BLOCK")
        self.assertEqual(connector.wire_gauge_min_awg, 16)
        self.assertEqual(connector.wire_gauge_max_awg, 28)
        self.assertEqual(connector.wire_termination, "screw - rising cage clamp")

    def test_reports_every_invalid_field_at_once(self) -> None:
        data = connector_payload(
            pn="",
            mfn="   ",
            mfn_pn="",
            datasheet="",
            description="",
            schematic="benri-projects",
            footprint="box_header",
            family="JACK",
            positions=0,
            rows=5,
            levels=0,
            pitch_mm=0,
            mounting="GLUE",
            orientation="SIDEWAYS",
            current_a=0,
            voltage_v=0,
            mating_cycles=50,
            operating_temperature_min_c=-300,
            operating_temperature_max_c=2000,
            wire_gauge_min_awg=-1,
            wire_gauge_max_awg=60,
            shielded="yes",
            ip_rating="67",
            package="",
        )
        with self.assertRaises(ValidationError) as ctx:
            connector_service.create_connector(data)

        self.assertEqual(
            set(ctx.exception.message_dict),
            {
                "pn",
                "mfn",
                "mfn_pn",
                "datasheet",
                "description",
                "schematic",
                "footprint",
                "family",
                "positions",
                "rows",
                "levels",
                "pitch_mm",
                "mounting",
                "orientation",
                "current_a",
                "voltage_v",
                "mating_cycles",
                "operating_temperature_min_c",
                "operating_temperature_max_c",
                "wire_gauge_min_awg",
                "wire_gauge_max_awg",
                "shielded",
                "ip_rating",
            },
        )
        self.assertFalse(Part.objects.exists())

    def test_lists_the_families_in_the_error(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            connector_service.create_connector(connector_payload(family="JACK"))

        message = ctx.exception.message_dict["family"][0]
        self.assertIn("HEADER", message)
        self.assertIn("TERMINAL_BLOCK", message)

    def test_reports_missing_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            connector_service.create_connector(Payload({"pn": "only-pn"}))

        missing = set(ctx.exception.message_dict)
        for field in (
            "mfn",
            "mfn_pn",
            "datasheet",
            "description",
            "schematic",
            "family",
            "positions",
        ):
            self.assertIn(field, missing)

    def test_rejects_a_max_temperature_below_the_minimum(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            connector_service.create_connector(
                connector_payload(
                    operating_temperature_min_c=105.0,
                    operating_temperature_max_c=-40.0,
                )
            )
        self.assertIn("operating_temperature_max_c", ctx.exception.message_dict)

    def test_rejects_a_max_wire_gauge_below_the_minimum(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            connector_service.create_connector(
                connector_payload(wire_gauge_min_awg=28, wire_gauge_max_awg=16)
            )
        self.assertIn("wire_gauge_max_awg", ctx.exception.message_dict)

    def test_rejects_positions_not_a_multiple_of_rows(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            connector_service.create_connector(connector_payload(positions=7, rows=2))
        self.assertIn("positions", ctx.exception.message_dict)

    def test_rejects_non_numeric_numbers(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            connector_service.create_connector(connector_payload(pitch_mm="1.27"))
        self.assertIn("pitch_mm", ctx.exception.message_dict)

    def test_rejects_a_duplicate_part_number(self) -> None:
        connector_service.create_connector(connector_payload())
        with self.assertRaises(ValidationError) as ctx:
            connector_service.create_connector(connector_payload())
        self.assertIn("pn", ctx.exception.message_dict)


class QueryConnectorTests(TestCase):
    def setUp(self) -> None:
        connector_service.create_connector(connector_payload(pn="C-B"))
        connector_service.create_connector(
            connector_payload(pn="C-A", family="SOCKET", positions=4, rows=1)
        )

    def test_get_connector(self) -> None:
        self.assertEqual(connector_service.get_connector("C-A").pn, "C-A")

    def test_get_missing_connector_raises(self) -> None:
        with self.assertRaises(Connector.DoesNotExist):
            connector_service.get_connector("nope")

    def test_list_connectors_is_ordered_by_pn(self) -> None:
        self.assertEqual(
            [connector.pn for connector in connector_service.list_connectors()],
            ["C-A", "C-B"],
        )

    def test_list_connectors_filters(self) -> None:
        self.assertEqual(
            [
                connector.pn
                for connector in connector_service.list_connectors({"rows": 2})
            ],
            ["C-B"],
        )


class UpdateConnectorTests(TestCase):
    def setUp(self) -> None:
        connector_service.create_connector(connector_payload())

    def test_partial_update_only_touches_given_fields(self) -> None:
        connector = connector_service.update_connector(
            "3220-10-0300-00",
            Payload({"pitch_mm": 2.0, "mating_pn": "32.30-XX-0102-00"}),
        )
        self.assertEqual(connector.pitch_mm, 2.0)
        self.assertEqual(connector.mating_pn, "32.30-XX-0102-00")
        self.assertEqual(connector.mfn, "CnC Tech")

    def test_invalid_update_does_not_save(self) -> None:
        with self.assertRaises(ValidationError):
            connector_service.update_connector(
                "3220-10-0300-00", Payload({"family": "JACK", "mfn": ""})
            )
        self.assertEqual(
            connector_service.get_connector("3220-10-0300-00").mfn,
            "CnC Tech",
        )

    def test_cross_field_update_is_checked(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            connector_service.update_connector(
                "3220-10-0300-00", Payload({"positions": 7})
            )
        self.assertIn("positions", ctx.exception.message_dict)

    def test_full_update_requires_all_fields(self) -> None:
        with self.assertRaises(ValidationError):
            connector_service.update_connector(
                "3220-10-0300-00",
                Payload({"pn": "3220-10-0300-00"}),
                partial=False,
            )

    def test_update_missing_connector_raises(self) -> None:
        with self.assertRaises(Connector.DoesNotExist):
            connector_service.update_connector("nope", Payload({"positions": 4}))


class DeleteConnectorTests(TestCase):
    def test_deletes_both_rows(self) -> None:
        connector_service.create_connector(connector_payload())
        connector_service.delete_connector("3220-10-0300-00")
        self.assertFalse(Connector.objects.exists())
        self.assertFalse(Part.objects.exists())

    def test_delete_missing_connector_raises(self) -> None:
        with self.assertRaises(Connector.DoesNotExist):
            connector_service.delete_connector("nope")


class FilterConnectorTests(TestCase):
    def setUp(self) -> None:
        connector_service.create_connector(connector_payload(pn="C-A"))
        connector_service.create_connector(
            connector_payload(
                pn="C-B",
                mfn="JST",
                family="SOCKET",
                positions=4,
                rows=1,
                pitch_mm=2.0,
                mounting="THT",
                shielded=True,
                ip_rating="IP67",
            )
        )

    def test_empty_filter_returns_everything(self) -> None:
        self.assertEqual(
            [c.pn for c in connector_service.filter_connectors(Payload({}))],
            ["C-A", "C-B"],
        )

    def test_filters_by_family(self) -> None:
        self.assertEqual(
            [
                c.pn
                for c in connector_service.filter_connectors(
                    Payload({"family": "SOCKET"})
                )
            ],
            ["C-B"],
        )

    def test_filters_by_multiple_fields(self) -> None:
        self.assertEqual(
            [
                c.pn
                for c in connector_service.filter_connectors(
                    Payload({"mfn": "JST", "pitch_mm": 2.0})
                )
            ],
            ["C-B"],
        )

    def test_rejects_unknown_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            connector_service.filter_connectors(Payload({"colour": "blue"}))
        self.assertTrue(any("colour" in message for message in ctx.exception.messages))


class SerializationTests(TestCase):
    def test_connector_response_contains_all_fields(self) -> None:
        connector = connector_service.create_connector(connector_payload())
        data = asdict(connector_service.connector_response(connector))

        self.assertEqual(data["family"], "HEADER")
        self.assertEqual(data["pitch_mm"], 1.27)
        self.assertEqual(data["mating_pn"], "32.30-XX-0101-00")
        self.assertIs(data["shielded"], False)
        self.assertEqual(
            part_service.part_response(connector).type,
            "connector",
        )
