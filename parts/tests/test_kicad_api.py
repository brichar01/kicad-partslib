from django.test import TestCase

from parts.models import Resistor
from parts.tests.factories import payload
from services import kicad_http_service, resistor_service


class KiCadRootTests(TestCase):
    def test_root_exposes_the_endpoint_keys(self) -> None:
        response = self.client.get("/kicad-api/v1/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()), {"categories", "parts"})


class KiCadCategoriesTests(TestCase):
    def test_category_one_is_resistors(self) -> None:
        response = self.client.get("/kicad-api/v1/categories.json")
        self.assertEqual(response.status_code, 200)
        categories = response.json()
        self.assertEqual(len(categories), 1)
        self.assertEqual(categories[0]["id"], "1")
        self.assertEqual(categories[0]["name"], "Resistors")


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
        response = self.client.get("/kicad-api/v1/parts/category/2.json")
        self.assertEqual(response.status_code, 404)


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
