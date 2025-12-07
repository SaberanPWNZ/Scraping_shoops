from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from . import views
from .api_views import api_scraping_tasks, api_task_detail
from checker.views import dashboard_view  # Import dashboard from checker

urlpatterns = [
    # Admin
    path("admin/", admin.site.urls),
    
    # Main pages
    path("", dashboard_view, name="index"),  # Use dashboard as main page
    path("dashboard/", dashboard_view, name="dashboard"),
    path("health/", views.health_check, name="health_check"),
    
    # API endpoints
    path("api/tasks/", api_scraping_tasks, name="api_tasks"),
    path("api/tasks/<int:task_id>/", api_task_detail, name="api_task_detail"),
    
    # App URLs
    path("users/", include("users.urls")),
    path("items/", include("items.urls")),
    path("checker/", include("checker.urls")),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
