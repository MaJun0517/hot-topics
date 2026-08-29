import re
from datetime import timedelta
from pathlib import Path

import django_filters
from django.conf import settings
from django.db.models import Sum
from django.http import FileResponse, StreamingHttpResponse
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets, filters, status, permissions
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from myapp.models import (
    Platform, HotArticle, NewsItem, Source,
    AiApproval, AiConversation, AiMessage, AiToolRun, AiUsage,
    TrendAnalysis, PushRecord,
)
from myapp.services import ingest
from myapp.services.ai_agent.repo import (
    create_conversation,
    list_conversations,
    get_conversation,
    rename_conversation,
    delete_conversation,
    list_messages,
    get_pending_approval,
    get_user_daily_usage,
)
from myapp.services.ai_agent.streaming import stream_chat_sync, stream_approval_resolve_sync, request_cancel
from myapp.services.ai_agent.cost import estimate_cost
from myapp.serializers import (
    PlatformSerializer,
    HotArticleListSerializer,
    HotArticleDetailSerializer,
    NewsItemListSerializer,
    NewsItemDetailSerializer,
    SourceStatusSerializer,
    RegisterSerializer,
    LoginSerializer,
    UserSerializer,
    AiConversationSerializer,
    AiMessageSerializer,
    PushRecordSerializer,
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
    """一键刷新：抓取热榜 + 新闻漏斗 + AI 分析（run_refresh 返回 {fetch, news, analysis}）"""
    try:
        result = ingest.run_refresh()
        return Response({
            'success': True,
            'message': '数据刷新完成',
            'detail': None,
            'fetch': result.get('fetch'),
            'news': result.get('news'),
            'analysis': result.get('analysis'),
        })
    except Exception as e:
        return Response(
            {'success': False, 'message': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@api_view(['GET'])
def ai_analysis_overview(request):
    """AI 分析快照（GET 不触发计算）：最新快照 + 新鲜度状态。"""
    fresh_minutes = settings.AI_ANALYSIS_FRESH_MINUTES
    snapshot = TrendAnalysis.objects.first()
    if snapshot is None:
        return Response({
            'exists': False, 'is_fresh': False, 'stale': True,
            'generated_at': None, 'fresh_window_minutes': fresh_minutes, 'data': None,
        })
    stale = timezone.now() - snapshot.generated_at > timedelta(minutes=fresh_minutes)
    return Response({
        'exists': True, 'is_fresh': not stale, 'stale': stale,
        'generated_at': snapshot.generated_at.isoformat(),
        'fresh_window_minutes': fresh_minutes,
        'data': snapshot.payload,
    })


@api_view(['POST'])
def ai_analysis_run(request):
    """手动触发 AI 分析（幂等覆盖最新快照）。LLM 失败已降级，正常不会 500。"""
    try:
        from myapp.services import analysis
        payload = analysis.run_analysis()
        analysis.save_snapshot(payload)
        return Response({
            'exists': True, 'is_fresh': True, 'stale': False,
            'generated_at': payload['generated_at'],
            'fresh_window_minutes': settings.AI_ANALYSIS_FRESH_MINUTES,
            'data': payload,
        })
    except Exception as e:
        return Response(
            {'success': False, 'message': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@api_view(['GET'])
def collection_status(request):
    """采集状态聚合：源健康 + 上升话题（P3 采集状态页数据源，公开）"""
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
    # 置顶项在队首，其余仍按热度降序（原始排序不受影响）
    ordering = ['-is_pinned', '-heat_score']

    def get_serializer_class(self):
        if self.action == 'list':
            return HotArticleListSerializer
        return HotArticleDetailSerializer


# --------- News（资讯流）API ----------

class NewsFilter(django_filters.FilterSet):
    source = django_filters.CharFilter(field_name='source_name', lookup_expr='icontains')
    digest = django_filters.BooleanFilter(field_name='is_digest')
    category = django_filters.ChoiceFilter(field_name='category',
                                           choices=NewsItem.Category.choices)

    class Meta:
        model = NewsItem
        fields = ['source', 'digest', 'category']


class NewsItemViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = NewsItem.objects.all()
    serializer_class = NewsItemListSerializer
    pagination_class = FlexiblePagination
    filter_backends = [DjangoFilterBackend, QSearchFilter, filters.OrderingFilter]
    filterset_class = NewsFilter
    search_fields = ['title', 'content']
    ordering_fields = ['ai_importance', 'heat_score', 'published_at', 'created_at']
    ordering = ['-ai_importance', '-heat_score', '-published_at']

    def get_serializer_class(self):
        if self.action == 'list':
            return NewsItemListSerializer
        return NewsItemDetailSerializer


@api_view(['GET'])
def news_digest(request):
    """今日要闻：按分类分组（官方要闻 / 科技要闻），各按 AI 重要度 + 借热度排序。"""
    per_cat = int(request.query_params.get('per_category', 6))
    digest = NewsItem.objects.filter(is_digest=True)
    result = {}
    for cat in ('official', 'tech'):
        qs = digest.filter(category=cat) \
            .order_by('-ai_importance', '-heat_score', '-published_at')[:per_cat]
        result[cat] = NewsItemListSerializer(qs, many=True).data
    return Response(result)


@api_view(['GET'])
def news_sources(request):
    """新闻源统计：各 source_name 的分类/条数/最新发布时间。"""
    from django.db.models import Count, Max
    rows = (NewsItem.objects.values('source_name', 'category')
            .annotate(cnt=Count('id'), latest=Max('published_at'))
            .order_by('-cnt'))
    return Response(list(rows))


# --------- AI 趋势概览 ----------

@api_view(['GET'])
def trend_overview(request):
    """获取跨平台 AI 分析概览（聚合逻辑在 myapp/services/trends.py）"""
    from myapp.services.trends import trend_overview as _trend_overview
    platform_slug = request.query_params.get('platform', None)
    return Response(_trend_overview(platform_slug))


# --------- AI 工作台（会话 / 消息 / 流式 / 审批 / 报告 / 用量）---------

REPORT_DIR = Path(__file__).resolve().parent.parent / 'tmp_reports'
_REPORT_RE = re.compile(r'^[a-zA-Z0-9_\-\.]+\.(xlsx)$')


def _anonymous_user():
    """未登录会话的默认归属用户（AI 工作台不做独立登录门槛，登录仍可选用于个人会话）。"""
    from django.contrib.auth.models import User
    u, _ = User.objects.get_or_create(
        username='guest', defaults={'first_name': '游客', 'is_active': True},
    )
    return u


def _effective_user_id(request) -> int:
    """已登录用其 id；未登录用 guest 用户 id。"""
    if request.user and request.user.is_authenticated:
        return request.user.id
    return _anonymous_user().id


@api_view(['GET', 'POST'])
def ai_conversations(request):
    uid = _effective_user_id(request)
    if request.method == 'GET':
        return Response(AiConversationSerializer(list_conversations(uid), many=True).data)
    data = request.data or {}
    c = create_conversation(uid, data.get('title'))
    return Response(AiConversationSerializer(c).data, status=201)


@api_view(['PUT', 'DELETE'])
def ai_conversation_detail(request, conversation_id):
    uid = _effective_user_id(request)
    if request.method == 'PUT':
        c = rename_conversation(conversation_id, uid, (request.data or {}).get('title', ''))
        return Response(AiConversationSerializer(c).data) if c else Response(status=404)
    if delete_conversation(conversation_id, uid):
        _cleanup_checkpoint(str(conversation_id))
        return Response(status=204)
    return Response(status=404)


def _cleanup_checkpoint(thread_id: str) -> None:
    """删除 LangGraph checkpoint 三表对应 thread（尽力而为）。"""
    from django.db import connection
    with connection.cursor() as cur:
        for table in ('checkpoint_writes', 'checkpoint_blobs', 'checkpoints'):
            try:
                cur.execute(f'DELETE FROM {table} WHERE thread_id = %s', [thread_id])
            except Exception:
                pass


@api_view(['GET'])
def ai_messages(request, conversation_id):
    if not get_conversation(conversation_id, _effective_user_id(request)):
        return Response(status=404)
    msgs = list_messages(conversation_id)
    return Response(AiMessageSerializer(msgs, many=True).data)


@api_view(['GET'])
def ai_conversation_context(request, conversation_id):
    """当前会话的上下文窗口用量（DeepSeek V4 上下文 1M tokens）。

    used_tokens 优先取最近一次用量记录的真实 input+cache；空会话回退按消息内容估算。
    """
    uid = _effective_user_id(request)
    if not get_conversation(conversation_id, uid):
        return Response(status=404)
    window = 1_000_000  # DeepSeek V4 上下文长度
    from myapp.models import AiUsage
    last = AiUsage.objects.filter(conversation_id=conversation_id).order_by('-id').first()
    if last:
        used = int(last.input_tokens or 0) + int(last.cache_read_tokens or 0)
    else:
        from myapp.services.ai_agent.agent_graph import SYSTEM_PROMPT, _estimate_text_tokens
        msgs = list_messages(conversation_id)
        used = _estimate_text_tokens(SYSTEM_PROMPT) + sum(_estimate_text_tokens(m.content or '') for m in msgs)
    return Response({'used_tokens': used, 'window': window,
                     'used_pct': round(used / window * 100, 2) if window else 0})


@api_view(['POST'])
def ai_stream(request, conversation_id):
    uid = _effective_user_id(request)
    if not get_conversation(conversation_id, uid):
        return Response(status=404)
    data = request.data or {}
    message = data.get('message', '').strip()
    if not message:
        return Response({'detail': '消息不能为空'}, status=400)
    # IMPORTANT 5：强制每日用量上限（settings.AI_DAILY_REQUEST_LIMIT / AI_DAILY_TOKEN_LIMIT）
    usage = get_user_daily_usage(uid)
    req_limit = settings.AI_DAILY_REQUEST_LIMIT
    tok_limit = settings.AI_DAILY_TOKEN_LIMIT
    if req_limit and usage['request_count'] >= int(req_limit):
        return Response({'detail': '今日请求次数已达上限'}, status=429)
    if tok_limit and usage['total_tokens'] >= int(tok_limit):
        return Response({'detail': '今日 token 用量已达上限'}, status=429)
    model = data.get('model', 'fast')
    resp = StreamingHttpResponse(
        stream_chat_sync(conversation_id, uid, message, model),
        content_type='text/event-stream',
    )
    resp['Cache-Control'] = 'no-cache'
    resp['X-Accel-Buffering'] = 'no'
    return resp


@api_view(['POST'])
def ai_stream_cancel(request, conversation_id):
    """停止生成：置取消标记，SSE 循环每 chunk 检查后中断（当前步骤完成后生效）。"""
    uid = _effective_user_id(request)
    if not get_conversation(conversation_id, uid):
        return Response(status=404)
    request_cancel(conversation_id)
    return Response(status=204)


@api_view(['GET'])
def ai_pending_approval(request, conversation_id):
    if not get_conversation(conversation_id, _effective_user_id(request)):
        return Response(status=404)
    a = get_pending_approval(conversation_id)
    return Response({
        'id': a.id, 'conversation_id': a.conversation_id, 'tool_name': a.tool_name,
        'arguments': a.arguments, 'description': a.description, 'status': a.status,
    } if a else None)


@api_view(['POST'])
def ai_approval_resolve(request, approval_id):
    # 仅接受 JSON 布尔 true；字符串 "false" 不应被 bool("false") 误判为 True
    approve = (request.data or {}).get('approve') is True
    uid = _effective_user_id(request)
    conv_id = AiApproval.objects.filter(pk=approval_id).values_list('conversation_id', flat=True).first()
    if not conv_id or not get_conversation(conv_id, uid):
        return Response(status=404)
    resp = StreamingHttpResponse(
        stream_approval_resolve_sync(conv_id, uid, approval_id, approve),
        content_type='text/event-stream',
    )
    resp['Cache-Control'] = 'no-cache'
    resp['X-Accel-Buffering'] = 'no'
    return resp


@api_view(['GET'])
def ai_report_download(request, filename):
    if not _REPORT_RE.match(filename or ''):
        return Response({'detail': '非法文件名'}, status=400)
    path = REPORT_DIR / filename
    if not path.is_file():
        return Response({'detail': '文件不存在'}, status=404)
    return FileResponse(path.open('rb'), as_attachment=True, filename=filename)


@api_view(['GET'])
def ai_usage_summary(request):
    try:
        days = int(request.query_params.get('days', 30))
    except (TypeError, ValueError):
        days = 30
    since = timezone.now() - timezone.timedelta(days=days)
    rows = AiUsage.objects.filter(user_id=_effective_user_id(request), created_at__gte=since)
    totals = rows.aggregate(i=Sum('input_tokens'), o=Sum('output_tokens'),
                            t=Sum('total_tokens'), c=Sum('cache_read_tokens'))
    # 费用：按每条用量记录的「发生时点」逐条计算（档位 + 高峰/空闲时段单价），estimate_cost 返回 CNY
    cost = 0.0
    for m, i, o, c, ts in rows.values_list(
            'model', 'input_tokens', 'output_tokens', 'cache_read_tokens', 'created_at'):
        cost += estimate_cost(m, i or 0, o or 0, c or 0, when=ts)
    cost = round(cost, 4)
    by_day = list(rows.extra(select={'date': "to_char(created_at AT TIME ZONE 'Asia/Shanghai', 'YYYY-MM-DD')"})
                  .values('date').annotate(total=Sum('total_tokens')).order_by('date'))
    return Response({'totals': {
        'input_tokens': totals['i'] or 0, 'output_tokens': totals['o'] or 0,
        'total_tokens': totals['t'] or 0, 'cache_read_tokens': totals['c'] or 0,
    }, 'cost': cost, 'by_day': by_day})


@api_view(['GET'])
def semantic_search_view(request):
    """语义检索：/api/search/semantic/?q=&top_n=&source=all|hot|news。"""
    from myapp.services.embeddings import model_available
    from myapp.services.semantic import semantic_search
    q = request.query_params.get('q') or request.query_params.get('query') or ''
    try:
        top_n = int(request.query_params.get('top_n', 10))
    except (TypeError, ValueError):
        top_n = 10
    source = request.query_params.get('source', 'all')
    result = semantic_search(q, top_n=top_n, source=source)
    result['available'] = model_available()
    return Response(result)


# --------- 飞书推送 ----------


@api_view(['POST'])
def feishu_push(request):
    """推送飞书：body {report_type: report|digest, format: card|markdown, recipient, recipient_type}。"""
    from myapp.services.feishu import do_push
    body = request.data or {}
    report_type = str(body.get('report_type') or 'report')
    fmt = str(body.get('format') or 'card')
    recipient = body.get('recipient') or None
    recipient_type = str(body.get('recipient_type') or 'user')
    if report_type not in ('report', 'digest'):
        return Response({'success': False, 'message': 'report_type 仅支持 report/digest'},
                        status=status.HTTP_400_BAD_REQUEST)
    if fmt not in ('card', 'markdown'):
        return Response({'success': False, 'message': 'format 仅支持 card/markdown'},
                        status=status.HTTP_400_BAD_REQUEST)
    if recipient_type not in ('user', 'chat'):
        return Response({'success': False, 'message': 'recipient_type 仅支持 user/chat'},
                        status=status.HTTP_400_BAD_REQUEST)
    try:
        result = do_push(report_type, recipient, recipient_type, fmt)
        return Response({
            'success': result['ok'],
            'message': result['message'],
            'record': {
                'id': result['record_id'],
                'status': 'success' if result['ok'] else 'failed',
                'report_type': result['report_type'],
                'channel': result['channel'],
                'recipient': result['recipient'],
                'recipient_type': result['recipient_type'],
                'message_id': result['message_id'],
            },
        })
    except Exception as e:
        return Response({'success': False, 'message': str(e)},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def feishu_push_history(request):
    """飞书推送历史（分页）。"""
    qs = PushRecord.objects.all()
    paginator = FlexiblePagination()
    page = paginator.paginate_queryset(qs, request)
    if page is not None:
        serializer = PushRecordSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
    return Response(PushRecordSerializer(qs, many=True).data)


@api_view(['GET'])
def feishu_push_preview(request):
    """预览推送内容：/api/feishu/preview/?type=report|digest&fmt=card|markdown。

    （参数用 `fmt` 而非 `format`——DRF 会把 `format` 当作内容协商后缀，GET 会 404。）
    """
    from myapp.services.feishu import (
        build_report, build_news_digest_report, build_report_card, build_news_digest_card,
    )
    rtype = request.query_params.get('type') or request.query_params.get('report_type') or 'report'
    fmt = request.query_params.get('fmt') or 'card'
    if rtype not in ('report', 'digest'):
        return Response({'success': False, 'message': 'type 仅支持 report/digest'},
                        status=status.HTTP_400_BAD_REQUEST)
    try:
        if rtype == 'digest':
            content = build_news_digest_card() if fmt == 'card' else build_news_digest_report()
        else:
            content = build_report_card() if fmt == 'card' else build_report()
        return Response({'success': True, 'type': rtype, 'format': fmt, 'content': content})
    except Exception as e:
        return Response({'success': False, 'message': str(e)},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)