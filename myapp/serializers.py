from rest_framework import serializers
from myapp.models import Platform, HotArticle


class PlatformSerializer(serializers.ModelSerializer):
    class Meta:
        model = Platform
        fields = ['id', 'name', 'slug', 'color', 'icon', 'sort_order', 'is_active']


class HotArticleListSerializer(serializers.ModelSerializer):
    platform_name = serializers.CharField(source='platform.name', read_only=True)
    platform_slug = serializers.CharField(source='platform.slug', read_only=True)
    platform_color = serializers.CharField(source='platform.color', read_only=True)
    platform_icon = serializers.CharField(source='platform.icon', read_only=True)

    class Meta:
        model = HotArticle
        fields = [
            'id', 'title', 'summary', 'source_url',
            'platform', 'platform_name', 'platform_slug',
            'platform_color', 'platform_icon',
            'heat_score', 'cover_image', 'published_at', 'created_at',
        ]


class HotArticleDetailSerializer(HotArticleListSerializer):
    class Meta(HotArticleListSerializer.Meta):
        pass
