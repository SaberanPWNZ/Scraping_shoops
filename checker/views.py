"""
Views для системы мониторинга цен PriceGuard
"""

import logging
from typing import Dict, Any
from datetime import datetime

from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Max, Count, Avg
from django.shortcuts import render, get_object_or_404, redirect
from django.core.paginator import Paginator
from django.views.decorators.cache import cache_page
from django.utils import timezone

from checker.models import Partner, PartnerItem
from items.models import Item
from users.forms import UserRegistrationForm, UserChangeProfile

logger = logging.getLogger(__name__)


@login_required(login_url="/users/login/")
def index(request):
    """Главная страница с информацией о партнерах и статистикой"""
    try:
        # Получаем статистику
        stats = _get_dashboard_stats()

        # Получаем последние обновления (можно заменить на реальные данные)
        recent_updates = [
            {
                "title": "Обновление цен EXE",
                "description": "Успешно обновлены цены для магазина EXE",
                "type": "info",
                "created_at": timezone.now(),
            },
            {
                "title": "Новый партнер",
                "description": "Добавлен новый партнер Telemart",
                "type": "success",
                "created_at": timezone.now(),
            },
        ]

        context = {
            "stats": stats,
            "recent_updates": recent_updates,
        }

        return render(request, "index.html", context)
    except Exception as e:
        logger.error("Ошибка на главной странице: %s", str(e))
        messages.error(request, "Произошла ошибка при загрузке данных")
        return render(request, "index.html", {"stats": {}, "recent_updates": []})


@cache_page(60 * 5)  # Кэш на 5 минут
def dashboard_view(request):
    """Дашборд с аналитикой цен"""
    try:
        partners = Partner.objects.filter(is_active=True).order_by("name")
        
        # Получаем последние данные по всем партнерам
        partner_items = PartnerItem.objects.select_related(
            'partner'
        ).order_by('article', '-last_updated')
        
        # Группируем по артикулам
        comparison_data = []
        seen_articles = set()
        
        for partner_item in partner_items:
            if partner_item.article not in seen_articles:
                matching_item = Item.objects.filter(article=partner_item.article).first()
                
                comparison_data.append({
                    'scraped_item': partner_item,
                    'price': partner_item.price,
                    'matching_item': matching_item,
                    'partner_item_status': partner_item.status,
                })
                seen_articles.add(partner_item.article)
        
        # Pagination
        from django.core.paginator import Paginator
        paginator = Paginator(comparison_data, 100)  # 100 items per page
        page_number = request.GET.get('page')
        items = paginator.get_page(page_number)
        
        last_updated = PartnerItem.objects.aggregate(max_date=Max("last_updated"))["max_date"]
        
        context = {
            "partners": partners,
            "comparison_data": comparison_data,
            "items": items,
            "last_updated": last_updated,
        }
        
        return render(request, "dashboard_new.html", context)
    except Exception as e:
        logger.error("Ошибка в дашборде: %s", str(e))
        messages.error(request, "Произошла ошибка при загрузке дашборда")
        return render(request, "dashboard_new.html", {"partners": [], "comparison_data": []})


def partners_view(request):
    """Страница со списком партнеров"""
    try:
        partners_list = Partner.objects.annotate(
            items_count=Count("partneritem"), avg_price=Avg("partneritem__price")
        ).order_by("name")

        # Фильтрация по статусу
        status_filter = request.GET.get("status")
        if status_filter == "active":
            partners_list = partners_list.filter(is_active=True)
        elif status_filter == "inactive":
            partners_list = partners_list.filter(is_active=False)

        # Пагинация
        paginator = Paginator(partners_list, 12)  # 12 партнеров на страницу
        page_number = request.GET.get("page")
        partners = paginator.get_page(page_number)

        context = {
            "partners": partners,
            "status_filter": status_filter,
        }

        return render(request, "partners.html", context)
    except Exception as e:
        logger.error("Ошибка на странице партнеров: %s", str(e))
        messages.error(request, "Произошла ошибка при загрузке партнеров")
        return render(request, "partners.html", {"partners": []})


@user_passes_test(lambda u: u.is_staff)
@login_required
def profile_view(request):
    """Профиль пользователя (только для персонала)"""
    return render(request, "profile.html", {"user": request.user})


def user_register(request):
    if request.method == "POST":
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            try:
                user = form.save(commit=False)
                user.set_password(form.cleaned_data["password"])
                user.save()

                user = authenticate(
                    email=user.email, password=form.cleaned_data["password"]
                )
                if user is not None:
                    login(request, user)
                    messages.success(request, "Реєстрація пройшла успішно.")
                    return redirect("index")
                else:
                    messages.error(request, "Помилка автентифікації. Спробуйте ще раз.")
                    return redirect("signup")
            except Exception as e:
                messages.error(request, f"Помилка реєстрації: {e}")
                return redirect("signup")
        else:
            messages.error(request, "Помилка реєстрації. Перевірте введені дані.")
    else:
        form = UserRegistrationForm()

    return render(request, "user_register.html", {"form": form})


