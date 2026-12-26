"""Request payloads and the shared field-cleaning loop.

The typed services differ only in the fields they carry, so the loop that
validates each supplied field and reports every problem at once lives here.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from django.core.exceptions import ValidationError
from django.db.models import Model

from parts.validators.part import clean_non_empty_string, is_integer, is_number

FieldKind = Literal["string", "number", "integer", "boolean", "array", "object"]
Validator = Callable[[object], None]


class Cleaner:
    """A field cleaner tagged with the JSON type it accepts.

    ``accepts_text`` marks a numeric cleaner that parses its own value string
    (``"10k"`` or ``"100n"``), and ``format`` turns a stored number back into
    the string to show in a form field. An HTML form sends text, so the UI
    passes the text through untouched for those fields and converts it to a
    number for the rest.
    """

    def __init__(
        self,
        kind: FieldKind,
        clean: Callable[[object], object],
        *,
        accepts_text: bool = False,
        format: Callable[[Any], str] | None = None,
        choices: tuple[str, ...] = (),
    ) -> None:
        self.kind = kind
        self.accepts_text = accepts_text
        self.format = format
        self.choices = choices
        self._clean = clean

    def __call__(self, value: object) -> object:
        return self._clean(value)


class Payload(dict[str, object]):
    """The fields a request supplied, keyed by field name."""

    @classmethod
    def from_json(cls, raw: object, *, noun: str = "Payload") -> Payload:
        if not isinstance(raw, Mapping):
            raise ValidationError({"__all__": [f"{noun} must be a JSON object."]})

        return cls(raw)

    def with_default(self, name: str, value: object) -> Payload:
        if name in self:
            return self

        return Payload({**self, name: value})

    def without(self, *names: str) -> Payload:
        return Payload({key: value for key, value in self.items() if key not in names})


@dataclass(frozen=True)
class Field:
    """One request field, its aliases and the cleaner that validates it."""

    name: str
    clean: Cleaner
    required: bool = False
    aliases: tuple[str, ...] = ()
    nullable: bool = False


def _first(payload: Mapping[str, object], names: tuple[str, ...]) -> object:
    for name in names:
        if name in payload:
            return payload[name]

    return None


def _validate(value: object, validators: Iterable[Validator]) -> None:
    for validator in validators:
        validator(value)


def text(*validators: Validator) -> Cleaner:
    def clean(value: object) -> object:
        cleaned = clean_non_empty_string(value)
        _validate(cleaned, validators)
        return cleaned

    return Cleaner("string", clean)


def optional_text(*validators: Validator) -> Cleaner:
    def clean(value: object) -> object:
        if value is None or value == "":
            return ""

        cleaned = clean_non_empty_string(value)
        _validate(cleaned, validators)
        return cleaned

    return Cleaner("string", clean)


def upper_text(validator: Validator) -> Cleaner:
    as_text = optional_text()

    def clean(value: object) -> object:
        cleaned = as_text(value)
        if not cleaned:
            return ""

        upper = str(cleaned).upper()
        validator(upper)
        return upper

    return Cleaner("string", clean)


def required_upper_text(validator: Validator) -> Cleaner:
    """A required string cleaned and uppercased, unlike optional ``upper_text``."""
    as_text = text(validator)

    def clean(value: object) -> object:
        return str(as_text(value)).upper()

    return Cleaner("string", clean)


def number(validator: Validator) -> Cleaner:
    def clean(value: object) -> object:
        if not is_number(value):
            raise ValidationError("Must be a number.", code="invalid")

        validator(value)
        return float(value)

    return Cleaner("number", clean)


def flag() -> Cleaner:
    def clean(value: object) -> object:
        if not isinstance(value, bool):
            raise ValidationError("Must be true or false.", code="invalid")

        return value

    return Cleaner("boolean", clean)


def whole_number(validator: Validator) -> Cleaner:
    def clean(value: object) -> object:
        if not is_integer(value):
            raise ValidationError("Must be a whole number.", code="invalid")

        count = int(value)
        validator(count)
        return count

    return Cleaner("integer", clean)


def optional_number() -> Cleaner:
    def clean(value: object) -> object:
        if value is None or value == "":
            return None

        if not is_number(value):
            raise ValidationError("Must be a number.", code="invalid")

        return float(value)

    return Cleaner("number", clean)


def array(clean: Callable[[object], object]) -> Cleaner:
    return Cleaner("array", clean)


def choice(*values: str) -> Cleaner:
    """A string that must be one of ``values``, matched case-insensitively."""
    allowed = tuple(values)
    lookup = {value.upper(): value for value in allowed}

    def clean(value: object) -> object:
        cleaned = clean_non_empty_string(value)
        match = lookup.get(cleaned.upper())
        if match is None:
            raise ValidationError(
                f"Must be one of {', '.join(allowed)}.", code="invalid_choice"
            )

        return match

    return Cleaner("string", clean, choices=allowed)


def json_object(validator: Validator | None = None) -> Cleaner:
    """A JSON object, accepted as a mapping or as JSON text from a form."""

    def clean(value: object) -> object:
        if value is None or value == "":
            return {}

        parsed: object = value
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except ValueError:
                raise ValidationError("Must be valid JSON.", code="invalid") from None

        if not isinstance(parsed, Mapping):
            raise ValidationError("Must be a JSON object.", code="invalid")

        result = dict(parsed)
        if validator is not None:
            validator(result)

        return result

    return Cleaner("object", clean)


def parsed(
    parser: Callable[[object], object],
    *,
    example: str,
    format: Callable[[Any], str] | None = None,
) -> Cleaner:
    def clean(value: object) -> object:
        try:
            return parser(value)
        except (TypeError, ValueError):
            raise ValidationError(
                f"Must be a number or a value such as {example}.",
                code="invalid",
            ) from None

    return Cleaner("number", clean, accepts_text=True, format=format)


def parsed_or_number(
    parser: Callable[[object], object],
    validator: Validator,
    *,
    example: str = "100n",
    format: Callable[[Any], str] | None = None,
) -> Cleaner:
    def clean(value: object) -> object:
        try:
            if isinstance(value, str):
                parsed_value = parser(value)
            elif is_number(value):
                parsed_value = float(value)
            else:
                raise TypeError
        except (TypeError, ValueError):
            raise ValidationError(
                f"Must be a number or a value such as {example}.",
                code="invalid",
            ) from None

        validator(parsed_value)
        return parsed_value

    return Cleaner("number", clean, accepts_text=True, format=format)


def clean_payload(
    payload: Mapping[str, object],
    fields: tuple[Field, ...],
    *,
    partial: bool,
) -> dict[str, object]:
    """Validate every supplied field and return the model-ready values.

    With ``partial=True`` an absent field is left alone; otherwise a required
    field is cleaned even when absent, so its cleaner reports the problem.
    """
    errors: dict[str, list[str]] = {}
    cleaned: dict[str, object] = {}

    for field in fields:
        names = (field.name, *field.aliases)
        if not any(name in payload for name in names) and (
            partial or not field.required
        ):
            continue

        try:
            cleaned[field.name] = field.clean(_first(payload, names))
        except ValidationError as exc:
            errors.setdefault(field.name, []).extend(exc.messages)

    if errors:
        raise ValidationError(errors)

    return cleaned


def reject_unknown(payload: Mapping[str, object], allowed: Iterable[str]) -> None:
    unknown = sorted(set(payload) - set(allowed))
    if unknown:
        raise ValidationError(
            {"__all__": [f"Unknown filter field(s): {', '.join(unknown)}."]}
        )


def clean_filter(payload: Payload, fields: tuple[Field, ...]) -> dict[str, object]:
    reject_unknown(payload, (field.name for field in fields))
    return clean_payload(payload, fields, partial=True)


def full_clean(model: Model) -> None:
    """Run model validation, skipping the auto-created parent link field."""
    auto_created = [
        field.name for field in type(model)._meta.fields if field.auto_created
    ]
    model.full_clean(exclude=auto_created)
