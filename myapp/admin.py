from django.contrib import admin
from myapp.models import Platform, Source, HotArticle


@admin.register(Platform)
class PlatformAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'color', 'icon', 'display_type', 'sort_order', 'is_active']
    list_editable = ['display_type', 'sort_order', 'is_active']
    prepopulated_fields = {'slug': ('name',)}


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
