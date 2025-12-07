from django.contrib import admin
from .models import Item, Status, Warranty, Category, ItemPrice, ScrapingTask, Brand, ItemPartnerLink
from checker.models import Partner  # Partner is now in checker app


# Define inlines first
class ItemPartnerLinkInline(admin.TabularInline):
    model = ItemPartnerLink
    fields = ['partner', 'partner_article', 'partner_url', 'is_active']
    extra = 1


class ItemPriceInline(admin.TabularInline):
    model = ItemPrice
    extra = 1


# Define other admin classes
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


# Register Item with its inlines
@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "brand", "created_at")
    list_filter = ("category", "brand", "created_at")
    search_fields = ("name", "description", "brand")
    readonly_fields = ("created_at", "updated_at")
    inlines = [ItemPartnerLinkInline, ItemPriceInline]


# Register ItemPartnerLink
@admin.register(ItemPartnerLink)
class ItemPartnerLinkAdmin(admin.ModelAdmin):
    list_display = ['item', 'partner', 'partner_article', 'is_active', 'created_at']
    list_filter = ['partner', 'is_active', 'created_at']
    search_fields = ['item__name', 'partner__name', 'partner_article', 'partner_url']
    readonly_fields = ('created_at', 'updated_at')


# Register ItemPrice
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


# Register ScrapingTask
@admin.register(ScrapingTask)
class ScrapingTaskAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "created_by", "items_found", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("name", "url")
    readonly_fields = ("created_at", "completed_at")


# Register Brand
@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ['name']
    search_fields = ['name']


# Register other models
admin.site.register(Category, CategoryAdmin)
admin.site.register(Warranty, WarrantyAdmin)
admin.site.register(Status, StatusAdmin)
