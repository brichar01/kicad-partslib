from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings

from parts import kicad_libraries
from parts.validators.part import footprint_validator, schematic_validator

#: Test data: a miniature KiCad library pair kept out of the tests themselves.
STATIC_LIBRARIES = Path(__file__).parent / "static" / "kicad-libs"
SYMBOL_LIBRARY = STATIC_LIBRARIES / "testlib.kicad_sym"
FOOTPRINT_LIBRARY = STATIC_LIBRARIES / "testlib.pretty"
WRAPPED_FOOTPRINT_LIBRARY = STATIC_LIBRARIES / "wrapped.pretty"
QUOTED_LIBRARY = STATIC_LIBRARIES / "quoted.kicad_sym"


class StaticLibraryTestCase(SimpleTestCase):
    """Point the validators at the static test libraries."""

    library_name = "testlib"

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.settings_override = override_settings(
            KICAD_LIBRARY=cls.library_name,
            KICAD_SYMBOL_LIBRARY=str(SYMBOL_LIBRARY),
            KICAD_FOOTPRINT_LIBRARY=str(FOOTPRINT_LIBRARY),
        )
        cls.settings_override.enable()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.settings_override.disable()
        super().tearDownClass()


class SymbolIndexTests(StaticLibraryTestCase):
    def test_reads_top_level_symbol_names_only(self) -> None:
        self.assertEqual(
            kicad_libraries.symbol_names(SYMBOL_LIBRARY), {"ALPHA", "BETA_TWO"}
        )

    def test_reads_footprint_names(self) -> None:
        self.assertEqual(
            kicad_libraries.footprint_names(FOOTPRINT_LIBRARY), {"ALPHA", "BETA_TWO"}
        )

    def test_reads_a_footprint_wrapped_in_a_library_container(self) -> None:
        self.assertEqual(
            kicad_libraries.footprint_names(WRAPPED_FOOTPRINT_LIBRARY), {"GAMMA"}
        )

    def test_ignores_quoted_tokens_that_look_like_tokens(self) -> None:
        self.assertEqual(kicad_libraries.symbol_names(QUOTED_LIBRARY), {"REAL"})

    def test_missing_symbol_library_raises(self) -> None:
        with self.assertRaises(kicad_libraries.LibraryUnavailable):
            kicad_libraries.symbol_names(STATIC_LIBRARIES / "nope.kicad_sym")

    def test_missing_footprint_library_raises(self) -> None:
        with self.assertRaises(kicad_libraries.LibraryUnavailable):
            kicad_libraries.footprint_names(STATIC_LIBRARIES / "nope.pretty")


class SymbolValidatorTests(StaticLibraryTestCase):
    def test_accepts_known_symbol(self) -> None:
        schematic_validator("testlib:ALPHA")
        schematic_validator("testlib:BETA_TWO")

    def test_rejects_unknown_symbol_and_suggests(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            schematic_validator("testlib:ALPA")
        self.assertIn("Did you mean 'ALPHA'", str(ctx.exception))

    def test_rejects_unknown_symbol_without_suggestion(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            schematic_validator("testlib:ZZZZZZ")
        self.assertNotIn("Did you mean", str(ctx.exception))

    def test_rejects_malformed_identifier(self) -> None:
        with self.assertRaises(ValidationError):
            schematic_validator("testlib:ALPHA:BETA")

    def test_other_libraries_are_syntax_checked_only(self) -> None:
        schematic_validator("Device:R")

    def test_reports_unavailable_library(self) -> None:
        with override_settings(
            KICAD_SYMBOL_LIBRARY=str(STATIC_LIBRARIES / "nope.kicad_sym")
        ):
            with self.assertRaises(ValidationError) as ctx:
                schematic_validator("testlib:ALPHA")
        self.assertIn("Cannot validate schematic symbols", str(ctx.exception))


class FootprintValidatorTests(StaticLibraryTestCase):
    def test_accepts_known_footprint(self) -> None:
        footprint_validator("testlib:ALPHA")

    def test_rejects_unknown_footprint(self) -> None:
        with self.assertRaises(ValidationError):
            footprint_validator("testlib:NOPE")

    def test_other_libraries_are_syntax_checked_only(self) -> None:
        footprint_validator("Resistor_SMD:R_0603_1608Metric")

    def test_reports_unavailable_library(self) -> None:
        with override_settings(
            KICAD_FOOTPRINT_LIBRARY=str(STATIC_LIBRARIES / "nope.pretty")
        ):
            with self.assertRaises(ValidationError) as ctx:
                footprint_validator("testlib:ALPHA")
        self.assertIn("Cannot validate footprints", str(ctx.exception))


class RealLibraryTests(SimpleTestCase):
    """Check the validators against the libraries configured for this workspace."""

    symbol_library = Path(settings.KICAD_SYMBOL_LIBRARY)
    footprint_library = Path(settings.KICAD_FOOTPRINT_LIBRARY)

    def setUp(self) -> None:
        if not self.symbol_library.is_file() or not self.footprint_library.is_dir():
            self.skipTest(f"KiCad libraries not available at {self.symbol_library}")

    def test_index_contains_known_entries(self) -> None:
        self.assertIn(
            "EZURIO-BL54L15", kicad_libraries.symbol_names(self.symbol_library)
        )
        self.assertIn(
            "EZURIO-BL54L15_T", kicad_libraries.footprint_names(self.footprint_library)
        )

    def test_accepts_symbols_and_footprints_from_the_library(self) -> None:
        schematic_validator(f"{settings.KICAD_LIBRARY}:EZURIO-BL54L15")
        footprint_validator(f"{settings.KICAD_LIBRARY}:EZURIO-BL54L15_T")

    def test_rejects_unknown_library_entries(self) -> None:
        with self.assertRaises(ValidationError):
            schematic_validator(f"{settings.KICAD_LIBRARY}:NOT_A_SYMBOL")
        with self.assertRaises(ValidationError):
            footprint_validator(f"{settings.KICAD_LIBRARY}:NOT_A_FOOTPRINT")

    def test_unit_symbols_are_not_library_symbols(self) -> None:
        with self.assertRaises(ValidationError):
            schematic_validator(f"{settings.KICAD_LIBRARY}:EZURIO-BL54L15_1_1")
