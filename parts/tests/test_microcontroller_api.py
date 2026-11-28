import json

from django.test import TestCase

from parts.models import Microcontroller
from parts.tests.factories import microcontroller_payload


class MicrocontrollerCreateTests(TestCase):
    def test_adds_a_microcontroller(self) -> None:
        response = self.client.post(
            "/microcontroller/add",
            data=json.dumps(microcontroller_payload()),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        microcontroller = response.json()["microcontroller"]
        self.assertEqual(microcontroller["pn"], "U-LPC55S69-100-LQFP")
        self.assertEqual(microcontroller["processor_count"], 2)
        self.assertEqual(microcontroller["speed_mhz"], 150.0)
        self.assertEqual(
            microcontroller["peripherals"][0],
            {"name": "ADC", "count": 1, "precision_bits": 16},
        )

    def test_reports_validation_errors(self) -> None:
        response = self.client.post(
            "/microcontroller/add",
            data=json.dumps(microcontroller_payload(uart_count=1.5)),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("uart_count", response.json()["errors"])

    def test_reports_peripheral_errors(self) -> None:
        response = self.client.post(
            "/microcontroller/add",
            data=json.dumps(
                microcontroller_payload(
                    peripherals=[{"name": "ADC", "count": 1}],
                )
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("peripherals", response.json()["errors"])

    def test_rejects_a_duplicate_part_number(self) -> None:
        payload = json.dumps(microcontroller_payload())
        self.client.post(
            "/microcontroller/add", data=payload, content_type="application/json"
        )
        response = self.client.post(
            "/microcontroller/add", data=payload, content_type="application/json"
        )

        self.assertEqual(response.status_code, 409)
        self.assertIn("pn", response.json()["errors"])


class MicrocontrollerQueryTests(TestCase):
    def setUp(self) -> None:
        for pn, processor, package in (
            ("U-A", "ARM Cortex-M33", "LQFP-100"),
            ("U-B", "ARM Cortex-M0+", "QFN-32"),
        ):
            self.client.post(
                "/microcontroller/add",
                data=json.dumps(
                    microcontroller_payload(pn=pn, processor=processor, package=package)
                ),
                content_type="application/json",
            )

    def test_lists_every_microcontroller(self) -> None:
        response = self.client.get("/microcontroller/list")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [part["pn"] for part in response.json()["microcontrollers"]],
            ["U-A", "U-B"],
        )

    def test_filters_microcontrollers(self) -> None:
        response = self.client.post(
            "/microcontroller/filter",
            data=json.dumps({"processor": "ARM Cortex-M0+"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [part["pn"] for part in response.json()["microcontrollers"]], ["U-B"]
        )

    def test_gets_one_microcontroller(self) -> None:
        response = self.client.get("/microcontroller/U-B")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["microcontroller"]["package"], "QFN-32")

    def test_unknown_microcontroller_is_not_found(self) -> None:
        response = self.client.get("/microcontroller/nope")

        self.assertEqual(response.status_code, 404)
        self.assertIn("No microcontroller", response.json()["errors"]["pn"][0])


class MicrocontrollerUpdateDeleteTests(TestCase):
    def setUp(self) -> None:
        self.client.post(
            "/microcontroller/add",
            data=json.dumps(microcontroller_payload()),
            content_type="application/json",
        )

    def test_patches_one_field(self) -> None:
        response = self.client.patch(
            "/microcontroller/U-LPC55S69-100-LQFP",
            data=json.dumps({"speed_mhz": 96.0}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["microcontroller"]["speed_mhz"], 96.0)
        self.assertEqual(
            Microcontroller.objects.get(pk="U-LPC55S69-100-LQFP").processor,
            "ARM Cortex-M33",
        )

    def test_put_requires_a_full_payload(self) -> None:
        response = self.client.put(
            "/microcontroller/U-LPC55S69-100-LQFP",
            data=json.dumps({"mfn": "Microchip"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("mfn_pn", response.json()["errors"])

    def test_rejects_a_mismatched_part_number(self) -> None:
        response = self.client.patch(
            "/microcontroller/U-LPC55S69-100-LQFP",
            data=json.dumps({"pn": "U-OTHER"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("pn", response.json()["errors"])

    def test_deletes_the_microcontroller(self) -> None:
        response = self.client.delete("/microcontroller/U-LPC55S69-100-LQFP")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Microcontroller.objects.exists())
