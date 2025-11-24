from django.urls import path
from . import views
from .api_views import api_scraping_tasks, api_task_detail

urlpatterns = [
    path("", views.index, name="index"),
    path("health/", views.health_check, name="health_check"),
    path("tasks/", api_scraping_tasks, name="api_tasks"),
    path("tasks/<int:task_id>/", api_task_detail, name="api_task_detail"),
]
