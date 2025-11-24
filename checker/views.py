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
        # Получаем товары с пагинацией
        items_list = Item.objects.select_related("category", "warranty").order_by(
            "title"
        )
        paginator = Paginator(items_list, 20)  # 20 товаров на страницу
        page_number = request.GET.get("page")
        items = paginator.get_page(page_number)

        partners = Partner.objects.filter(is_active=True).order_by("name")

        # Данные для сравнения цен
        comparison_data = {}
        for item in items:
            partner_prices = (
                PartnerItem.objects.filter(article=item.article)
                .select_related("partner")
                .order_by("price")
            )

            prices = {
                partner_item.partner.id: {
                    "price": partner_item.price,
                    "partner_name": partner_item.partner.name,
                    "updated": partner_item.updated_at,
                }
                for partner_item in partner_prices
            }
            comparison_data[item.article] = prices

        context = {
            "items": items,
            "partners": partners,
            "comparison_data": comparison_data,
        }

        return render(request, "dashboard.html", context)
    except Exception as e:
        logger.error("Ошибка в дашборде: %s", str(e))
        messages.error(request, "Произошла ошибка при загрузке дашборда")
        return render(request, "dashboard.html", {})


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
