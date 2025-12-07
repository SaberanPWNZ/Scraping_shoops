from django.contrib import admin
from checker.models import (
    Partner, PriceHistory, PartnerItem, ProductURL, ProductData,
    UserProductCatalog, URLMatch, TaskLog, SyncSchedule
)


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ['name', 'web_site', 'is_active', 'slug', 'created_at']
    list_filter = ['is_active', 'name']
    search_fields = ['name', 'web_site']
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ('created_at', 'updated_at')


@admin.register(PartnerItem)
class PartnerItemAdmin(admin.ModelAdmin):
    list_display = ['partner', 'article', 'price', 'status', 'availability', 'last_updated']
    list_filter = ['partner', 'status', 'availability']
    search_fields = ['article', 'partner__name']
    readonly_fields = ('created_at', 'updated_at', 'last_updated')


@admin.register(PriceHistory)
class PriceHistoryAdmin(admin.ModelAdmin):
    list_display = ['partner_item', 'price', 'timestamp']
    list_filter = ['timestamp']
    search_fields = ['partner_item__article']
    readonly_fields = ('timestamp',)


@admin.register(ProductURL)
class ProductURLAdmin(admin.ModelAdmin):
    list_display = ['url', 'partner', 'user', 'is_processed', 'created_at']
    list_filter = ['partner', 'is_processed', 'created_at']
    search_fields = ['url', 'user__username']
    readonly_fields = ('created_at', 'updated_at')


@admin.register(ProductData)
class ProductDataAdmin(admin.ModelAdmin):
    list_display = ['title', 'article', 'price', 'availability', 'scraped_at']
    list_filter = ['availability', 'scraped_at']
    search_fields = ['title', 'article', 'ean']
    readonly_fields = ('scraped_at', 'updated_at')


@admin.register(UserProductCatalog)
class UserProductCatalogAdmin(admin.ModelAdmin):
    list_display = ['user', 'name', 'is_active', 'created_at']
    list_filter = ['is_active', 'user', 'created_at']
    search_fields = ['user__username', 'name']
    readonly_fields = ('created_at', 'updated_at')


@admin.register(URLMatch)
class URLMatchAdmin(admin.ModelAdmin):
    list_display = ['product_data', 'item_name', 'confidence_level', 'confidence_score', 'is_confirmed']
    list_filter = ['confidence_level', 'is_confirmed', 'created_at']
    search_fields = ['product_data__title', 'item_name']
    readonly_fields = ('created_at',)


@admin.register(TaskLog)
class TaskLogAdmin(admin.ModelAdmin):
    list_display = ['product_url', 'task_type', 'status', 'started_at', 'completed_at']
    list_filter = ['task_type', 'status', 'created_at']
    search_fields = ['product_url__url', 'celery_task_id']
    readonly_fields = ('created_at',)


@admin.register(SyncSchedule)
class SyncScheduleAdmin(admin.ModelAdmin):
    list_display = ['user', 'catalog', 'frequency', 'is_active', 'last_synced', 'next_sync']
    list_filter = ['frequency', 'is_active']
    search_fields = ['user__username', 'catalog__name']
    readonly_fields = ('created_at', 'updated_at')
