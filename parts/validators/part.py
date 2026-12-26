"""Validators for the fields shared by every part."""

from __future__ import annotations

import re
from difflib import get_close_matches
from typing import TypeGuard

from django.conf import settings
from django.core.exceptions import ValidationError

from parts import kicad_libraries

NUMBER_TYPES = (int, float)


def is_number(value: object) -> TypeGuard[float | int]:
    """Narrow ``value`` to a real number (bools are not numbers here)."""
    return isinstance(value, NUMBER_TYPES) and not isinstance(value, bool)


def is_integer(value: object) -> TypeGuard[float | int]:
    """Narrow ``value`` to an int or a float with no fractional part."""
    return is_number(value) and float(value).is_integer()


#: KiCad library identifiers such as ``Device:R`` or ``Resistor_SMD:R_0603_1608Metric``.
KICAD_LIBRARY_ID_PATTERN = r"^[A-Za-z0-9_.+-]+:[A-Za-z0-9_.+-]+$"
KICAD_LIBRARY_ID_RE = re.compile(KICAD_LIBRARY_ID_PATTERN)


def non_empty_string_validator(value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("Must be a non-empty string.", code="empty")


def clean_non_empty_string(value: object) -> str:
    """Return the stripped string or raise ``ValidationError``."""
    non_empty_string_validator(value)
    return str(value).strip()


def kicad_library_id_validator(value: object) -> None:
    if not isinstance(value, str) or not KICAD_LIBRARY_ID_RE.match(value.strip()):
        raise ValidationError(
            f"{value!r} is not a KiCad library identifier "
            "(expected '<Library>:<Name>', e.g. 'Device:R').",
            code="invalid_kicad_library_id",
        )


def _library_id_parts(value: object) -> tuple[str, str]:
    kicad_library_id_validator(value)
    library, _, name = str(value).strip().partition(":")
    return library, name


def _suggest(name: str, names: frozenset[str]) -> str:
    matches = get_close_matches(name, sorted(names), n=3, cutoff=0.6)
    if not matches:
        return ""
    return " Did you mean " + ", ".join(repr(match) for match in matches) + "?"


def schematic_validator(value: object) -> None:
    """Check a schematic symbol against the configured symbol library.

    Names from other libraries can only be syntax-checked: the local index
    knows nothing about them.
    """
    library, name = _library_id_parts(value)
    if library != settings.KICAD_LIBRARY:
        return
    try:
        names = kicad_libraries.symbol_names(settings.KICAD_SYMBOL_LIBRARY)
    except kicad_libraries.LibraryUnavailable as exc:
        raise ValidationError(
            f"Cannot validate schematic symbols: {exc}", code="library_unavailable"
        ) from exc
    if name not in names:
        raise ValidationError(
            f"{value!r} is not a symbol in the {library!r} library.{_suggest(name, names)}",
            code="unknown_symbol",
        )


def footprint_validator(value: object) -> None:
    """Check a footprint against the configured footprint library."""
    library, name = _library_id_parts(value)
    if library != settings.KICAD_LIBRARY:
        return
    try:
        names = kicad_libraries.footprint_names(settings.KICAD_FOOTPRINT_LIBRARY)
    except kicad_libraries.LibraryUnavailable as exc:
        raise ValidationError(
            f"Cannot validate footprints: {exc}", code="library_unavailable"
        ) from exc
    if name not in names:
        raise ValidationError(
            f"{value!r} is not a footprint in the {library!r} library.{_suggest(name, names)}",
            code="unknown_footprint",
        )


#: Substitution rules a part may carry.
RULES = ("SPEC_OK", "AVL_ONLY", "LOCKED")


def constraints_validator(value: object) -> None:
    """Check a constraints object: ``false`` masks a field, a scalar limits one.

    ``{"tolerance_pc": false}`` takes the field out of the part's substitution
    contract; ``{"height_mm": 1.25}`` states a limit substitutes must hold to.
    """
    if not isinstance(value, dict):
        raise ValidationError(
            "constraints must be a JSON object.", code="invalid_constraints"
        )

    for name, constraint in value.items():
        if not isinstance(name, str) or not name.strip():
            raise ValidationError(
                "constraint names must be non-empty strings.",
                code="invalid_constraints",
            )

        if constraint is False:
            continue

        if isinstance(constraint, bool) or not isinstance(
            constraint, (str, int, float)
        ):
            raise ValidationError(
                f"constraint {name!r} must be false (mask) or a number or string.",
                code="invalid_constraints",
            )
