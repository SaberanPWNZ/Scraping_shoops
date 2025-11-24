from django.contrib import admin
from .models import Item, Status, Warranty, Category, Partner, ItemPrice, ScrapingTask


class ItemAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "article",
        "status",
        "partner_price",
        "rrp_price",
        "warranty",
        "ean",
        "category",
    )
    search_fields = ("title", "article")
    list_filter = ("status", "category")
    list_per_page = 20


class StatusAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]
    search_help_text = ["статус товару"]
    list_filter = ["name"]


class WarrantyAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]
    search_help_text = ["гарантія"]
    list_filter = ["name"]


class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]
    search_help_text = ["категорія"]
    list_filter = ["name"]


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ("name", "website", "is_active", "created_at")
    list_filter = ("is_active", "created_at")
    search_fields = ("name", "website")


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "brand", "created_at")
    list_filter = ("category", "brand", "created_at")
    search_fields = ("name", "description", "brand")
    readonly_fields = ("created_at", "updated_at")


class ItemPriceInline(admin.TabularInline):
    model = ItemPrice
    extra = 1


@admin.register(ItemPrice)
class ItemPriceAdmin(admin.ModelAdmin):
    list_display = (
        "item",
        "partner",
        "price",
        "currency",
        "is_available",
        "last_checked",
    )
    list_filter = ("partner", "currency", "is_available", "last_checked")
    search_fields = ("item__name", "partner__name")


@admin.register(ScrapingTask)
class ScrapingTaskAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "created_by", "items_found", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("name", "url")
    readonly_fields = ("created_at", "completed_at")


admin.site.register(Category, CategoryAdmin)
admin.site.register(Warranty, WarrantyAdmin)
admin.site.register(Status, StatusAdmin)
