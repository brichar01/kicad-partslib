import json
from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from parts.models import Capacitor, Microcontroller, Part, Resistor
from services import (
    capacitor_service,
    microcontroller_service,
    part_service,
    resistor_service,
)


def _parse_json(request: HttpRequest) -> tuple[Any, JsonResponse | None]:
    try:
        return json.loads(request.body or b"{}"), None
    except (ValueError, UnicodeDecodeError):
        return None, JsonResponse(
            {"errors": {"__all__": ["Request body must be valid JSON."]}},
            status=400,
        )


def _validation_response(exc: ValidationError) -> JsonResponse:
    errors = exc.message_dict if exc.error_dict else {"__all__": exc.messages}
    return JsonResponse({"errors": errors}, status=400)


def _not_found(pn: str, kind: str = "part") -> JsonResponse:
    return JsonResponse({"errors": {"pn": [f"No {kind} with pn {pn!r}."]}}, status=404)


def _integrity_response() -> JsonResponse:
    return JsonResponse(
        {"errors": {"pn": ["A part with this pn already exists."]}}, status=409
    )


def _object_response() -> JsonResponse:
    return JsonResponse(
        {"errors": {"__all__": ["Payload must be a JSON object."]}}, status=400
    )


def _is_duplicate(exc: ValidationError) -> bool:
    """True when the only problem is a part number that already exists."""
    try:
        messages = exc.message_dict
    except AttributeError:
        return False
    return set(messages) == {"pn"} and any(
        "already exists" in message for message in messages["pn"]
    )


@csrf_exempt
@require_POST
def resistor_add(request: HttpRequest) -> JsonResponse:
    """POST /resistor/add - validate a resistor payload and create it."""
    payload, error = _parse_json(request)
    if error is not None:
        return error

    try:
        resistor = resistor_service.create_resistor(payload)
    except ValidationError as exc:
        if _is_duplicate(exc):
            return _integrity_response()
        return _validation_response(exc)
    except IntegrityError:
        return _integrity_response()

    return JsonResponse(
        {"resistor": resistor_service.resistor_to_dict(resistor)}, status=201
    )


@require_GET
def resistor_list(request: HttpRequest) -> JsonResponse:
    """GET /resistor/list - every resistor, ordered by part number."""
    resistors = resistor_service.list_resistors()
    return JsonResponse(
        {
            "resistors": [
                resistor_service.resistor_to_dict(resistor) for resistor in resistors
            ]
        }
    )


@csrf_exempt
@require_POST
def resistor_filter(request: HttpRequest) -> JsonResponse:
    """POST /resistor/filter - filter resistors by any subset of their fields."""
    payload, error = _parse_json(request)
    if error is not None:
        return error

    try:
        resistors = resistor_service.filter_resistors(payload)
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse(
        {
            "resistors": [
                resistor_service.resistor_to_dict(resistor) for resistor in resistors
            ]
        }
    )


@csrf_exempt
@require_http_methods(["GET", "PUT", "PATCH", "DELETE"])
def resistor_detail(request: HttpRequest, pn: str) -> JsonResponse:
    """GET/PUT/PATCH/DELETE /resistor/<pn> - single-resistor CRUD."""
    if request.method == "DELETE":
        try:
            resistor_service.delete_resistor(pn)
        except Resistor.DoesNotExist:
            return _not_found(pn, "resistor")
        return JsonResponse({}, status=204)

    if request.method == "GET":
        try:
            resistor = resistor_service.get_resistor(pn)
        except Resistor.DoesNotExist:
            return _not_found(pn, "resistor")
        return JsonResponse({"resistor": resistor_service.resistor_to_dict(resistor)})

    payload, error = _parse_json(request)
    if error is not None:
        return error
    if not isinstance(payload, dict):
        return JsonResponse(
            {"errors": {"__all__": ["Payload must be a JSON object."]}}, status=400
        )

    payload = dict(payload)
    payload.setdefault("pn", pn)
    if str(payload["pn"]).strip() != pn:
        return JsonResponse(
            {"errors": {"pn": ["pn in the payload must match the URL."]}}, status=400
        )

    partial = request.method == "PATCH"
    try:
        resistor = resistor_service.update_resistor(pn, payload, partial=partial)
    except Resistor.DoesNotExist:
        return _not_found(pn, "resistor")
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse({"resistor": resistor_service.resistor_to_dict(resistor)})


