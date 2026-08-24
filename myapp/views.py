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
    """获取跨平台 AI 分析概览"""
    platform_slug = request.query_params.get('platform', None)

    qs = HotArticle.objects.select_related('platform').filter(
        ai_analyzed_at__isnull=False
    )
    if platform_slug:
        qs = qs.filter(platform__slug=platform_slug)

    top_articles = qs.order_by('-heat_score')[:20]

    # 汇总关键词
    all_keywords: list[str] = []
    sentiment_counts = {'positive': 0, 'negative': 0, 'neutral': 0}
    ai_summaries: list[str] = []

    for a in top_articles:
        for kw in (a.ai_keywords or []):
            if kw not in all_keywords:
                all_keywords.append(kw)
        if a.ai_sentiment in sentiment_counts:
            sentiment_counts[a.ai_sentiment] += 1

    # 从所有已分析文章中收集 LLM 趋势摘要（含非 Top20 文章）
    for a in qs.exclude(ai_summary='').order_by('-heat_score'):
        summary = a.ai_summary.strip()
        if summary and summary not in ai_summaries:
            ai_summaries.append(summary)

    # 跨平台洞察置顶：优先结构化字段，兼容旧数据的前缀协议
    # 注意：cross 摘要通常已在收集列表中，需先移除再置顶，否则守卫会阻止排序
    cross_platform = qs.filter(ai_summary_type='cross').order_by('-heat_score').first()
    if cross_platform is None:
        cross_platform = qs.filter(ai_summary__startswith='[Cross').order_by('-heat_score').first()
    if cross_platform:
        cross_text = cross_platform.ai_summary.strip()
        if cross_text in ai_summaries:
            ai_summaries.remove(cross_text)
        ai_summaries.insert(0, cross_text)

    return Response({
        'platform': platform_slug,
        'analyzed_count': len(top_articles),
        'top_keywords': all_keywords[:15],
        'sentiment': sentiment_counts,
        'trend_summaries': ai_summaries,
        'articles': HotArticleListSerializer(top_articles[:5], many=True).data,
    })
