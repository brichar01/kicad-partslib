import json

from django.test import TestCase

from parts.models import Capacitor
from parts.tests.factories import capacitor_payload


class CapacitorCreateTests(TestCase):
    def test_adds_a_capacitor(self) -> None:
        response = self.client.post(
            "/capacitor/add",
            data=json.dumps(capacitor_payload()),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        capacitor = response.json()["capacitor"]
        self.assertEqual(capacitor["pn"], "C-0603-100N-50-X7R-10")
        self.assertAlmostEqual(capacitor["capacitance_f"], 100e-9)

    def test_reports_validation_errors(self) -> None:
        response = self.client.post(
            "/capacitor/add",
            data=json.dumps(capacitor_payload(dielectric="X9R")),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("dielectric", response.json()["errors"])

    def test_rejects_a_duplicate_part_number(self) -> None:
        payload = json.dumps(capacitor_payload())
        self.client.post(
            "/capacitor/add", data=payload, content_type="application/json"
        )
        response = self.client.post(
            "/capacitor/add", data=payload, content_type="application/json"
        )

        self.assertEqual(response.status_code, 409)
        self.assertIn("pn", response.json()["errors"])


class CapacitorQueryTests(TestCase):
    def setUp(self) -> None:
        for pn, capacitance, dielectric in (
            ("C-A", "100n", "X7R"),
            ("C-B", "4.7u", "C0G"),
        ):
            self.client.post(
                "/capacitor/add",
                data=json.dumps(
                    capacitor_payload(
                        pn=pn, capacitance_f=capacitance, dielectric=dielectric
                    )
                ),
                content_type="application/json",
            )

    def test_lists_every_capacitor(self) -> None:
        response = self.client.get("/capacitor/list")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [c["pn"] for c in response.json()["capacitors"]], ["C-A", "C-B"]
        )

    def test_filters_capacitors(self) -> None:
        response = self.client.post(
            "/capacitor/filter",
            data=json.dumps({"dielectric": "C0G"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual([c["pn"] for c in response.json()["capacitors"]], ["C-B"])

    def test_gets_one_capacitor(self) -> None:
        response = self.client.get("/capacitor/C-B")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["capacitor"]["dielectric"], "C0G")

    def test_unknown_capacitor_is_not_found(self) -> None:
        response = self.client.get("/capacitor/nope")

        self.assertEqual(response.status_code, 404)
        self.assertIn("No capacitor", response.json()["errors"]["pn"][0])


class CapacitorUpdateDeleteTests(TestCase):
    def setUp(self) -> None:
        self.client.post(
            "/capacitor/add",
            data=json.dumps(capacitor_payload()),
            content_type="application/json",
        )

    def test_patches_one_field(self) -> None:
        response = self.client.patch(
            "/capacitor/C-0603-100N-50-X7R-10",
            data=json.dumps({"capacitance_f": "4.7u"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertAlmostEqual(response.json()["capacitor"]["capacitance_f"], 4.7e-6)
        self.assertEqual(Capacitor.objects.get(pk="C-0603-100N-50-X7R-10").mfn, "KEMET")

    def test_put_requires_a_full_payload(self) -> None:
        response = self.client.put(
            "/capacitor/C-0603-100N-50-X7R-10",
            data=json.dumps({"mfn": "Murata"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("mfn_pn", response.json()["errors"])

    def test_rejects_a_mismatched_part_number(self) -> None:
        response = self.client.patch(
            "/capacitor/C-0603-100N-50-X7R-10",
            data=json.dumps({"pn": "C-OTHER"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("pn", response.json()["errors"])

    def test_deletes_the_capacitor(self) -> None:
        response = self.client.delete("/capacitor/C-0603-100N-50-X7R-10")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Capacitor.objects.exists())
