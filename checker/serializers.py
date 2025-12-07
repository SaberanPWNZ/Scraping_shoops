from rest_framework import serializers
from checker.models import (
    PartnerItem, Partner, ProductURL, ProductData, 
    UserProductCatalog, URLMatch, TaskLog, SyncSchedule
)


class PartnerScrapingInfoSerializer(serializers.Serializer):
    pass


class PartnerItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PartnerItem
        fields = ['article', 'availability', 'price', 'status', 'last_updated', 'partner']


class PartnerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Partner
        fields = ['id', 'name', 'web_site', 'logo', 'slug', 'is_active']
        read_only_fields = ['id', 'slug']


class ProductDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductData
        fields = [
            'id', 'title', 'description', 'price', 'rrp_price', 
            'article', 'ean', 'warranty', 'image_url', 
            'availability', 'raw_data', 'scraped_at', 'updated_at'
        ]
        read_only_fields = ['id', 'scraped_at', 'updated_at', 'raw_data']


class ProductURLSerializer(serializers.ModelSerializer):
    scraped_data = ProductDataSerializer(read_only=True)
    partner_display = serializers.CharField(source='get_partner_display', read_only=True)
    
    class Meta:
        model = ProductURL
        fields = [
            'id', 'url', 'partner', 'partner_display', 'user', 
            'is_processed', 'created_at', 'updated_at', 'scraped_data'
        ]
        read_only_fields = ['id', 'user', 'partner', 'is_processed', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        # Set user from request context
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['user'] = request.user
        return super().create(validated_data)


class URLMatchSerializer(serializers.ModelSerializer):
    product_title = serializers.CharField(source='product_data.title', read_only=True)
    confidence_level_display = serializers.CharField(
        source='get_confidence_level_display', read_only=True
    )
    
    class Meta:
        model = URLMatch
        fields = [
            'id', 'product_data', 'product_title', 'item_id', 'item_name',
            'confidence_level', 'confidence_level_display', 'confidence_score',
            'match_reasons', 'is_confirmed', 'confirmed_by', 'confirmed_at', 'created_at'
        ]
        read_only_fields = [
            'id', 'product_data', 'confidence_score', 'match_reasons',
            'confirmed_by', 'confirmed_at', 'created_at'
        ]


class UserProductCatalogSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProductCatalog
        fields = [
            'id', 'user', 'name', 'description', 'is_active', 
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['user'] = request.user
        return super().create(validated_data)


class TaskLogSerializer(serializers.ModelSerializer):
    task_type_display = serializers.CharField(source='get_task_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = TaskLog
        fields = [
            'id', 'product_url', 'task_type', 'task_type_display', 'status',
            'status_display', 'celery_task_id', 'error_message', 'result',
            'started_at', 'completed_at', 'created_at'
        ]
        read_only_fields = [
            'id', 'product_url', 'task_type', 'status', 'celery_task_id',
            'error_message', 'result', 'started_at', 'completed_at', 'created_at'
        ]


class SyncScheduleSerializer(serializers.ModelSerializer):
    frequency_display = serializers.CharField(source='get_frequency_display', read_only=True)
    
    class Meta:
        model = SyncSchedule
        fields = [
            'id', 'user', 'catalog', 'frequency', 'frequency_display',
            'is_active', 'last_synced', 'next_sync', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'user', 'last_synced', 'next_sync', 'created_at', 'updated_at'
        ]
    
    def create(self, validated_data):
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            validated_data['user'] = request.user
        return super().create(validated_data)
