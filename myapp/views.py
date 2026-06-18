import django_filters
from rest_framework import viewsets, filters
from django_filters.rest_framework import DjangoFilterBackend
from myapp.models import Platform, HotArticle
from myapp.serializers import (
    PlatformSerializer,
    HotArticleListSerializer,
    HotArticleDetailSerializer,
)


class ArticleFilter(django_filters.FilterSet):
    platform = django_filters.CharFilter(field_name='platform__slug')

    class Meta:
        model = HotArticle
        fields = ['platform']


class PlatformViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Platform.objects.all()
    serializer_class = PlatformSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['is_active']


class QSearchFilter(filters.SearchFilter):
    search_param = 'q'


class ArticleViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = HotArticle.objects.select_related('platform').all()
    serializer_class = HotArticleListSerializer  # default for OpenAPI schema
    filter_backends = [DjangoFilterBackend, QSearchFilter, filters.OrderingFilter]
    filterset_class = ArticleFilter
    search_fields = ['title', 'summary']
    ordering_fields = ['heat_score', 'published_at', 'created_at']
    ordering = ['-heat_score']

    def get_serializer_class(self):
        if self.action == 'list':
            return HotArticleListSerializer
        return HotArticleDetailSerializer
