"""
URL configuration for wacon_scraping project.
"""

from django.contrib import admin
from django.urls import path, include
from scraper.views_simple import index, health_check

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", index, name="index"),
    path("health/", health_check, name="health_check"),
    # App URLs
    path("api/", include("scraper.urls")),
    path("users/", include("users.urls")),
    path("items/", include("items.urls")),
]
