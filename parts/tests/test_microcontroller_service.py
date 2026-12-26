from dataclasses import asdict

from django.core.exceptions import ValidationError
from django.test import TestCase

from parts.models import Microcontroller, Part
from parts.tests.factories import microcontroller_payload
from services import microcontroller_service, part_service
from services.payloads import Payload


class CreateMicrocontrollerTests(TestCase):
    def test_creates_part_and_microcontroller_rows(self) -> None:
        microcontroller = microcontroller_service.create_microcontroller(
            microcontroller_payload()
        )

        self.assertEqual(microcontroller.pk, "U-LPC55S69-100-LQFP")
        self.assertTrue(Part.objects.filter(pk="U-LPC55S69-100-LQFP").exists())
        self.assertTrue(
            Microcontroller.objects.filter(pk="U-LPC55S69-100-LQFP").exists()
        )
        self.assertEqual(microcontroller.processor, "ARM Cortex-M33")
        self.assertEqual(microcontroller.processor_count, 2)
        self.assertEqual(microcontroller.speed_mhz, 150.0)
        self.assertEqual(microcontroller.program_memory_kb, 640.0)
        self.assertEqual(microcontroller.ram_kb, 320.0)
        self.assertEqual(microcontroller.uart_count, 8)
        self.assertEqual(microcontroller.gpio_count, 64)
        self.assertEqual(microcontroller.oscillator, "internal RC")
        self.assertEqual(microcontroller.package, "LQFP-100")

    def test_stores_the_peripheral_array(self) -> None:
        microcontroller = microcontroller_service.create_microcontroller(
            microcontroller_payload()
        )

        self.assertEqual(
            microcontroller.peripherals,
            [
                {"name": "ADC", "count": 1, "precision_bits": 16},
                {"name": "DAC", "count": 1, "precision_bits": 10},
                {"name": "UART", "count": 8},
                {"name": "SPI", "count": 9},
                {"name": "I2C", "count": 8},
            ],
        )

    def test_strips_whitespace(self) -> None:
        microcontroller = microcontroller_service.create_microcontroller(
            microcontroller_payload(
                pn=" U-1 ",
                processor=" ARM Cortex-M0+ ",
                peripherals=[{"name": " uart ", "count": 2}],
            )
        )
        self.assertEqual(microcontroller.pn, "U-1")
        self.assertEqual(microcontroller.processor, "ARM Cortex-M0+")
        self.assertEqual(microcontroller.peripherals, [{"name": "uart", "count": 2}])

    def test_peripherals_default_to_an_empty_list(self) -> None:
        data = microcontroller_payload()
        del data["peripherals"]

        microcontroller = microcontroller_service.create_microcontroller(data)
        self.assertEqual(microcontroller.peripherals, [])

    def test_source_is_optional(self) -> None:
        microcontroller = microcontroller_service.create_microcontroller(
            microcontroller_payload(source="")
        )
        self.assertEqual(microcontroller.source, "")

    def test_reports_every_invalid_field_at_once(self) -> None:
        data = microcontroller_payload(
            pn="",
            mfn="   ",
            processor=" ",
            processor_count=0,
            speed_mhz=0,
            program_memory_kb=0,
            ram_kb=0,
            uart_count=65,
            gpio_count=4096,
            oscillator="",
            package="",
            peripherals="ADC",
            schematic="benri-projects",
            footprint="LQFP-100",
        )
        with self.assertRaises(ValidationError) as ctx:
            microcontroller_service.create_microcontroller(data)

        self.assertEqual(
            set(ctx.exception.message_dict),
            {
                "pn",
                "mfn",
                "processor",
                "processor_count",
                "speed_mhz",
                "program_memory_kb",
                "ram_kb",
                "uart_count",
                "gpio_count",
                "oscillator",
                "package",
                "peripherals",
                "schematic",
                "footprint",
            },
        )
        self.assertFalse(Part.objects.exists())

    def test_reports_missing_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            microcontroller_service.create_microcontroller(Payload({"pn": "only-pn"}))

        missing = set(ctx.exception.message_dict)
        for field in (
            "mfn",
            "processor",
            "processor_count",
            "speed_mhz",
            "program_memory_kb",
            "ram_kb",
            "uart_count",
            "gpio_count",
            "oscillator",
            "package",
        ):
            self.assertIn(field, missing)

    def test_rejects_fractional_counts(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            microcontroller_service.create_microcontroller(
                microcontroller_payload(uart_count=2.5)
            )
        self.assertIn("uart_count", ctx.exception.message_dict)

    def test_rejects_an_adc_without_precision(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            microcontroller_service.create_microcontroller(
                microcontroller_payload(
                    peripherals=[{"name": "ADC", "count": 1}],
                )
            )
        self.assertIn("peripherals", ctx.exception.message_dict)

    def test_rejects_precision_on_other_peripherals(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            microcontroller_service.create_microcontroller(
                microcontroller_payload(
                    peripherals=[
                        {"name": "UART", "count": 2, "precision_bits": 8},
                    ],
                )
            )
        self.assertIn("peripherals", ctx.exception.message_dict)

    def test_rejects_duplicate_part_number(self) -> None:
        microcontroller_service.create_microcontroller(microcontroller_payload())
        with self.assertRaises(ValidationError) as ctx:
            microcontroller_service.create_microcontroller(microcontroller_payload())
        self.assertIn("pn", ctx.exception.message_dict)


class QueryMicrocontrollerTests(TestCase):
    def setUp(self) -> None:
        microcontroller_service.create_microcontroller(
            microcontroller_payload(pn="U-B", processor="ARM Cortex-M0+")
        )
        microcontroller_service.create_microcontroller(
            microcontroller_payload(pn="U-A", processor="ARM Cortex-M33")
        )

    def test_get_microcontroller(self) -> None:
        self.assertEqual(microcontroller_service.get_microcontroller("U-A").pn, "U-A")

    def test_get_missing_microcontroller_raises(self) -> None:
        with self.assertRaises(Microcontroller.DoesNotExist):
            microcontroller_service.get_microcontroller("nope")

    def test_list_microcontrollers_is_ordered_by_pn(self) -> None:
        self.assertEqual(
            [part.pn for part in microcontroller_service.list_microcontrollers()],
            ["U-A", "U-B"],
        )

    def test_list_microcontrollers_filters(self) -> None:
        self.assertEqual(
            [
                part.pn
                for part in microcontroller_service.list_microcontrollers(
                    {"processor": "ARM Cortex-M0+"}
                )
            ],
            ["U-B"],
        )


class UpdateMicrocontrollerTests(TestCase):
    def setUp(self) -> None:
        microcontroller_service.create_microcontroller(microcontroller_payload())

    def test_partial_update_only_touches_given_fields(self) -> None:
        microcontroller = microcontroller_service.update_microcontroller(
            "U-LPC55S69-100-LQFP", Payload({"speed_mhz": 96.0, "package": "LQFP-64"})
        )
        self.assertEqual(microcontroller.speed_mhz, 96.0)
        self.assertEqual(microcontroller.package, "LQFP-64")
        self.assertEqual(microcontroller.processor, "ARM Cortex-M33")

    def test_updates_the_peripheral_array(self) -> None:
        microcontroller = microcontroller_service.update_microcontroller(
            "U-LPC55S69-100-LQFP",
            Payload(
                {"peripherals": [{"name": "ADC", "count": 2, "precision_bits": 12}]}
            ),
        )
        self.assertEqual(
            microcontroller.peripherals,
            [{"name": "ADC", "count": 2, "precision_bits": 12}],
        )

    def test_invalid_update_does_not_save(self) -> None:
        with self.assertRaises(ValidationError):
            microcontroller_service.update_microcontroller(
                "U-LPC55S69-100-LQFP", Payload({"processor": "", "gpio_count": 5000})
            )
        self.assertEqual(
            microcontroller_service.get_microcontroller(
                "U-LPC55S69-100-LQFP"
            ).processor,
            "ARM Cortex-M33",
        )

    def test_full_update_requires_all_fields(self) -> None:
        with self.assertRaises(ValidationError):
            microcontroller_service.update_microcontroller(
                "U-LPC55S69-100-LQFP",
                Payload({"pn": "U-LPC55S69-100-LQFP"}),
                partial=False,
            )

    def test_update_missing_microcontroller_raises(self) -> None:
        with self.assertRaises(Microcontroller.DoesNotExist):
            microcontroller_service.update_microcontroller(
                "nope", Payload({"speed_mhz": 96.0})
            )


class DeleteMicrocontrollerTests(TestCase):
    def test_deletes_both_rows(self) -> None:
        microcontroller_service.create_microcontroller(microcontroller_payload())
        microcontroller_service.delete_microcontroller("U-LPC55S69-100-LQFP")
        self.assertFalse(Microcontroller.objects.exists())
        self.assertFalse(Part.objects.exists())

    def test_delete_missing_microcontroller_raises(self) -> None:
        with self.assertRaises(Microcontroller.DoesNotExist):
            microcontroller_service.delete_microcontroller("nope")


class FilterMicrocontrollerTests(TestCase):
    def setUp(self) -> None:
        microcontroller_service.create_microcontroller(
            microcontroller_payload(pn="U-A", processor="ARM Cortex-M33")
        )
        microcontroller_service.create_microcontroller(
            microcontroller_payload(
                pn="U-B",
                mfn="Microchip",
                mfn_pn="ATSAMD51J20A",
                processor="ARM Cortex-M4F",
                processor_count=1,
                speed_mhz=120.0,
                program_memory_kb=1024.0,
                ram_kb=192.0,
                uart_count=6,
                gpio_count=51,
                oscillator="external crystal",
                package="QFN-64",
            )
        )

    def test_empty_filter_returns_everything(self) -> None:
        self.assertEqual(
            [
                part.pn
                for part in microcontroller_service.filter_microcontrollers(Payload({}))
            ],
            ["U-A", "U-B"],
        )

    def test_filters_by_processor(self) -> None:
        self.assertEqual(
            [
                part.pn
                for part in microcontroller_service.filter_microcontrollers(
                    Payload({"processor": "ARM Cortex-M4F"})
                )
            ],
            ["U-B"],
        )

    def test_filters_by_multiple_fields(self) -> None:
        self.assertEqual(
            [
                part.pn
                for part in microcontroller_service.filter_microcontrollers(
                    Payload({"mfn": "Microchip", "gpio_count": 51})
                )
            ],
            ["U-B"],
        )

    def test_filters_by_number(self) -> None:
        self.assertEqual(
            [
                part.pn
                for part in microcontroller_service.filter_microcontrollers(
                    Payload({"speed_mhz": 120.0})
                )
            ],
            ["U-B"],
        )

    def test_no_match_returns_empty_list(self) -> None:
        self.assertEqual(
            microcontroller_service.filter_microcontrollers(Payload({"pn": "nope"})), []
        )

    def test_rejects_unknown_fields(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            microcontroller_service.filter_microcontrollers(
                Payload({"colour": "blue", "foo": 1})
            )
        messages = ctx.exception.messages
        self.assertTrue(any("colour" in message for message in messages))
        self.assertTrue(any("foo" in message for message in messages))

    def test_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            microcontroller_service.filter_microcontrollers(
                Payload({"speed_mhz": 0, "uart_count": 1.5})
            )
        self.assertEqual(set(ctx.exception.message_dict), {"speed_mhz", "uart_count"})


class PartIntegrationTests(TestCase):
    def test_a_microcontroller_is_a_typed_part(self) -> None:
        microcontroller_service.create_microcontroller(microcontroller_payload())
        part = part_service.get_part("U-LPC55S69-100-LQFP")

        self.assertEqual(part_service.part_type(part), "microcontroller")
        self.assertEqual(
            [
                part.pn
                for part in part_service.filter_parts(
                    Payload({"type": "microcontroller"})
                )
            ],
            ["U-LPC55S69-100-LQFP"],
        )


class SerializationTests(TestCase):
    def test_microcontroller_response_contains_all_fields(self) -> None:
        microcontroller = microcontroller_service.create_microcontroller(
            microcontroller_payload()
        )
        self.assertEqual(
            asdict(microcontroller_service.microcontroller_response(microcontroller)),
            {
                "pn": "U-LPC55S69-100-LQFP",
                "mfn": "NXP",
                "mfn_pn": "LPC55S69JBD100K",
                "processor": "ARM Cortex-M33",
                "processor_count": 2,
                "speed_mhz": 150.0,
                "program_memory_kb": 640.0,
                "ram_kb": 320.0,
                "uart_count": 8,
                "gpio_count": 64,
                "peripherals": [
                    {"name": "ADC", "count": 1, "precision_bits": 16},
                    {"name": "DAC", "count": 1, "precision_bits": 10},
                    {"name": "UART", "count": 8},
                    {"name": "SPI", "count": 9},
                    {"name": "I2C", "count": 8},
                ],
                "oscillator": "internal RC",
                "package": "LQFP-100",
                "datasheet": "https://example.com/lpc55s69.pdf",
                "description": "MCU 2x ARM Cortex-M33 150MHz 640KB flash 320KB RAM 64 GPIO LQFP-100",
                "notes": "Dual-core Cortex-M33 microcontroller, 150 MHz",
                "rule": "LOCKED",
                "constraints": {},
                "schematic": "MCU_NXP_LPC:LPC55S69JBD100",
                "footprint": "Package_QFP:LQFP-100_14x14mm_P0.5mm",
                "source": "Digi-Key 568-LPC55S69JBD100K-ND",
            },
        )
