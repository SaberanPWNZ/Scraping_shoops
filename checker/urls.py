from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    partner_list,
    partner_detail,
    partner_items_api,
    price_history_api,
    # New DRF ViewSets
    ProductURLViewSet,
    ProductDataViewSet,
    URLMatchViewSet,
    UserProductCatalogViewSet,
    SyncScheduleViewSet,
    TaskLogViewSet,
)

# Create DRF router and register ViewSets
router = DefaultRouter()
router.register(r'product-urls', ProductURLViewSet, basename='product-url')
router.register(r'product-data', ProductDataViewSet, basename='product-data')
router.register(r'matches', URLMatchViewSet, basename='url-match')
router.register(r'catalogs', UserProductCatalogViewSet, basename='catalog')
router.register(r'sync-schedules', SyncScheduleViewSet, basename='sync-schedule')
router.register(r'task-logs', TaskLogViewSet, basename='task-log')

urlpatterns = [
    # Legacy views
    path("partners/", partner_list, name="partner-list"),
    path("partners/<slug:slug>/", partner_detail, name="partner-detail"),
    
    # Legacy JSON API
    path("api/partners/<int:partner_id>/items/", partner_items_api, name="partner-items-api"),
    path("api/price-history/<int:item_id>/", price_history_api, name="price-history-api"),
    
    # New DRF API endpoints
    path("api/", include(router.urls)),
]
