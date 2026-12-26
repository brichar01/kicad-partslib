"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path

from parts import kicad_views, views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("resistor/add", views.resistor_add, name="resistor-add"),
    path("resistor/list", views.resistor_list, name="resistor-list"),
    path("resistor/filter", views.resistor_filter, name="resistor-filter"),
    path("resistor/<str:pn>", views.resistor_detail, name="resistor-detail"),
    path("capacitor/add", views.capacitor_add, name="capacitor-add"),
    path("capacitor/list", views.capacitor_list, name="capacitor-list"),
    path("capacitor/filter", views.capacitor_filter, name="capacitor-filter"),
    path("capacitor/<str:pn>", views.capacitor_detail, name="capacitor-detail"),
    path("microcontroller/add", views.microcontroller_add, name="microcontroller-add"),
    path(
        "microcontroller/list",
        views.microcontroller_list,
        name="microcontroller-list",
    ),
    path(
        "microcontroller/filter",
        views.microcontroller_filter,
        name="microcontroller-filter",
    ),
    path(
        "microcontroller/<str:pn>",
        views.microcontroller_detail,
        name="microcontroller-detail",
    ),
    path("part/add", views.part_add, name="part-add"),
    path("part/list", views.part_list, name="part-list"),
    path("part/filter", views.part_filter, name="part-filter"),
    path("part/<str:pn>", views.part_detail, name="part-detail"),
    # KiCad HTTP symbol library ("database library") endpoints.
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
