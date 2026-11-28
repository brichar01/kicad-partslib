from django.contrib import admin
from django.urls import path

from parts import kicad_views, views
from parts.resources import RESOURCES

urlpatterns = [
    path("admin/", admin.site.urls),
    path("openapi.json", views.openapi, name="openapi"),
]

for resource in RESOURCES:
    urlpatterns += [
        path(
            f"{resource.name}/add",
            views.resource_add,
            {"resource": resource},
            name=f"{resource.name}-add",
        ),
        path(
            f"{resource.name}/list",
            views.resource_list,
            {"resource": resource},
            name=f"{resource.name}-list",
        ),
        path(
            f"{resource.name}/filter",
            views.resource_filter,
            {"resource": resource},
            name=f"{resource.name}-filter",
        ),
        path(
            f"{resource.name}/<str:pn>",
            views.resource_detail,
            {"resource": resource},
            name=f"{resource.name}-detail",
        ),
    ]

# KiCad HTTP symbol library ("database library") endpoints.
urlpatterns += [
    path("kicad-api/v1/", kicad_views.api_root, name="kicad-api-root"),
    path(
        "kicad-api/v1/categories.json", kicad_views.categories, name="kicad-categories"
    ),
    path(
        "kicad-api/v1/parts/category/<str:category_id>.json",
        kicad_views.category_parts,
        name="kicad-category-parts",
    ),
    path(
        "kicad-api/v1/parts/<str:pn>.json", kicad_views.part_detail, name="kicad-part"
    ),
]
