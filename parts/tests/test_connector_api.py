import json

from django.test import TestCase

from parts.models import Connector
from parts.tests.factories import connector_payload


class ConnectorCreateTests(TestCase):
    def test_adds_a_connector(self) -> None:
        response = self.client.post(
            "/connector/add",
            data=json.dumps(connector_payload()),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        connector = response.json()["connector"]
        self.assertEqual(connector["pn"], "3220-10-0300-00")
        self.assertEqual(connector["family"], "HEADER")
        self.assertEqual(connector["positions"], 10)
        self.assertEqual(connector["rows"], 2)
        self.assertEqual(connector["pitch_mm"], 1.27)
        self.assertEqual(connector["mating_pn"], "32.30-XX-0101-00")

    def test_reports_validation_errors(self) -> None:
        response = self.client.post(
            "/connector/add",
            data=json.dumps(connector_payload(family="JACK")),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("family", response.json()["errors"])

    def test_reports_cross_field_errors(self) -> None:
        response = self.client.post(
            "/connector/add",
            data=json.dumps(connector_payload(positions=7, rows=2)),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("positions", response.json()["errors"])

    def test_rejects_a_duplicate_part_number(self) -> None:
        payload = json.dumps(connector_payload())
        self.client.post(
            "/connector/add", data=payload, content_type="application/json"
        )
        response = self.client.post(
            "/connector/add", data=payload, content_type="application/json"
        )

        self.assertEqual(response.status_code, 409)
        self.assertIn("pn", response.json()["errors"])


class ConnectorQueryTests(TestCase):
    def setUp(self) -> None:
        for pn, family, positions, rows in (
            ("C-A", "HEADER", 10, 2),
            ("C-B", "TERMINAL_BLOCK", 3, 1),
        ):
            self.client.post(
                "/connector/add",
                data=json.dumps(
                    connector_payload(
                        pn=pn, family=family, positions=positions, rows=rows
                    )
                ),
                content_type="application/json",
            )

    def test_lists_every_connector(self) -> None:
        response = self.client.get("/connector/list")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [part["pn"] for part in response.json()["connectors"]],
            ["C-A", "C-B"],
        )

    def test_filters_connectors(self) -> None:
        response = self.client.post(
            "/connector/filter",
            data=json.dumps({"family": "TERMINAL_BLOCK"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [part["pn"] for part in response.json()["connectors"]], ["C-B"]
        )

    def test_gets_one_connector(self) -> None:
        response = self.client.get("/connector/C-B")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["connector"]["family"], "TERMINAL_BLOCK")

    def test_unknown_connector_is_not_found(self) -> None:
        response = self.client.get("/connector/nope")

        self.assertEqual(response.status_code, 404)
        self.assertIn("No connector", response.json()["errors"]["pn"][0])


class ConnectorUpdateDeleteTests(TestCase):
    def setUp(self) -> None:
        self.client.post(
            "/connector/add",
            data=json.dumps(connector_payload()),
            content_type="application/json",
        )

    def test_patches_one_field(self) -> None:
        response = self.client.patch(
            "/connector/3220-10-0300-00",
            data=json.dumps({"pitch_mm": 2.0}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["connector"]["pitch_mm"], 2.0)
        self.assertEqual(Connector.objects.get(pk="3220-10-0300-00").mating_cycles, 500)

    def test_put_requires_a_full_payload(self) -> None:
        response = self.client.put(
            "/connector/3220-10-0300-00",
            data=json.dumps({"mfn": "CnC Tech"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("positions", response.json()["errors"])

    def test_rejects_a_mismatched_part_number(self) -> None:
        response = self.client.patch(
            "/connector/3220-10-0300-00",
            data=json.dumps({"pn": "C-OTHER"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("pn", response.json()["errors"])

    def test_deletes_the_connector(self) -> None:
        response = self.client.delete("/connector/3220-10-0300-00")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Connector.objects.exists())
