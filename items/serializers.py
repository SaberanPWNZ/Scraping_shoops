from rest_framework import serializers
from .models import Item, Warranty, Category, Status, Brand


class ItemCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating Item objects"""
    
    class Meta:
        model = Item
        fields = [
            'id',
            'name',
            'description',
            'article',
            'rrp_price',
            'status',
            'image_url',
            'original_url',
            'warranty',
            'ean',
            'category',
            'brand',
            'model',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ItemListSerializer(serializers.ModelSerializer):
    """Serializer for listing Item objects"""
    
    class Meta:
        model = Item
        fields = [
            'id',
            'name',
            'article',
            'brand',
            'category',
            'rrp_price',
            'status',
            'image_url',
        ]


class ItemDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for Item objects"""
    
    class Meta:
        model = Item
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']