@login_required
def profile_edit_view(request):
    if request.method == "POST":
        form = UserChangeProfile(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Дані успішно збережені.")
            return redirect("profile")
        else:
            messages.error(request, "Будь ласка, виправте помилки у формі.")
    else:
        form = UserChangeProfile(instance=request.user)

    return render(request, "profile_edit.html", {"form": form})


def partner_detail(request, slug):
    partner = get_object_or_404(Partner, slug=slug)
    partner_items = PartnerItem.objects.filter(partner=partner)
    last_prices = {}

    for partner_item in partner_items:
        # print(partner_item)
        scraped_item_article = partner_item.article
        matching_item = Item.objects.filter(article=scraped_item_article).first()

        if (
            scraped_item_article not in last_prices
            or last_prices[scraped_item_article]["date"] < partner_item.last_updated
        ):
            last_prices[scraped_item_article] = {
                "scraped_item": partner_item,
                "price": partner_item.price,
                "date": partner_item.last_updated,
                "matching_item": matching_item,
                "partner_item_status": partner_item.status,
            }

    comparison_data = list(last_prices.values())

    last_updated = partner_items.aggregate(max_date=Max("last_updated"))["max_date"]

    return render(
        request,
        "partner_detail.html",
        {
            "partner": partner,
            "comparison_data": comparison_data,
            "last_updated": last_updated,
        },
    )


def _get_dashboard_stats() -> Dict[str, Any]:
    """
    Получает статистику для dashboard и главной страницы.

    Returns:
        Dict[str, Any]: Словарь со статистикой
    """
    try:
        # Основная статистика
        total_partners = Partner.objects.count()
        active_partners = Partner.objects.filter(is_active=True).count()
        total_products = Item.objects.count()
        total_partner_items = PartnerItem.objects.count()

        # Статистика по изменениям цен за сегодня
        today = timezone.now().date()
        today_start = timezone.make_aware(datetime.combine(today, datetime.min.time()))

        price_changes_today = PartnerItem.objects.filter(
            last_updated__gte=today_start
        ).count()

        # Время с последнего обновления
        last_update = PartnerItem.objects.aggregate(max_date=Max("last_updated"))[
            "max_date"
        ]

        hours_since_update = 0
        if last_update:
            time_diff = timezone.now() - last_update
            hours_since_update = int(time_diff.total_seconds() / 3600)

        return {
            "total_partners": total_partners,
            "active_partners": active_partners,
            "total_products": total_products,
            "total_partner_items": total_partner_items,
            "price_changes_today": price_changes_today,
            "hours_since_update": hours_since_update,
            "last_update": last_update,
        }

    except Exception as e:
        logger.error("Ошибка при получении статистики: %s", str(e))
        return {
            "total_partners": 0,
            "active_partners": 0,
            "total_products": 0,
            "total_partner_items": 0,
            "price_changes_today": 0,
            "hours_since_update": 0,
            "last_update": None,
        }


def about(request):
    """Страница о проекте"""
    context = {
        "build_date": "Жовтень 2024",
    }
    return render(request, "about.html", context)


# Alias для partner_detail
partner_list = partners_view


# ============================================================================
# REST API ViewSets (DRF) - Phase 2 API Layer
# ============================================================================

from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.filters import SearchFilter, OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend

from checker.models import ProductURL, ProductData, URLMatch, UserProductCatalog, SyncSchedule, TaskLog
from checker.serializers import (
    ProductURLSerializer, ProductDataSerializer, URLMatchSerializer,
    UserProductCatalogSerializer, SyncScheduleSerializer, TaskLogSerializer
)


class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Custom permission to only allow owners to edit their own objects.
    """
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to authenticated users
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # Write permissions are only allowed to the owner
        return obj.user == request.user


class ProductURLViewSet(viewsets.ModelViewSet):
    """
    API ViewSet for managing Product URLs.
    - Users can submit URLs for scraping
    - Automatic partner detection
    - Real-time scraping status tracking
    """
    serializer_class = ProductURLSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['partner', 'is_processed', 'created_at']
    search_fields = ['url']
    ordering_fields = ['created_at', 'updated_at']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Return only URLs belonging to the current user"""
        return ProductURL.objects.filter(user=self.request.user).select_related('scraped_data')
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def trigger_scrape(self, request, pk=None):
        """Manually trigger scraping for a product URL"""
        product_url = self.get_object()
        
        # Import Celery task
        from scraper.tasks import scrape_product_url
        
        # Trigger async task
        task = scrape_product_url.delay(product_url.id)
        
        return Response({
            'status': 'scraping_started',
            'task_id': task.id,
            'url': product_url.url
        }, status=status.HTTP_202_ACCEPTED)


class ProductDataViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only API ViewSet for accessing scraped product data.
    Data is automatically populated by background tasks.
    """
    serializer_class = ProductDataSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['product_url__user']
    search_fields = ['title', 'article', 'ean']
    ordering_fields = ['scraped_at', 'price']
    ordering = ['-scraped_at']
    
    def get_queryset(self):
        """Return only data belonging to the current user's URLs"""
        return ProductData.objects.filter(
            product_url__user=self.request.user
        ).select_related('product_url')


class URLMatchViewSet(viewsets.ModelViewSet):
    """
    API ViewSet for managing URL matches to catalog items.
    - View auto-detected matches
    - Confirm/reject matches
    - Override match confidence
    """
    serializer_class = URLMatchSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['is_confirmed', 'confidence_level', 'product_data__product_url__user']
    ordering_fields = ['confidence_score', 'created_at']
    ordering = ['-confidence_score']
    
    def get_queryset(self):
        """Return only matches for the current user's product URLs"""
        return URLMatch.objects.filter(
            product_data__product_url__user=self.request.user
        ).select_related('product_data', 'confirmed_by')
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def confirm(self, request, pk=None):
        """Confirm a product match"""
        url_match = self.get_object()
        url_match.is_confirmed = True
        url_match.confirmed_by = request.user
        url_match.confirmed_at = timezone.now()
        url_match.save()
        
        serializer = self.get_serializer(url_match)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def reject(self, request, pk=None):
        """Reject a product match"""
        url_match = self.get_object()
        url_match.delete()
        return Response({'status': 'match_rejected'}, status=status.HTTP_204_NO_CONTENT)


class UserProductCatalogViewSet(viewsets.ModelViewSet):
    """
    API ViewSet for managing user's product catalogs.
    - Create/update/delete catalogs
    - Organize product matches
    - Enable sync scheduling
    """
    serializer_class = UserProductCatalogSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'description']
    ordering_fields = ['created_at', 'updated_at']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Return only catalogs belonging to the current user"""
        return UserProductCatalog.objects.filter(user=self.request.user)


class SyncScheduleViewSet(viewsets.ModelViewSet):
    """
    API ViewSet for managing automatic catalog sync schedules.
    - Set sync frequency (daily, weekly, monthly)
    - Enable/disable auto-syncing
    - Track last sync time
    """
    serializer_class = SyncScheduleSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrReadOnly]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['catalog', 'frequency', 'is_active']
    ordering_fields = ['created_at', 'next_sync']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Return only schedules belonging to the current user"""
        return SyncSchedule.objects.filter(user=self.request.user).select_related('catalog')


class TaskLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only API ViewSet for tracking background task execution.
    Useful for monitoring scraping progress and debugging.
    """
    serializer_class = TaskLogSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['product_url__user', 'task_type', 'status']
    ordering_fields = ['created_at', 'completed_at']
    ordering = ['-created_at']
    
    def get_queryset(self):
        """Return only logs for the current user's URLs"""
        return TaskLog.objects.filter(
            product_url__user=self.request.user
        ).select_related('product_url')


# ============================================================================
# Legacy API views for JSON responses
# ============================================================================
from django.http import JsonResponse


def partner_items_api(request, partner_id):
    """API endpoint для получения товаров партнера"""
    try:
        partner = get_object_or_404(Partner, id=partner_id)
        items = PartnerItem.objects.filter(partner=partner).values(
            'id', 'article', 'price', 'status', 'availability', 'updated_at'
        )
        return JsonResponse({
            'partner': partner.name,
            'items': list(items)
        })
    except Exception as e:
        logger.error(f"Error in partner_items_api: {e}")
        return JsonResponse({'error': str(e)}, status=500)


def price_history_api(request, item_id):
    """API endpoint для получения истории цен товара"""
    try:
        from checker.models import PriceHistory
        partner_item = get_object_or_404(PartnerItem, id=item_id)
        history = PriceHistory.objects.filter(partner_item=partner_item).order_by('-timestamp').values(
            'price', 'timestamp'
        )[:30]  # Last 30 price changes
        return JsonResponse({
            'article': partner_item.article,
            'history': list(history)
        })
    except Exception as e:
        logger.error(f"Error in price_history_api: {e}")
        return JsonResponse({'error': str(e)}, status=500)
