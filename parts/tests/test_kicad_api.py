from django.test import TestCase

from parts.models import Resistor
from parts.tests.factories import (
    capacitor_payload,
    connector_payload,
    inductor_payload,
    microcontroller_payload,
    payload,
    regulator_payload,
)
from services import (
    capacitor_service,
    connector_service,
    inductor_service,
    kicad_http_service,
    microcontroller_service,
    part_service,
    regulator_service,
    resistor_service,
)
from services.payloads import Payload


class KiCadRootTests(TestCase):
    def test_root_exposes_the_endpoint_keys(self) -> None:
        response = self.client.get("/kicad-api/v1/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()), {"categories", "parts"})


class KiCadCategoriesTests(TestCase):
    def test_categories_are_the_seven_libraries(self) -> None:
        response = self.client.get("/kicad-api/v1/categories.json")
        self.assertEqual(response.status_code, 200)
        categories = response.json()
        self.assertEqual(
            [category["id"] for category in categories],
            ["1", "2", "3", "4", "5", "6", "7"],
        )
        self.assertEqual(categories[0]["name"], "Resistors")
        self.assertEqual(categories[1]["name"], "Capacitors")
        self.assertEqual(categories[2]["name"], "Microcontrollers")
        self.assertEqual(categories[3]["name"], "Parts")
        self.assertEqual(categories[4]["name"], "Regulators")
        self.assertEqual(categories[5]["name"], "Inductors")
        self.assertEqual(categories[6]["name"], "Connectors")


class KiCadCategoryPartsTests(TestCase):
    def setUp(self) -> None:
        resistor_service.create_resistor(payload(pn="R-A", value="10k"))
        resistor_service.create_resistor(payload(pn="R-B", value="4.7k"))

    def test_lists_parts_with_string_values(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/category/1.json")
        self.assertEqual(response.status_code, 200)
        parts = response.json()
        self.assertEqual([part["id"] for part in parts], ["R-A", "R-B"])

        part = parts[0]
        self.assertEqual(part["fields"]["value"], {"value": "10k"})
        self.assertEqual(
            part["description"], "RES 10k 1% 1/10W 0603 thick film 100ppm/K"
        )
        self.assertEqual(
            part["fields"]["package"], {"value": "0603", "visible": "False"}
        )
        self.assertEqual(
            part["fields"]["construction"], {"value": "THICK_FILM", "visible": "False"}
        )
        self.assertEqual(
            part["fields"]["footprint"],
            {"value": "Resistor_SMD:R_0603_1608Metric", "visible": "False"},
        )
        self.assertEqual(part["footprint_filters"], ["Resistor_SMD:R_0603_1608Metric"])
        # Every value KiCad receives must be a string.
        for field in part["fields"].values():
            for value in field.values():
                self.assertIsInstance(value, str)

    def test_summary_carries_the_source_symbol_id(self) -> None:
        """KiCad materialises its symbol cache from the category listing."""
        parts = self.client.get("/kicad-api/v1/parts/category/1.json").json()
        detail = self.client.get(f"/kicad-api/v1/parts/{parts[0]['id']}.json").json()

        self.assertEqual(parts[0]["symbolIdStr"], "Device:R")
        self.assertEqual(parts[0]["symbolIdStr"], detail["symbolIdStr"])
        self.assertTrue(all(part["symbolIdStr"] for part in parts))

    def test_unknown_category_is_not_found(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/category/99.json")
        self.assertEqual(response.status_code, 404)


class KiCadPartCategoryTests(TestCase):
    def setUp(self) -> None:
        resistor_service.create_resistor(payload(pn="R-A", value="10k"))
        capacitor_service.create_capacitor(capacitor_payload())
        microcontroller_service.create_microcontroller(microcontroller_payload())
        part_service.create_part(
            Payload(
                {
                    "pn": "P-BUCK",
                    "mfn": "TI",
                    "mfn_pn": "TPS62130",
                    "notes": "3A step-down converter",
                    "schematic": "Regulator_Switching:TPS62130",
                }
            )
        )
        part_service.create_part(Payload({"pn": "P-CONN"}))

    def test_lists_only_parts_without_a_typed_library(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/category/4.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([part["id"] for part in response.json()], ["P-BUCK", "P-CONN"])

    def test_generic_part_fields(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/4.json").json()
        fields = parts[0]["fields"]

        self.assertEqual(fields["value"], {"value": "TPS62130"})
        self.assertNotIn("reference", fields)
        self.assertEqual(parts[0]["symbolIdStr"], "Regulator_Switching:TPS62130")
        self.assertNotIn("power_w", fields)
        self.assertNotIn("capacitor_type", fields)

    def test_part_detail_lookup(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/P-CONN.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["fields"]["value"], {"value": "P-CONN"})


class KiCadRegulatorCategoryTests(TestCase):
    def setUp(self) -> None:
        regulator_service.create_regulator(regulator_payload())

    def test_lists_regulators(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/category/5.json")
        self.assertEqual(response.status_code, 200)
        parts = response.json()
        self.assertEqual([part["id"] for part in parts], ["U-TLV62569DBVR"])

    def test_regulator_fields(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/5.json").json()
        fields = parts[0]["fields"]

        self.assertEqual(fields["value"], {"value": "TLV62569DBVR"})
        self.assertEqual(fields["reference"], {"value": "U"})
        self.assertEqual(fields["topology"], {"value": "BUCK", "visible": "False"})
        self.assertEqual(
            fields["input_voltage_max_v"], {"value": "5.5", "visible": "False"}
        )
        self.assertEqual(
            fields["output_current_max_a"], {"value": "2.0", "visible": "False"}
        )
        self.assertEqual(parts[0]["footprint_filters"], ["Package_TO_SOT_SMD:SOT-23-5"])

    def test_regulator_is_not_a_generic_part(self) -> None:
        part_service.create_part(Payload({"pn": "P-CONN"}))
        parts = self.client.get("/kicad-api/v1/parts/category/4.json").json()
        self.assertEqual([part["id"] for part in parts], ["P-CONN"])

    def test_part_detail_lookup(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/U-TLV62569DBVR.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["fields"]["topology"]["value"], "BUCK")

    def test_every_value_is_a_string(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/5.json").json()
        for field in parts[0]["fields"].values():
            for value in field.values():
                self.assertIsInstance(value, str)


class KiCadInductorCategoryTests(TestCase):
    def setUp(self) -> None:
        inductor_service.create_inductor(inductor_payload())

    def test_lists_inductors(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/category/6.json")
        self.assertEqual(response.status_code, 200)
        parts = response.json()
        self.assertEqual([part["id"] for part in parts], ["L-NRS4018T2R2"])

    def test_inductor_fields(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/6.json").json()
        fields = parts[0]["fields"]

        self.assertEqual(fields["value"], {"value": "2.2u"})
        self.assertEqual(fields["reference"], {"value": "L"})
        self.assertEqual(
            fields["current_rated_a"], {"value": "2.2", "visible": "False"}
        )
        self.assertEqual(fields["dcr_ohm"], {"value": "0.0504", "visible": "False"})
        self.assertEqual(parts[0]["footprint_filters"], ["Inductor_SMD:L_4x4_H1.8"])

    def test_inductor_is_not_a_generic_part(self) -> None:
        part_service.create_part(Payload({"pn": "P-CONN"}))
        parts = self.client.get("/kicad-api/v1/parts/category/4.json").json()
        self.assertEqual([part["id"] for part in parts], ["P-CONN"])

    def test_part_detail_lookup(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/L-NRS4018T2R2.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["fields"]["value"], {"value": "2.2u"})

    def test_every_value_is_a_string(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/6.json").json()
        for field in parts[0]["fields"].values():
            for value in field.values():
                self.assertIsInstance(value, str)


class KiCadConnectorCategoryTests(TestCase):
    def setUp(self) -> None:
        connector_service.create_connector(connector_payload())

    def test_lists_connectors(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/category/7.json")
        self.assertEqual(response.status_code, 200)
        parts = response.json()
        self.assertEqual([part["id"] for part in parts], ["3220-10-0300-00"])

    def test_connector_fields(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/7.json").json()
        fields = parts[0]["fields"]

        self.assertEqual(fields["value"], {"value": "3220-10-0300-00"})
        self.assertEqual(fields["reference"], {"value": "J"})
        self.assertEqual(fields["family"], {"value": "HEADER", "visible": "False"})
        self.assertEqual(fields["positions"], {"value": "10", "visible": "False"})
        self.assertEqual(fields["pitch_mm"], {"value": "1.27", "visible": "False"})
        self.assertEqual(
            fields["mating_pn"], {"value": "32.30-XX-0101-00", "visible": "False"}
        )
        self.assertEqual(
            parts[0]["footprint_filters"],
            ["Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD"],
        )

    def test_connector_is_not_a_generic_part(self) -> None:
        part_service.create_part(Payload({"pn": "P-CONN"}))
        parts = self.client.get("/kicad-api/v1/parts/category/4.json").json()
        self.assertEqual([part["id"] for part in parts], ["P-CONN"])

    def test_part_detail_lookup(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/3220-10-0300-00.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["fields"]["family"]["value"], "HEADER")

    def test_every_value_is_a_string(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/7.json").json()
        for field in parts[0]["fields"].values():
            for value in field.values():
                self.assertIsInstance(value, str)


class KiCadPartDetailTests(TestCase):
    def setUp(self) -> None:
        resistor_service.create_resistor(
            payload(pn="R-0603-10K-1", value="10k", power_w=0.1, tolerance_pc=1.0)
        )

    def test_returns_full_part_information(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/R-0603-10K-1.json")
        self.assertEqual(response.status_code, 200)
        part = response.json()

        self.assertEqual(part["id"], "R-0603-10K-1")
        self.assertEqual(part["symbolIdStr"], "Device:R")
        self.assertEqual(part["fields"]["value"], {"value": "10k"})
        self.assertEqual(part["fields"]["reference"], {"value": "R"})
        self.assertEqual(
            part["fields"]["power_w"], {"value": "0.1", "visible": "False"}
        )
        self.assertEqual(
            part["fields"]["tolerance_pc"], {"value": "1.0", "visible": "False"}
        )
        self.assertEqual(
            part["fields"]["datasheet"]["value"], "https://example.com/rc0603.pdf"
        )

    def test_unknown_part_is_not_found(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/nope.json")
        self.assertEqual(response.status_code, 404)


class KiCadServiceTests(TestCase):
    def test_part_lookup(self) -> None:
        resistor_service.create_resistor(payload(pn="R-A", value="1k"))
        self.assertIsNotNone(kicad_http_service.part("R-A"))
        self.assertIsNone(kicad_http_service.part("nope"))

    def test_all_parts_are_resistors(self) -> None:
        resistor_service.create_resistor(payload(pn="R-A", value="1k"))
        resistor_service.create_resistor(payload(pn="R-B", value="1k"))
        self.assertEqual(Resistor.objects.count(), 2)
        parts = kicad_http_service.parts_in_category("1")
        self.assertIsNotNone(parts)
        assert parts is not None
        self.assertEqual(len(parts), 2)

    def test_omits_empty_optional_fields(self) -> None:
        resistor_service.create_resistor(payload(pn="R-A", value="1k", source=""))
        part = kicad_http_service.part("R-A")
        assert part is not None
        fields = part["fields"]
        assert isinstance(fields, dict)
        self.assertNotIn("source", fields)
        self.assertIn("mfn_pn", fields)


class KiCadCapacitorCategoryTests(TestCase):
    def setUp(self) -> None:
        capacitor_service.create_capacitor(capacitor_payload())
        capacitor_service.create_capacitor(
            capacitor_payload(
                pn="C-0805-4U7-25-X7R-10",
                mfn_pn="C0805C475K3RACTU",
                capacitance_f="4.7u",
                voltage_v=25.0,
                package="0805",
                notes="4.7uF 25V X7R 0805 ceramic capacitor",
            )
        )
        capacitor_service.create_capacitor(
            capacitor_payload(
                pn="C-0603-10N-50-C0G-5",
                dielectric="C0G",
                tolerance_pc=5.0,
            )
        )

    def test_lists_every_capacitor(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/category/2.json")
        self.assertEqual(response.status_code, 200)
        parts = response.json()
        self.assertEqual(
            [part["id"] for part in parts],
            [
                "C-0603-100N-50-X7R-10",
                "C-0603-10N-50-C0G-5",
                "C-0805-4U7-25-X7R-10",
            ],
        )

    def test_capacitor_fields(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/2.json").json()
        fields = parts[0]["fields"]

        self.assertEqual(fields["value"], {"value": "100n"})
        self.assertEqual(fields["reference"], {"value": "C"})
        self.assertEqual(fields["capacitor_type"], {"value": "X7R", "visible": "False"})
        self.assertEqual(fields["voltage_v"], {"value": "50.0", "visible": "False"})
        self.assertEqual(parts[0]["footprint_filters"], [])

    def test_part_detail_lookup(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/C-0805-4U7-25-X7R-10.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["fields"]["value"], {"value": "4.7u"})

    def test_description_is_rendered_from_the_parameters(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/C-0805-4U7-25-X7R-10.json")
        self.assertEqual(response.json()["description"], "CAP 4.7uF 25V X7R 10% 0805")

    def test_carries_the_generalisation_parameters(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/2.json").json()
        fields = parts[0]["fields"]

        self.assertEqual(fields["package"], {"value": "0603", "visible": "False"})
        self.assertNotIn("esr_ohm", fields)
        self.assertNotIn("endurance_hours", fields)


class KiCadMicrocontrollerCategoryTests(TestCase):
    def setUp(self) -> None:
        microcontroller_service.create_microcontroller(microcontroller_payload())

    def test_lists_microcontrollers(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/category/3.json")
        self.assertEqual(response.status_code, 200)
        parts = response.json()
        self.assertEqual([part["id"] for part in parts], ["U-LPC55S69-100-LQFP"])

    def test_microcontroller_fields(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/3.json").json()
        fields = parts[0]["fields"]

        self.assertEqual(fields["value"], {"value": "LPC55S69JBD100K"})
        self.assertEqual(fields["reference"], {"value": "U"})
        self.assertEqual(
            fields["processor"], {"value": "ARM Cortex-M33", "visible": "False"}
        )
        self.assertEqual(fields["package"], {"value": "LQFP-100", "visible": "False"})
        self.assertEqual(
            fields["peripherals"],
            {
                "value": "1x ADC (16-bit), 1x DAC (10-bit), 8x UART, 9x SPI, 8x I2C",
                "visible": "False",
            },
        )

    def test_part_detail_lookup(self) -> None:
        response = self.client.get("/kicad-api/v1/parts/U-LPC55S69-100-LQFP.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["fields"]["reference"], {"value": "U"})

    def test_every_value_is_a_string(self) -> None:
        parts = self.client.get("/kicad-api/v1/parts/category/3.json").json()
        for field in parts[0]["fields"].values():
            for value in field.values():
                self.assertIsInstance(value, str)
