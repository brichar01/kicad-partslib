import json
from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from parts.models import Resistor
from services import resistor_service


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


def _not_found(pn: str) -> JsonResponse:
    return JsonResponse(
        {"errors": {"pn": [f"No resistor with pn {pn!r}."]}}, status=404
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
        return _validation_response(exc)
    except IntegrityError:
        return JsonResponse(
            {"errors": {"pn": ["A part with this pn already exists."]}},
            status=409,
        )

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
            return _not_found(pn)
        return JsonResponse({}, status=204)

    if request.method == "GET":
        try:
            resistor = resistor_service.get_resistor(pn)
        except Resistor.DoesNotExist:
            return _not_found(pn)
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
        return _not_found(pn)
    except ValidationError as exc:
        return _validation_response(exc)

    return JsonResponse({"resistor": resistor_service.resistor_to_dict(resistor)})
