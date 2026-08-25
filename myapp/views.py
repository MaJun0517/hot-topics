import django_filters
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets, filters, status, permissions
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from myapp.models import Platform, HotArticle, Source
from myapp.services import ingest
from myapp.serializers import (
    PlatformSerializer,
    HotArticleListSerializer,
    HotArticleDetailSerializer,
    SourceStatusSerializer,
    RegisterSerializer,
    LoginSerializer,
    UserSerializer,
)


class FlexiblePagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


# --------- Auth Views ----------

@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def register(request):
    """用户注册"""
    serializer = RegisterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    user = serializer.save()
    token, _ = Token.objects.get_or_create(user=user)
    return Response({
        'token': token.key,
        'user': UserSerializer(user).data,
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([permissions.AllowAny])
def login(request):
    """用户登录"""
    serializer = LoginSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({'detail': '用户名或密码错误'}, status=status.HTTP_400_BAD_REQUEST)
    user = serializer.validated_data['user']
    token, _ = Token.objects.get_or_create(user=user)
    return Response({
        'token': token.key,
        'user': UserSerializer(user).data,
    })


@api_view(['POST'])
def logout(request):
    """用户退出"""
    if request.auth:
        request.auth.delete()
    return Response({'detail': '已退出登录'})


@api_view(['GET'])
def user_info(request):
    """获取当前用户信息"""
    return Response(UserSerializer(request.user).data)


# --------- 刷新 & AI 分析（进程内编排，不再 subprocess 重入 Django）---------

@api_view(['POST'])
def refresh_data(request):
    """一键刷新：抓取 → AI 分析(含 LLM) → 飞书推送"""
    try:
        result = ingest.run_refresh()
        return Response({
            'success': True,
            'message': '数据刷新 & AI 分析 & 飞书推送完成',
            'detail': result['feishu'],
            'fetch': result['fetch'],
            'analyze': result['analyze'],
        })
    except Exception as e:
        return Response(
            {'success': False, 'message': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@api_view(['POST'])
def analyze_articles(request):
    """触发 AI 分析（关键词提取 + 情感分析；?llm=1 或 body.llm=true 时含 LLM 摘要）"""
    with_llm = (
        request.query_params.get('llm') == '1'
        or (request.data or {}).get('llm') is True
    )
    try:
        result = ingest.analyze_all(with_llm=with_llm)
        return Response({
            'success': True,
            'message': 'AI 分析完成',
            'analyzed': result['analyzed'],
            'platforms': result['platforms'],
            'llm_enabled': result['llm_enabled'],
            'llm_summaries_written': result['llm_summaries_written'],
        })
    except Exception as e:
        return Response(
            {'success': False, 'message': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def collection_status(request):
    """采集状态聚合：源健康 + 上升话题（P3 采集状态页数据源）"""
    sources = Source.objects.select_related('platform').filter(is_active=True).order_by('sort_order')
    rising = ingest.detect_rising_topics(top_n=10)
    return Response({
        'sources': SourceStatusSerializer(sources, many=True).data,
        'rising_topics': [
            {'title': r['title'], 'platform': r['platform_slug'],
             'heat': r['heat'], 'growth_ratio': r['growth_ratio'],
             'first_seen_at': r['first_seen_at']}
            for r in rising
        ],
    })


# --------- Article / Platform 只读 API ----------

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
    serializer_class = HotArticleListSerializer
    pagination_class = FlexiblePagination
    filter_backends = [DjangoFilterBackend, QSearchFilter, filters.OrderingFilter]
    filterset_class = ArticleFilter
    search_fields = ['title', 'summary']
    ordering_fields = ['heat_score', 'published_at', 'created_at']
    ordering = ['-heat_score']

    def get_serializer_class(self):
        if self.action == 'list':
            return HotArticleListSerializer
        return HotArticleDetailSerializer


# --------- AI 趋势概览 ----------

@api_view(['GET'])
def trend_overview(request):
    """获取跨平台 AI 分析概览（聚合逻辑在 myapp/services/trends.py）"""
    from myapp.services.trends import trend_overview as _trend_overview
    platform_slug = request.query_params.get('platform', None)
    return Response(_trend_overview(platform_slug))
