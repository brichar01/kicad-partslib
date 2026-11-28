import json

from django.test import TestCase

from parts.models import Regulator
from parts.tests.factories import regulator_payload


class RegulatorCreateTests(TestCase):
    def test_adds_a_regulator(self) -> None:
        response = self.client.post(
            "/regulator/add",
            data=json.dumps(regulator_payload()),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        regulator = response.json()["regulator"]
        self.assertEqual(regulator["pn"], "U-TLV62569DBVR")
        self.assertEqual(regulator["topology"], "BUCK")
        self.assertEqual(regulator["output_current_max_a"], 2.0)
        self.assertEqual(regulator["quiescent_current_a"], 35e-6)

    def test_reports_validation_errors(self) -> None:
        response = self.client.post(
            "/regulator/add",
            data=json.dumps(regulator_payload(topology="diode")),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("topology", response.json()["errors"])

    def test_reports_cross_field_errors(self) -> None:
        response = self.client.post(
            "/regulator/add",
            data=json.dumps(
                regulator_payload(input_voltage_min_v=12.0, input_voltage_max_v=5.0)
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("input_voltage_max_v", response.json()["errors"])

    def test_rejects_a_duplicate_part_number(self) -> None:
        payload = json.dumps(regulator_payload())
        self.client.post(
            "/regulator/add", data=payload, content_type="application/json"
        )
        response = self.client.post(
            "/regulator/add", data=payload, content_type="application/json"
        )

        self.assertEqual(response.status_code, 409)
        self.assertIn("pn", response.json()["errors"])


class RegulatorQueryTests(TestCase):
    def setUp(self) -> None:
        for pn, topology, package in (
            ("U-A", "BUCK", "SOT-23-5"),
            ("U-B", "LDO", "DFN-12"),
        ):
            self.client.post(
                "/regulator/add",
                data=json.dumps(
                    regulator_payload(pn=pn, topology=topology, package=package)
                ),
                content_type="application/json",
            )

    def test_lists_every_regulator(self) -> None:
        response = self.client.get("/regulator/list")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [part["pn"] for part in response.json()["regulators"]],
            ["U-A", "U-B"],
        )

    def test_filters_regulators(self) -> None:
        response = self.client.post(
            "/regulator/filter",
            data=json.dumps({"topology": "LDO"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [part["pn"] for part in response.json()["regulators"]], ["U-B"]
        )

    def test_gets_one_regulator(self) -> None:
        response = self.client.get("/regulator/U-B")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["regulator"]["package"], "DFN-12")

    def test_unknown_regulator_is_not_found(self) -> None:
        response = self.client.get("/regulator/nope")

        self.assertEqual(response.status_code, 404)
        self.assertIn("No regulator", response.json()["errors"]["pn"][0])


class RegulatorUpdateDeleteTests(TestCase):
    def setUp(self) -> None:
        self.client.post(
            "/regulator/add",
            data=json.dumps(regulator_payload()),
            content_type="application/json",
        )

    def test_patches_one_field(self) -> None:
        response = self.client.patch(
            "/regulator/U-TLV62569DBVR",
            data=json.dumps({"efficiency_pc": 94.0}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["regulator"]["efficiency_pc"], 94.0)
        self.assertEqual(Regulator.objects.get(pk="U-TLV62569DBVR").topology, "BUCK")

    def test_put_requires_a_full_payload(self) -> None:
        response = self.client.put(
            "/regulator/U-TLV62569DBVR",
            data=json.dumps({"mfn": "Texas Instruments"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("mfn_pn", response.json()["errors"])

    def test_rejects_a_mismatched_part_number(self) -> None:
        response = self.client.patch(
            "/regulator/U-TLV62569DBVR",
            data=json.dumps({"pn": "U-OTHER"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("pn", response.json()["errors"])

    def test_deletes_the_regulator(self) -> None:
        response = self.client.delete("/regulator/U-TLV62569DBVR")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Regulator.objects.exists())
