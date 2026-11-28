import json
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from parts import schema
from parts.resources import RESOURCES
from services import part_service, regulator_service, resistor_service


class SchemaDocumentTests(TestCase):
    def setUp(self) -> None:
        self.document = schema.openapi()
        self.schemas = self.document["components"]["schemas"]
        self.paths = self.document["paths"]

    def test_every_resource_has_its_routes(self) -> None:
        for resource in RESOURCES:
            self.assertIn(f"/{resource.name}/add", self.paths)
            self.assertIn(f"/{resource.name}/list", self.paths)
            self.assertIn(f"/{resource.name}/filter", self.paths)
            self.assertIn(f"/{resource.name}/{{pn}}", self.paths)

    def test_required_fields_match_the_field_tables(self) -> None:
        self.assertEqual(
            self.schemas["ResistorAdd"]["required"],
            [
                field.name
                for field in resistor_service.RESISTOR_FIELDS
                if field.required
            ],
        )
        self.assertEqual(
            self.schemas["RegulatorAdd"]["required"],
            [
                field.name
                for field in regulator_service.REGULATOR_FIELDS
                if field.required
            ],
        )
        self.assertEqual(self.schemas["PartAdd"]["required"], ["pn"])
        self.assertEqual(self.schemas["PartAdd"]["additionalProperties"], False)

    def test_aliases_are_documented_for_requests_only(self) -> None:
        self.assertIn("value", self.schemas["CapacitorAdd"]["properties"])
        self.assertIn("capacitance_f", self.schemas["CapacitorAdd"]["properties"])
        self.assertNotIn("value", self.schemas["CapacitorFilter"]["properties"])

    def test_response_schema_comes_from_the_dto(self) -> None:
        properties = self.schemas["MicrocontrollerResponse"]["properties"]

        self.assertEqual(properties["processor"], {"type": "string"})
        self.assertEqual(properties["gpio_count"], {"type": ["integer", "null"]})
        self.assertEqual(
            properties["peripherals"],
            {"type": "array", "items": {"type": "object"}},
        )
        self.assertEqual(
            self.schemas["PartResponse"]["properties"]["type"]["enum"],
            list(part_service.PART_TYPES),
        )

    def test_regulator_response_schema_comes_from_the_dto(self) -> None:
        properties = self.schemas["RegulatorResponse"]["properties"]

        self.assertEqual(properties["topology"], {"type": "string"})
        self.assertEqual(
            properties["quiescent_current_a"], {"type": ["number", "null"]}
        )
        self.assertEqual(properties["output_count"], {"type": "integer"})

    def test_filter_schema_carries_the_part_type(self) -> None:
        self.assertEqual(
            self.schemas["PartFilter"]["properties"]["type"]["enum"],
            list(part_service.PART_TYPES),
        )

    def test_kicad_routes_are_documented(self) -> None:
        self.assertIn("/kicad-api/v1/categories.json", self.paths)
        self.assertIn("/kicad-api/v1/parts/{pn}.json", self.paths)


class SchemaEndpointTests(TestCase):
    def test_serves_the_document(self) -> None:
        response = self.client.get("/openapi.json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["openapi"], schema.OPENAPI_VERSION)


class ExportSchemaCommandTests(TestCase):
    def test_writes_the_document_to_a_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "openapi.json"
            call_command("export_schema", str(output))
            document = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(document["openapi"], schema.OPENAPI_VERSION)
        self.assertIn("/part/add", document["paths"])