@csrf_exempt
@require_POST
def capacitor_add(request: HttpRequest) -> JsonResponse:
    """POST /capacitor/add - validate a capacitor payload and create it."""
    payload, error = _parse_json(request)
    if error is not None:
        return error

    try:
        capacitor = capacitor_service.create_capacitor(payload)
    except ValidationError as exc:
        if _is_duplicate(exc):
            return _integrity_response()
        return _validation_response(exc)
    except IntegrityError:
        return _integrity_response()

    return JsonResponse(
        {"capacitor": capacitor_service.capacitor_to_dict(capacitor)}, status=201
    )


@require_GET
def capacitor_list(request: HttpRequest) -> JsonResponse:
    """GET /capacitor/list - every capacitor, ordered by part number."""
    capacitors = capacitor_service.list_capacitors()
    return JsonResponse(
        {
            "capacitors": [
                capacitor_service.capacitor_to_dict(capacitor)
                for capacitor in capacitors
            ]
        }
    )


@csrf_exempt
@require_POST
def capacitor_filter(request: HttpRequest) -> JsonResponse:
    """POST /capacitor/filter - filter capacitors by any subset of their fields."""
    payload, error = _parse_json(request)
    if error is not None:
        return error

    try:
        capacitors = capacitor_service.filter_capacitors(payload)
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse(
        {
            "capacitors": [
                capacitor_service.capacitor_to_dict(capacitor)
                for capacitor in capacitors
            ]
        }
    )


@csrf_exempt
@require_http_methods(["GET", "PUT", "PATCH", "DELETE"])
def capacitor_detail(request: HttpRequest, pn: str) -> JsonResponse:
    """GET/PUT/PATCH/DELETE /capacitor/<pn> - single-capacitor CRUD."""
    if request.method == "DELETE":
        try:
            capacitor_service.delete_capacitor(pn)
        except Capacitor.DoesNotExist:
            return _not_found(pn, "capacitor")
        return JsonResponse({}, status=204)

    if request.method == "GET":
        try:
            capacitor = capacitor_service.get_capacitor(pn)
        except Capacitor.DoesNotExist:
            return _not_found(pn, "capacitor")
        return JsonResponse(
            {"capacitor": capacitor_service.capacitor_to_dict(capacitor)}
        )

    payload, error = _parse_json(request)
    if error is not None:
        return error
    if not isinstance(payload, dict):
        return _object_response()

    payload = dict(payload)
    payload.setdefault("pn", pn)
    if str(payload["pn"]).strip() != pn:
        return JsonResponse(
            {"errors": {"pn": ["pn in the payload must match the URL."]}}, status=400
        )

    partial = request.method == "PATCH"
    try:
        capacitor = capacitor_service.update_capacitor(pn, payload, partial=partial)
    except Capacitor.DoesNotExist:
        return _not_found(pn, "capacitor")
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse({"capacitor": capacitor_service.capacitor_to_dict(capacitor)})


@csrf_exempt
@require_POST
def microcontroller_add(request: HttpRequest) -> JsonResponse:
    """POST /microcontroller/add - validate a microcontroller payload and create it."""
    payload, error = _parse_json(request)
    if error is not None:
        return error

    try:
        microcontroller = microcontroller_service.create_microcontroller(payload)
    except ValidationError as exc:
        if _is_duplicate(exc):
            return _integrity_response()
        return _validation_response(exc)
    except IntegrityError:
        return _integrity_response()

    return JsonResponse(
        {
            "microcontroller": microcontroller_service.microcontroller_to_dict(
                microcontroller
            )
        },
        status=201,
    )


@require_GET
def microcontroller_list(request: HttpRequest) -> JsonResponse:
    """GET /microcontroller/list - every microcontroller, ordered by part number."""
    microcontrollers = microcontroller_service.list_microcontrollers()
    return JsonResponse(
        {
            "microcontrollers": [
                microcontroller_service.microcontroller_to_dict(microcontroller)
                for microcontroller in microcontrollers
            ]
        }
    )


