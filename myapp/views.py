import os
import subprocess
import sys
import django_filters
from django.conf import settings
from rest_framework import viewsets, filters, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Count
from myapp.models import Platform, HotArticle
from myapp.serializers import (
    PlatformSerializer,
    HotArticleListSerializer,
    HotArticleDetailSerializer,
    RegisterSerializer,
    LoginSerializer,
    UserSerializer,
)


class FlexiblePagination(PageNumberPagination):
    page_size = 5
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


FEISHU_USER_ID = 'ou_5f84f06d0df562e08ba82c33bc047982'


def _push_to_feishu():
    """生成飞书热点速报 Markdown 并通过 lark-cli 推送，返回状态字符串"""
    from myapp.models import Platform, HotArticle

    # 生成 Markdown 速报
    lines = ['📊 每日热点速报', '']
    for p in Platform.objects.filter(is_active=True):
        top3 = HotArticle.objects.filter(platform=p).order_by('-heat_score')[:3]
        if not top3:
            continue
        lines.append(f'**{p.name}**')
        for a in top3:
            if a.heat_score >= 10000:
                h = f'{a.heat_score // 10000}w'
            else:
                h = str(a.heat_score)
            lines.append(f'- [{a.title}]({a.source_url})  🔥{h}')
        lines.append('')
    lines.append('---')
    lines.append('⚡ 多平台热点聚合 | 自动抓取 + AI 分析')
    report_text = '\n'.join(lines)

    # 保存到文件（方便排查）
    report_path = os.path.join(settings.BASE_DIR, 'feishu_report.md')
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report_text)

    # 通过 lark-cli 发送
    try:
        result = subprocess.run(
            ['lark-cli', 'im', '+messages-send',
             '--user-id', FEISHU_USER_ID,
             '--markdown', report_text],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=30,
        )
        if result.returncode == 0:
            return '飞书推送成功'
        return f'飞书推送失败: {result.stderr[:200]}'
    except FileNotFoundError:
        return 'lark-cli 未安装，跳过飞书推送'
    except subprocess.TimeoutExpired:
        return '飞书推送超时'
    except Exception as e:
        return f'飞书推送异常: {str(e)[:200]}'


@api_view(['POST'])
def refresh_data(request):
    """触发热点数据刷新（抓取 + AI 分析 + 飞书推送）"""
    try:
        result = subprocess.run(
            [sys.executable, 'manage.py', 'fetch_hot'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=120,
        )
        # 抓取成功后联动执行 AI 分析（不含 LLM，速度快）
        ai_result = subprocess.run(
            [sys.executable, 'manage.py', 'analyze_hot'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=120,
        )
        # 推送飞书速报
        feishu_msg = _push_to_feishu()
        return Response({
            'success': True,
            'message': '数据刷新 & AI 分析 & 飞书推送完成',
            'detail': feishu_msg,
            'stdout': result.stdout[-500:],
            'ai_stdout': ai_result.stdout[-500:],
        })
    except subprocess.TimeoutExpired:
        return Response(
            {'success': False, 'message': '刷新超时，请稍后重试'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    except FileNotFoundError:
        return Response(
            {'success': False, 'message': 'fetch_hot 命令未找到'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    except Exception as e:
        return Response(
            {'success': False, 'message': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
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


# --------- AI 分析 API ----------

@api_view(['POST'])
def analyze_articles(request):
    """触发 AI 分析（关键词提取 + 情感分析）"""
    try:
        result = subprocess.run(
            [sys.executable, 'manage.py', 'analyze_hot'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=120,
        )
        return Response({
            'success': True,
            'message': 'AI 分析完成',
            'stdout': result.stdout[-1000:],
        })
    except subprocess.TimeoutExpired:
        return Response(
            {'success': False, 'message': 'AI 分析超时，请稍后重试'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    except Exception as e:
        return Response(
            {'success': False, 'message': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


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

    # 同时收集跨平台洞察
    cross_platform = qs.filter(ai_summary__startswith='[Cross').order_by('-heat_score').first()
    if cross_platform and cross_platform.ai_summary.strip() not in ai_summaries:
        ai_summaries.insert(0, cross_platform.ai_summary.strip())

    return Response({
        'platform': platform_slug,
        'analyzed_count': len(top_articles),
        'top_keywords': all_keywords[:15],
        'sentiment': sentiment_counts,
        'trend_summaries': ai_summaries,
        'articles': HotArticleListSerializer(top_articles[:5], many=True).data,
    })
