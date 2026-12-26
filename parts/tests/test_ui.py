"""Tests for the management web UI served alongside the JSON API."""

import json
from collections.abc import Mapping
from typing import Any

from django.test import TestCase

from parts.models import Connector, Part
from parts.tests.factories import (
    capacitor_payload,
    connector_payload,
    microcontroller_payload,
    payload,
)
from services import (
    capacitor_service,
    connector_service,
    microcontroller_service,
    part_service,
    resistor_service,
)


def form_data(payload: Mapping[str, Any]) -> dict[str, str]:
    """Submit a payload the way the browser submits its form."""
    data: dict[str, str] = {}

    for name, value in payload.items():
        if isinstance(value, bool):
            if value:
                data[name] = "on"
        elif isinstance(value, (list, dict)):
            data[name] = json.dumps(value)
        elif value is not None:
            data[name] = str(value)

    return data


class CatalogueIndexTests(TestCase):
    def setUp(self) -> None:
        resistor_service.create_resistor(payload())
        capacitor_service.create_capacitor(capacitor_payload())
        connector_service.create_connector(connector_payload())

    def test_root_redirects_to_the_ui(self) -> None:
        response = self.client.get("/")

        self.assertRedirects(
            response, "/ui/", fetch_redirect_response=False, status_code=302
        )

    def test_lists_every_part_with_its_type(self) -> None:
        response = self.client.get("/ui/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "R-0603-10K-1")
        self.assertContains(response, "C-0603-100N-50-X7R-10")
        self.assertContains(response, "3220-10-0300-00")
        self.assertContains(response, "/ui/resistor/R-0603-10K-1/")
        self.assertContains(response, "/ui/connector/3220-10-0300-00/")
        self.assertContains(response, "3 parts")

    def test_filters_to_one_type(self) -> None:
        response = self.client.get("/ui/", {"type": "connector"})

        self.assertContains(response, "3220-10-0300-00")
        self.assertNotContains(response, "R-0603-10K-1")

    def test_searches_by_text(self) -> None:
        response = self.client.get("/ui/", {"q": "10k"})

        self.assertContains(response, "R-0603-10K-1")
        self.assertNotContains(response, "3220-10-0300-00")

    def test_searches_within_a_type(self) -> None:
        response = self.client.get("/ui/", {"type": "capacitor", "q": "KEMET"})

        self.assertContains(response, "C-0603-100N-50-X7R-10")

    def test_unknown_type_lists_everything(self) -> None:
        response = self.client.get("/ui/", {"type": "widget"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "R-0603-10K-1")

    def test_links_to_every_add_form(self) -> None:
        response = self.client.get("/ui/")

        for kind in ("resistor", "capacitor", "microcontroller", "connector", "part"):
            self.assertContains(response, f"/ui/new/{kind}/")


class EmptyCatalogueTests(TestCase):
    def test_reports_an_empty_catalogue(self) -> None:
        response = self.client.get("/ui/")

        self.assertContains(response, "No parts")


class AddFormTests(TestCase):
    def test_shows_the_resource_fields(self) -> None:
        response = self.client.get("/ui/new/capacitor/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "New capacitor")
        self.assertContains(response, 'name="pn"')
        self.assertContains(response, 'name="capacitance_f"')

    def test_creates_a_resistor(self) -> None:
        response = self.client.post("/ui/new/resistor/", form_data(payload()))

        self.assertRedirects(
            response,
            "/ui/resistor/R-0603-10K-1/",
            fetch_redirect_response=False,
            status_code=302,
        )
        self.assertEqual(resistor_service.get_resistor("R-0603-10K-1").value, 10000.0)

    def test_creates_a_capacitor_from_a_value_string(self) -> None:
        data = form_data(capacitor_payload())
        self.assertEqual(data["capacitance_f"], "100n")

        response = self.client.post("/ui/new/capacitor/", data)

        self.assertEqual(response.status_code, 302)
        self.assertAlmostEqual(
            capacitor_service.get_capacitor("C-0603-100N-50-X7R-10").capacitance_f,
            100e-9,
        )

    def test_creates_a_microcontroller_with_peripherals(self) -> None:
        response = self.client.post(
            "/ui/new/microcontroller/", form_data(microcontroller_payload())
        )

        self.assertEqual(response.status_code, 302)
        microcontroller = microcontroller_service.get_microcontroller(
            "U-LPC55S69-100-LQFP"
        )
        self.assertEqual(microcontroller.peripherals[0]["name"], "ADC")
        self.assertEqual(microcontroller.peripherals[0]["precision_bits"], 16)

    def test_creates_a_connector_with_a_checkbox(self) -> None:
        data = form_data(connector_payload(shielded=True))

        response = self.client.post("/ui/new/connector/", data)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(connector_service.get_connector("3220-10-0300-00").shielded)

    def test_adds_a_generic_part(self) -> None:
        response = self.client.post(
            "/ui/new/part/",
            {"pn": "P-1", "mfn": "ACME", "notes": "A generic part"},
        )

        self.assertEqual(response.status_code, 302)
        part = part_service.get_part("P-1")
        self.assertEqual(part.description(), "A generic part")
        self.assertEqual(part_service.part_type(part), "part")

    def test_reports_validation_errors_and_keeps_the_input(self) -> None:
        response = self.client.post(
            "/ui/new/connector/",
            form_data(connector_payload(family="JACK")),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "not a known connector family")
        self.assertContains(response, 'value="JACK"')
        self.assertEqual(Connector.objects.count(), 0)

    def test_rejects_a_non_numeric_number(self) -> None:
        response = self.client.post(
            "/ui/new/connector/",
            form_data(connector_payload(positions="ten")),
        )

        self.assertContains(response, "Must be a whole number")
        self.assertEqual(Connector.objects.count(), 0)

    def test_rejects_bad_json_in_an_array_field(self) -> None:
        response = self.client.post(
            "/ui/new/microcontroller/",
            form_data(microcontroller_payload(peripherals="not json")),
        )

        self.assertContains(response, "Must be valid JSON")
        self.assertEqual(Part.objects.count(), 0)

    def test_reports_a_duplicate_part_number(self) -> None:
        connector_service.create_connector(connector_payload())

        response = self.client.post(
            "/ui/new/connector/", form_data(connector_payload())
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertEqual(Connector.objects.count(), 1)

    def test_rejects_an_empty_required_field(self) -> None:
        data = form_data(capacitor_payload(pn=""))

        response = self.client.post("/ui/new/capacitor/", data)

        self.assertContains(response, "Must be a non-empty string")
        self.assertEqual(Part.objects.count(), 0)

    def test_unknown_resource_is_not_found(self) -> None:
        response = self.client.get("/ui/new/widget/")

        self.assertEqual(response.status_code, 404)


class EditFormTests(TestCase):
    def setUp(self) -> None:
        capacitor_service.create_capacitor(capacitor_payload())
        resistor_service.create_resistor(payload())
        connector_service.create_connector(connector_payload())

    def test_prefills_the_stored_values(self) -> None:
        response = self.client.get("/ui/capacitor/C-0603-100N-50-X7R-10/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="100n"')
        self.assertContains(response, 'value="KEMET"')
        self.assertContains(response, 'value="X7R"')
        self.assertContains(response, 'value="50.0"')

    def test_prefills_a_resistor_value_in_ohms_notation(self) -> None:
        response = self.client.get("/ui/resistor/R-0603-10K-1/")

        self.assertContains(response, 'value="10k"')

    def test_updates_a_field(self) -> None:
        data = form_data(
            connector_payload(pn="3220-10-0300-00", notes="Updated header")
        )

        response = self.client.post("/ui/connector/3220-10-0300-00/", data)

        self.assertRedirects(
            response,
            "/ui/connector/3220-10-0300-00/",
            fetch_redirect_response=False,
            status_code=302,
        )
        connector = connector_service.get_connector("3220-10-0300-00")
        self.assertEqual(connector.notes, "Updated header")

    def test_updates_a_capacitance_from_a_value_string(self) -> None:
        data = form_data(capacitor_payload(capacitance_f="4.7u"))

        response = self.client.post("/ui/capacitor/C-0603-100N-50-X7R-10/", data)

        self.assertEqual(response.status_code, 302)
        self.assertAlmostEqual(
            capacitor_service.get_capacitor("C-0603-100N-50-X7R-10").capacitance_f,
            4.7e-6,
        )

    def test_clears_an_optional_text_field(self) -> None:
        data = form_data(connector_payload(contact_finish=""))

        response = self.client.post("/ui/connector/3220-10-0300-00/", data)

        self.assertEqual(response.status_code, 302)
        connector = connector_service.get_connector("3220-10-0300-00")
        self.assertEqual(connector.contact_finish, "")

    def test_reports_validation_errors_and_keeps_the_input(self) -> None:
        data = form_data(
            connector_payload(pn="3220-10-0300-00", family="JACK", notes="Edited")
        )

        response = self.client.post("/ui/connector/3220-10-0300-00/", data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "not a known connector family")
        self.assertContains(response, 'value="Edited"')
        connector = connector_service.get_connector("3220-10-0300-00")
        self.assertEqual(connector.family, "HEADER")

    def test_rejects_an_emptied_required_number(self) -> None:
        data = form_data(capacitor_payload(voltage_v=""))

        response = self.client.post("/ui/capacitor/C-0603-100N-50-X7R-10/", data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Must be a number")
        self.assertEqual(
            capacitor_service.get_capacitor("C-0603-100N-50-X7R-10").voltage_v, 50.0
        )

    def test_missing_part_is_not_found(self) -> None:
        response = self.client.get("/ui/capacitor/NOPE/")

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "No capacitor with part number", status_code=404)

    def test_unknown_resource_is_not_found(self) -> None:
        response = self.client.get("/ui/widget/R-0603-10K-1/")

        self.assertEqual(response.status_code, 404)


class DeleteTests(TestCase):
    def setUp(self) -> None:
        connector_service.create_connector(connector_payload())

    def test_deletes_the_part_and_its_shared_row(self) -> None:
        response = self.client.post("/ui/connector/3220-10-0300-00/delete/")

        self.assertRedirects(
            response, "/ui/", fetch_redirect_response=False, status_code=302
        )
        self.assertFalse(Connector.objects.filter(pk="3220-10-0300-00").exists())
        self.assertFalse(Part.objects.filter(pk="3220-10-0300-00").exists())

    def test_get_is_not_allowed(self) -> None:
        response = self.client.get("/ui/connector/3220-10-0300-00/delete/")

        self.assertEqual(response.status_code, 405)

    def test_missing_part_is_not_found(self) -> None:
        response = self.client.post("/ui/connector/NOPE/delete/")

        self.assertEqual(response.status_code, 404)


class ConstraintsFormTests(TestCase):
    def test_stores_constraints_from_the_json_text(self) -> None:
        response = self.client.post(
            "/ui/new/part/",
            {"pn": "P-1", "rule": "SPEC_OK", "constraints": '{"height_mm": 1.25}'},
        )

        self.assertEqual(response.status_code, 302)
        part = part_service.get_part("P-1")
        self.assertEqual(part.rule, "SPEC_OK")
        self.assertEqual(part.constraints, {"height_mm": 1.25})

    def test_reports_invalid_constraints_json(self) -> None:
        response = self.client.post(
            "/ui/new/part/", {"pn": "P-1", "constraints": "[1, 2]"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Must be a JSON object")
        self.assertFalse(Part.objects.filter(pk="P-1").exists())

    def test_rule_renders_as_a_select(self) -> None:
        response = self.client.get("/ui/new/resistor/")

        self.assertContains(response, '<select id="id_rule" name="rule">')
        self.assertContains(response, '<option value="SPEC_OK"')
