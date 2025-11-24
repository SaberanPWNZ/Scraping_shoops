from django.shortcuts import render, get_object_or_404
from django.views.generic import ListView, DetailView, CreateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.db.models import Min, Max, Count
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from items.models import Item, ItemPrice, Partner, ScrapingTask
from items.serializers import ItemCreateSerializer


class ItemListView(ListView):
    model = Item
    template_name = "items/item_list.html"
    context_object_name = "items"
    paginate_by = 20

    def get_queryset(self):
        queryset = Item.objects.prefetch_related("prices__partner")
        search = self.request.GET.get("search")
        if search:
            queryset = queryset.filter(name__icontains=search)
        return queryset


class ItemDetailView(DetailView):
    model = Item
    template_name = "items/item_detail.html"
    context_object_name = "item"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["prices"] = self.object.prices.select_related("partner").order_by(
            "price"
        )
        return context


class ItemCreateView(LoginRequiredMixin, CreateView):
    model = Item
    template_name = "items/item_create.html"
    fields = [
        "name",
        "description",
        "original_url",
        "image_url",
        "category",
        "brand",
        "model",
    ]

    def form_valid(self, form):
        return super().form_valid(form)


def items_with_prices_view(request):
    """Представлення для відображення всіх товарів з цінами"""
    items = (
        Item.objects.prefetch_related("prices__partner")
        .annotate(
            min_price=Min("prices__price"),
            max_price=Max("prices__price"),
            price_count=Count("prices"),
        )
        .filter(price_count__gt=0)
    )

    context = {"items": items, "title": "Товари з цінами"}
    return render(request, "items/items_with_prices.html", context)


def partner_items_view(request):
    """Представлення для відображення товарів по партнерах"""
    partners = (
        Partner.objects.prefetch_related("itemprice_set__item")
        .annotate(items_count=Count("itemprice_set"))
        .filter(is_active=True, items_count__gt=0)
    )

    context = {"partners": partners, "title": "Товари партнерів"}
    return render(request, "items/partner_items.html", context)


# API Views для REST endpoints
def api_items_list(request):
    """API для отримання списку товарів"""
    items = Item.objects.all()[:50]  # Обмежуємо кількість
    data = []

    for item in items:
        prices = []
        for price in item.prices.select_related("partner"):
            prices.append(
                {
                    "partner": price.partner.name,
                    "price": str(price.price),
                    "currency": price.currency,
                    "is_available": price.is_available,
                    "last_checked": price.last_checked.isoformat(),
                }
            )

        data.append(
            {
                "id": item.id,
                "name": item.name,
                "description": item.description,
                "category": item.category,
                "brand": item.brand,
                "prices": prices,
                "created_at": item.created_at.isoformat(),
            }
        )

    return JsonResponse({"items": data})


def api_item_detail(request, item_id):
    """API для отримання деталей товару"""
    item = get_object_or_404(Item, id=item_id)

    prices = []
    for price in item.prices.select_related("partner"):
        prices.append(
            {
                "partner": price.partner.name,
                "partner_website": price.partner.website,
                "price": str(price.price),
                "currency": price.currency,
                "is_available": price.is_available,
                "last_checked": price.last_checked.isoformat(),
            }
        )

    data = {
        "id": item.id,
        "name": item.name,
        "description": item.description,
        "original_url": item.original_url,
        "image_url": item.image_url,
        "category": item.category,
        "brand": item.brand,
        "model": item.model,
        "prices": prices,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }

    return JsonResponse({"item": data})
