from django.urls import path, include
from rest_framework.routers import DefaultRouter
from myapp.views import (
    PlatformViewSet,
    ArticleViewSet,
    NewsItemViewSet,
    register,
    login,
    logout,
    user_info,
    refresh_data,
    ai_analysis_overview,
    ai_analysis_run,
    collection_status,
    trend_overview,
    news_digest,
    news_sources,
    ai_conversations,
    ai_conversation_detail,
    ai_messages,
    ai_stream,
    ai_stream_cancel,
    ai_conversation_context,
    ai_pending_approval,
    ai_approval_resolve,
    ai_report_download,
    ai_usage_summary,
    semantic_search_view,
    feishu_push,
    feishu_push_history,
    feishu_push_preview,
)

router = DefaultRouter()
router.register(r'platforms', PlatformViewSet, basename='platform')
router.register(r'articles', ArticleViewSet, basename='article')
router.register(r'news', NewsItemViewSet, basename='news')

urlpatterns = [
    path('auth/register/', register, name='auth-register'),
    path('auth/login/', login, name='auth-login'),
    path('auth/logout/', logout, name='auth-logout'),
    path('auth/me/', user_info, name='auth-me'),
    path('refresh/', refresh_data, name='refresh-data'),
    path('ai-analysis/', ai_analysis_overview, name='ai-analysis-overview'),
    path('ai-analysis/run/', ai_analysis_run, name='ai-analysis-run'),
    path('collection-status/', collection_status, name='collection-status'),
    path('trends/', trend_overview, name='trend-overview'),
    # 新闻（资讯流）— 显式 path 放 router.register 之前，避免被 news/{pk} 遮蔽
    path('news/digest/', news_digest, name='news-digest'),
    path('news/sources/', news_sources, name='news-sources'),
    # 规范路径（带尾斜杠，与全站约定一致）
    path('ai/conversations/', ai_conversations, name='ai-conversations'),
    path('ai/conversations/<int:conversation_id>/', ai_conversation_detail, name='ai-conversation-detail'),
    path('ai/conversations/<int:conversation_id>/messages/', ai_messages, name='ai-messages'),
    path('ai/conversations/<int:conversation_id>/stream/', ai_stream, name='ai-stream'),
    path('ai/conversations/<int:conversation_id>/cancel/', ai_stream_cancel, name='ai-stream-cancel'),
    path('ai/conversations/<int:conversation_id>/pending-approval/', ai_pending_approval, name='ai-pending-approval'),
    path('ai/conversations/<int:conversation_id>/context/', ai_conversation_context, name='ai-conversation-context'),
    path('ai/approvals/<int:approval_id>/resolve/', ai_approval_resolve, name='ai-approval-resolve'),
    path('ai/reports/download/<str:filename>/', ai_report_download, name='ai-report-download'),
    path('ai/usage/summary/', ai_usage_summary, name='ai-usage-summary'),
    path('search/semantic/', semantic_search_view, name='search-semantic'),
    path('feishu/push/', feishu_push, name='feishu-push'),
    path('feishu/history/', feishu_push_history, name='feishu-push-history'),
    path('feishu/preview/', feishu_push_preview, name='feishu-push-preview'),
    path('', include(router.urls)),
]
