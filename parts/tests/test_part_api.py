import json

from django.test import TestCase

from parts.models import Part
from parts.tests.factories import capacitor_payload, payload
from services import capacitor_service, resistor_service


def post_json(client, path: str, data: object):
    return client.post(path, data=json.dumps(data), content_type="application/json")


class PartCreateTests(TestCase):
    def test_adds_an_untyped_part(self) -> None:
        response = post_json(
            self.client,
            "/part/add",
            {"pn": "IC-1", "mfn": "TI", "description": "Buck converter"},
        )

        self.assertEqual(response.status_code, 201)
        part = response.json()["part"]
        self.assertEqual(part["pn"], "IC-1")
        self.assertEqual(part["type"], "part")
        self.assertTrue(Part.objects.filter(pk="IC-1").exists())

    def test_reports_validation_errors(self) -> None:
        response = post_json(self.client, "/part/add", {"pn": ""})

        self.assertEqual(response.status_code, 400)
        self.assertIn("pn", response.json()["errors"])

    def test_rejects_a_duplicate_part_number(self) -> None:
        post_json(self.client, "/part/add", {"pn": "IC-1"})
        response = post_json(self.client, "/part/add", {"pn": "IC-1"})

        self.assertEqual(response.status_code, 409)
        self.assertIn("pn", response.json()["errors"])

    def test_rejects_a_type_discriminator(self) -> None:
        response = post_json(
            self.client, "/part/add", {"pn": "IC-1", "type": "capacitor"}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("type", response.json()["errors"])


class PartQueryTests(TestCase):
    def setUp(self) -> None:
        post_json(self.client, "/part/add", {"pn": "P-A", "mfn": "TI"})
        resistor_service.create_resistor(payload(pn="R-A"))
        capacitor_service.create_capacitor(capacitor_payload(pn="C-A"))

    def test_lists_every_part_with_its_type(self) -> None:
        response = self.client.get("/part/list")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [part["pn"] for part in response.json()["parts"]],
            ["C-A", "P-A", "R-A"],
        )
        self.assertEqual(
            [part["type"] for part in response.json()["parts"]],
            ["capacitor", "part", "resistor"],
        )

    def test_filters_by_type(self) -> None:
        response = post_json(self.client, "/part/filter", {"type": "part"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual([part["pn"] for part in response.json()["parts"]], ["P-A"])

    def test_gets_a_typed_part(self) -> None:
        response = self.client.get("/part/R-A")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["part"]["type"], "resistor")

    def test_unknown_part_is_not_found(self) -> None:
        response = self.client.get("/part/nope")

        self.assertEqual(response.status_code, 404)
        self.assertIn("No part", response.json()["errors"]["pn"][0])


class PartUpdateDeleteTests(TestCase):
    def setUp(self) -> None:
        post_json(self.client, "/part/add", {"pn": "P-A", "mfn": "TI"})

    def test_patches_a_shared_field(self) -> None:
        response = self.client.patch(
            "/part/P-A",
            data=json.dumps({"description": "Buck converter"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["part"]["description"], "Buck converter")
        self.assertEqual(Part.objects.get(pk="P-A").mfn, "TI")

    def test_patches_a_typed_part(self) -> None:
        resistor_service.create_resistor(payload(pn="R-A", mfn="Yageo"))
        response = self.client.patch(
            "/part/R-A",
            data=json.dumps({"mfn": "Vishay"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["part"]["type"], "resistor")
        self.assertEqual(Part.objects.get(pk="R-A").mfn, "Vishay")

    def test_put_replaces_the_shared_fields(self) -> None:
        response = self.client.put(
            "/part/P-A",
            data=json.dumps({"pn": "P-A", "mfn": "Murata", "description": "Buck"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["part"]["mfn"], "Murata")

    def test_rejects_a_mismatched_part_number(self) -> None:
        response = self.client.patch(
            "/part/P-A",
            data=json.dumps({"pn": "P-B"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("pn", response.json()["errors"])

    def test_deletes_a_typed_part_and_its_child_row(self) -> None:
        capacitor_service.create_capacitor(capacitor_payload(pn="C-A"))
        response = self.client.delete("/part/C-A")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Part.objects.filter(pk="C-A").exists())