@csrf_exempt
@require_POST
def microcontroller_filter(request: HttpRequest) -> JsonResponse:
    """POST /microcontroller/filter - filter microcontrollers by their fields."""
    payload, error = _parse_json(request)
    if error is not None:
        return error

    try:
        microcontrollers = microcontroller_service.filter_microcontrollers(payload)
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse(
        {
            "microcontrollers": [
                microcontroller_service.microcontroller_to_dict(microcontroller)
                for microcontroller in microcontrollers
            ]
        }
    )


@csrf_exempt
@require_http_methods(["GET", "PUT", "PATCH", "DELETE"])
def microcontroller_detail(request: HttpRequest, pn: str) -> JsonResponse:
    """GET/PUT/PATCH/DELETE /microcontroller/<pn> - single-microcontroller CRUD."""
    if request.method == "DELETE":
        try:
            microcontroller_service.delete_microcontroller(pn)
        except Microcontroller.DoesNotExist:
            return _not_found(pn, "microcontroller")
        return JsonResponse({}, status=204)

    if request.method == "GET":
        try:
            microcontroller = microcontroller_service.get_microcontroller(pn)
        except Microcontroller.DoesNotExist:
            return _not_found(pn, "microcontroller")
        return JsonResponse(
            {
                "microcontroller": microcontroller_service.microcontroller_to_dict(
                    microcontroller
                )
            }
        )

    payload, error = _parse_json(request)
    if error is not None:
        return error
    if not isinstance(payload, dict):
        return _object_response()

    payload = dict(payload)
    payload.setdefault("pn", pn)
    if str(payload["pn"]).strip() != pn:
        return JsonResponse(
            {"errors": {"pn": ["pn in the payload must match the URL."]}}, status=400
        )

    partial = request.method == "PATCH"
    try:
        microcontroller = microcontroller_service.update_microcontroller(
            pn, payload, partial=partial
        )
    except Microcontroller.DoesNotExist:
        return _not_found(pn, "microcontroller")
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse(
        {
            "microcontroller": microcontroller_service.microcontroller_to_dict(
                microcontroller
            )
        }
    )


@csrf_exempt
@require_POST
def part_add(request: HttpRequest) -> JsonResponse:
    """POST /part/add - create a part with only the shared fields."""
    payload, error = _parse_json(request)
    if error is not None:
        return error

    try:
        part = part_service.create_part(payload)
    except part_service.DuplicatePartNumber:
        return _integrity_response()
    except ValidationError as exc:
        return _validation_response(exc)
    except IntegrityError:
        return _integrity_response()

    return JsonResponse({"part": part_service.part_to_dict(part)}, status=201)


@require_GET
def part_list(request: HttpRequest) -> JsonResponse:
    """GET /part/list - every part, typed or not, ordered by part number."""
    parts = part_service.list_parts()
    return JsonResponse({"parts": [part_service.part_to_dict(part) for part in parts]})


@csrf_exempt
@require_POST
def part_filter(request: HttpRequest) -> JsonResponse:
    """POST /part/filter - filter parts by shared fields or ``type``."""
    payload, error = _parse_json(request)
    if error is not None:
        return error

    try:
        parts = part_service.filter_parts(payload)
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse({"parts": [part_service.part_to_dict(part) for part in parts]})


@csrf_exempt
@require_http_methods(["GET", "PUT", "PATCH", "DELETE"])
def part_detail(request: HttpRequest, pn: str) -> JsonResponse:
    """GET/PUT/PATCH/DELETE /part/<pn> - shared fields of any part."""
    if request.method == "DELETE":
        try:
            part_service.delete_part(pn)
        except Part.DoesNotExist:
            return _not_found(pn)
        return JsonResponse({}, status=204)

    if request.method == "GET":
        try:
            part = part_service.get_part(pn)
        except Part.DoesNotExist:
            return _not_found(pn)
        return JsonResponse({"part": part_service.part_to_dict(part)})

    payload, error = _parse_json(request)
    if error is not None:
        return error
    if not isinstance(payload, dict):
        return _object_response()

    payload = dict(payload)
    payload.setdefault("pn", pn)
    if str(payload["pn"]).strip() != pn:
        return JsonResponse(
            {"errors": {"pn": ["pn in the payload must match the URL."]}}, status=400
        )

    partial = request.method == "PATCH"
    try:
        part = part_service.update_part(pn, payload, partial=partial)
    except Part.DoesNotExist:
        return _not_found(pn)
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse({"part": part_service.part_to_dict(part)})
