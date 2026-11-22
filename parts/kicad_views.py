"""KiCad HTTP part database endpoints (HTTP symbol libraries)."""

from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET

from services import kicad_http_service


@require_GET
def api_root(request: HttpRequest) -> JsonResponse:
    """GET /kicad-api/v1/ - the endpoint keys KiCad validates."""
    return JsonResponse(kicad_http_service.api_root())


@require_GET
def categories(request: HttpRequest) -> JsonResponse:
    """GET /kicad-api/v1/categories.json - the libraries shown in KiCad."""
    return JsonResponse(kicad_http_service.categories(), safe=False)


@require_GET
def category_parts(request: HttpRequest, category_id: str) -> JsonResponse:
    """GET /kicad-api/v1/parts/category/<id>.json - parts in one category."""
    parts = kicad_http_service.parts_in_category(category_id)
    if parts is None:
        return JsonResponse({"error": f"Unknown category {category_id!r}."}, status=404)
    return JsonResponse(parts, safe=False)


@require_GET
def part_detail(request: HttpRequest, pn: str) -> JsonResponse:
    """GET /kicad-api/v1/parts/<id>.json - full part information."""
    part = kicad_http_service.part(pn)
    if part is None:
        return JsonResponse({"error": f"Unknown part {pn!r}."}, status=404)
    return JsonResponse(part)
