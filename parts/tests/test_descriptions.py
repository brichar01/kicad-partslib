"""Descriptions are rendered from the properties, never stored."""

from django.test import TestCase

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
    microcontroller_service,
    part_service,
    regulator_service,
    resistor_service,
)
from services.payloads import Payload


class ResistorDescriptionTests(TestCase):
    def test_renders_the_parameters(self) -> None:
        resistor = resistor_service.create_resistor(payload())
        self.assertEqual(
            resistor.description(),
            "RES 10k 1% 1/10W 0603 thick film 100ppm/K",
        )

    def test_masked_fields_are_left_out(self) -> None:
        resistor = resistor_service.create_resistor(
            payload(
                pn="R-0603-0R-1",
                value="0",
                constraints={
                    "tolerance_pc": False,
                    "power_w": False,
                    "temperature_coef_ppm": False,
                },
            )
        )
        self.assertEqual(resistor.description(), "RES 0R 0603 thick film")

    def test_renders_the_construction(self) -> None:
        resistor = resistor_service.create_resistor(
            payload(pn="R-0603-10K-1-CS", construction="CURRENT_SENSE")
        )
        self.assertEqual(
            resistor.description(),
            "RES 10k 1% 1/10W 0603 current sense 100ppm/K",
        )


class CapacitorDescriptionTests(TestCase):
    def test_renders_a_ceramic(self) -> None:
        capacitor = capacitor_service.create_capacitor(capacitor_payload())
        self.assertEqual(capacitor.description(), "CAP 100nF 50V X7R 10% 0603")

    def test_renders_an_electrolytic_in_microfarads(self) -> None:
        capacitor = capacitor_service.create_capacitor(
            capacitor_payload(
                pn="C-D10L10.5-1000U-10-ELEC-20",
                capacitance_f="1000u",
                voltage_v=10.0,
                tolerance_pc=20.0,
                dielectric="ELECTROLYTIC",
                series="WCAP-ASLI",
                package="SMD 10 x 10.5 mm",
            )
        )
        self.assertEqual(
            capacitor.description(),
            "CAP 1000uF 10V aluminium electrolytic 20% SMD 10 x 10.5 mm",
        )

    def test_renders_the_optional_parameters(self) -> None:
        capacitor = capacitor_service.create_capacitor(
            capacitor_payload(
                dielectric="ELECTROLYTIC",
                capacitance_f="100u",
                package="SMD 6.3 x 5.5 mm",
                esr_ohm=0.5,
                ripple_current_a=1.2,
                endurance_hours=2000,
                height_mm=5.5,
            )
        )
        self.assertEqual(
            capacitor.description(),
            "CAP 100uF 50V aluminium electrolytic 10% SMD 6.3 x 5.5 mm "
            "ESR 500mΩ ripple 1.2A 2000h 5.5mm high",
        )

    def test_esr_is_masked_out_when_the_part_does_not_care(self) -> None:
        capacitor = capacitor_service.create_capacitor(
            capacitor_payload(esr_ohm=0.1, constraints={"esr_ohm": False})
        )
        self.assertEqual(capacitor.description(), "CAP 100nF 50V X7R 10% 0603")


class OtherFamilyDescriptionTests(TestCase):
    def test_renders_an_inductor(self) -> None:
        inductor = inductor_service.create_inductor(inductor_payload())
        self.assertEqual(
            inductor.description(),
            "IND 2.2uH 20% 2.2A Isat 3A DCR 50.4mΩ SMD 4.0 x 4.0 x 1.8 mm",
        )

    def test_renders_a_regulator(self) -> None:
        regulator = regulator_service.create_regulator(regulator_payload())
        self.assertEqual(
            regulator.description(),
            "REG BUCK 2.5-5.5V in 0.6-5.5V out 2A SOT-23-5",
        )

    def test_renders_a_microcontroller(self) -> None:
        microcontroller = microcontroller_service.create_microcontroller(
            microcontroller_payload(processor_count=1)
        )
        self.assertEqual(
            microcontroller.description(),
            "MCU ARM Cortex-M33 150MHz 640KB flash 320KB RAM 64 GPIO LQFP-100",
        )

    def test_renders_a_multi_processor_microcontroller(self) -> None:
        microcontroller = microcontroller_service.create_microcontroller(
            microcontroller_payload()
        )
        self.assertTrue(
            microcontroller.description().startswith("MCU 2x ARM Cortex-M33 ")
        )

    def test_renders_a_connector(self) -> None:
        connector = connector_service.create_connector(connector_payload())
        self.assertEqual(
            connector.description(),
            "CONN HEADER 10P 2x5 1.27mm SMT straight 1A 50V CNC 3220",
        )


class PlainPartDescriptionTests(TestCase):
    def test_falls_back_to_the_notes(self) -> None:
        part = part_service.create_part(
            Payload({"pn": "P-1", "notes": "  A generic part \n"})
        )
        self.assertEqual(part.description(), "A generic part")

    def test_is_empty_without_notes(self) -> None:
        part = part_service.create_part(Payload({"pn": "P-1"}))
        self.assertEqual(part.description(), "")


class TypedPartThroughTheBaseServiceTests(TestCase):
    def test_renders_through_the_base_model(self) -> None:
        resistor_service.create_resistor(payload())

        part = part_service.get_part("R-0603-10K-1")

        self.assertEqual(
            part.description(),
            "RES 10k 1% 1/10W 0603 thick film 100ppm/K",
        )
        self.assertEqual(
            part_service.part_data(part)["description"],
            "RES 10k 1% 1/10W 0603 thick film 100ppm/K",
        )
