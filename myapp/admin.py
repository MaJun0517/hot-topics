from django.contrib import admin
from myapp.models import Platform, Source, HotArticle, NewsItem


@admin.register(Platform)
class PlatformAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'category', 'color', 'icon', 'display_type', 'sort_order', 'is_active']
    list_editable = ['category', 'display_type', 'sort_order', 'is_active']
    list_filter = ['category', 'is_active']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(NewsItem)
class NewsItemAdmin(admin.ModelAdmin):
    list_display = ['title', 'source_name', 'heat_score', 'ai_importance', 'is_digest', 'cluster_size', 'published_at']
    list_filter = ['source_name', 'is_digest']
    search_fields = ['title', 'content']
    ordering = ['-ai_importance', '-heat_score']


@admin.register(HotArticle)
class HotArticleAdmin(admin.ModelAdmin):
    list_display = ['title', 'platform', 'heat_score', 'published_at', 'created_at']
    list_filter = ['platform']
    search_fields = ['title', 'summary']
    ordering = ['-heat_score']


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'platform', 'source_type', 'is_active',
                    'backend_chain', 'last_collected_at']
    list_editable = ['is_active']
    list_filter = ['platform', 'is_active', 'source_type']
    search_fields = ['name', 'slug']
