import json

from django.test import TestCase

from parts.models import Inductor
from parts.tests.factories import inductor_payload


class InductorCreateTests(TestCase):
    def test_adds_an_inductor(self) -> None:
        response = self.client.post(
            "/inductor/add",
            data=json.dumps(inductor_payload()),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        inductor = response.json()["inductor"]
        self.assertEqual(inductor["pn"], "L-NRS4018T2R2")
        self.assertAlmostEqual(inductor["inductance_h"], 2.2e-6)
        self.assertEqual(inductor["current_rated_a"], 2.2)
        self.assertEqual(inductor["dcr_ohm"], 0.0504)

    def test_reports_validation_errors(self) -> None:
        response = self.client.post(
            "/inductor/add",
            data=json.dumps(inductor_payload(tolerance_pc=101)),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("tolerance_pc", response.json()["errors"])

    def test_reports_cross_field_errors(self) -> None:
        response = self.client.post(
            "/inductor/add",
            data=json.dumps(
                inductor_payload(
                    operating_temperature_min_c=125.0,
                    operating_temperature_max_c=-25.0,
                )
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("operating_temperature_max_c", response.json()["errors"])

    def test_rejects_a_duplicate_part_number(self) -> None:
        payload = json.dumps(inductor_payload())
        self.client.post("/inductor/add", data=payload, content_type="application/json")
        response = self.client.post(
            "/inductor/add", data=payload, content_type="application/json"
        )

        self.assertEqual(response.status_code, 409)
        self.assertIn("pn", response.json()["errors"])


class InductorQueryTests(TestCase):
    def setUp(self) -> None:
        for pn, inductance, package in (
            ("L-A", "1u", "SMD 4.0 x 4.0 x 1.8 mm"),
            ("L-B", "4.7u", "SMD 5.0 x 5.0 x 2.0 mm"),
        ):
            self.client.post(
                "/inductor/add",
                data=json.dumps(
                    inductor_payload(pn=pn, inductance_h=inductance, package=package)
                ),
                content_type="application/json",
            )

    def test_lists_every_inductor(self) -> None:
        response = self.client.get("/inductor/list")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [part["pn"] for part in response.json()["inductors"]],
            ["L-A", "L-B"],
        )

    def test_filters_inductors(self) -> None:
        response = self.client.post(
            "/inductor/filter",
            data=json.dumps({"inductance_h": "4.7u"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual([part["pn"] for part in response.json()["inductors"]], ["L-B"])

    def test_gets_one_inductor(self) -> None:
        response = self.client.get("/inductor/L-B")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["inductor"]["package"], "SMD 5.0 x 5.0 x 2.0 mm"
        )

    def test_unknown_inductor_is_not_found(self) -> None:
        response = self.client.get("/inductor/nope")

        self.assertEqual(response.status_code, 404)
        self.assertIn("No inductor", response.json()["errors"]["pn"][0])


class InductorUpdateDeleteTests(TestCase):
    def setUp(self) -> None:
        self.client.post(
            "/inductor/add",
            data=json.dumps(inductor_payload()),
            content_type="application/json",
        )

    def test_patches_one_field(self) -> None:
        response = self.client.patch(
            "/inductor/L-NRS4018T2R2",
            data=json.dumps({"current_rated_a": 2.5}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["inductor"]["current_rated_a"], 2.5)
        self.assertEqual(Inductor.objects.get(pk="L-NRS4018T2R2").tolerance_pc, 20.0)

    def test_put_requires_a_full_payload(self) -> None:
        response = self.client.put(
            "/inductor/L-NRS4018T2R2",
            data=json.dumps({"mfn": "Taiyo Yuden"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("mfn_pn", response.json()["errors"])

    def test_rejects_a_mismatched_part_number(self) -> None:
        response = self.client.patch(
            "/inductor/L-NRS4018T2R2",
            data=json.dumps({"pn": "L-OTHER"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("pn", response.json()["errors"])

    def test_deletes_the_inductor(self) -> None:
        response = self.client.delete("/inductor/L-NRS4018T2R2")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Inductor.objects.exists())
