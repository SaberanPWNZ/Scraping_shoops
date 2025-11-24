from django.urls import path
from .views import (
    ItemListView,
    ItemDetailView,
    ItemCreateView,
    items_with_prices_view,
    partner_items_view,
    api_items_list,
    api_item_detail,
)

urlpatterns = [
    # HTML Views
    path("", ItemListView.as_view(), name="item-list"),
    path("create/", ItemCreateView.as_view(), name="item-create"),
    path("<int:pk>/", ItemDetailView.as_view(), name="item-detail"),
    path("prices/", items_with_prices_view, name="items-with-prices"),
    path("partners/", partner_items_view, name="partner-items"),
    # API endpoints
    path("api/", api_items_list, name="api-items-list"),
    path("api/<int:item_id>/", api_item_detail, name="api-item-detail"),
]
