from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView

from parts import kicad_views, ui_views, views
from parts.resources import RESOURCES

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="ui-index")),
    path("admin/", admin.site.urls),
    path("openapi.json", views.openapi, name="openapi"),
    # Management web UI.
    path("ui/", ui_views.index, name="ui-index"),
    path("ui/new/<str:kind>/", ui_views.add, name="ui-add"),
    path("ui/<str:kind>/<str:pn>/", ui_views.edit, name="ui-edit"),
    path("ui/<str:kind>/<str:pn>/delete/", ui_views.delete, name="ui-delete"),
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
