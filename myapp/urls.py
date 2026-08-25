from django.urls import path, include
from rest_framework.routers import DefaultRouter
from myapp.views import (
    PlatformViewSet,
    ArticleViewSet,
    register,
    login,
    logout,
    user_info,
    refresh_data,
    analyze_articles,
    collection_status,
    trend_overview,
    ai_conversations,
    ai_conversation_detail,
    ai_messages,
    ai_stream,
    ai_pending_approval,
    ai_approval_resolve,
    ai_report_download,
    ai_usage_summary,
)

router = DefaultRouter()
router.register(r'platforms', PlatformViewSet, basename='platform')
router.register(r'articles', ArticleViewSet, basename='article')

urlpatterns = [
    path('auth/register/', register, name='auth-register'),
    path('auth/login/', login, name='auth-login'),
    path('auth/logout/', logout, name='auth-logout'),
    path('auth/me/', user_info, name='auth-me'),
    path('refresh/', refresh_data, name='refresh-data'),
    path('analyze/', analyze_articles, name='analyze-articles'),
    path('collection-status/', collection_status, name='collection-status'),
    path('trends/', trend_overview, name='trend-overview'),
    # 规范路径（带尾斜杠，与全站约定一致）
    path('ai/conversations/', ai_conversations, name='ai-conversations'),
    path('ai/conversations/<int:conversation_id>/', ai_conversation_detail, name='ai-conversation-detail'),
    path('ai/conversations/<int:conversation_id>/messages/', ai_messages, name='ai-messages'),
    path('ai/conversations/<int:conversation_id>/stream/', ai_stream, name='ai-stream'),
    path('ai/conversations/<int:conversation_id>/pending-approval/', ai_pending_approval, name='ai-pending-approval'),
    path('ai/approvals/<int:approval_id>/resolve/', ai_approval_resolve, name='ai-approval-resolve'),
    path('ai/reports/download/<str:filename>/', ai_report_download, name='ai-report-download'),
    path('ai/usage/summary/', ai_usage_summary, name='ai-usage-summary'),
    # 无尾斜杠别名（brief 测试以不带尾斜杠调用；两者皆可，避免 APPEND_SLASH 301）
    path('ai/conversations', ai_conversations),
    path('ai/conversations/<int:conversation_id>', ai_conversation_detail),
    path('ai/conversations/<int:conversation_id>/messages', ai_messages),
    path('ai/conversations/<int:conversation_id>/stream', ai_stream),
    path('ai/conversations/<int:conversation_id>/pending-approval', ai_pending_approval),
    path('ai/approvals/<int:approval_id>/resolve', ai_approval_resolve),
    path('ai/reports/download/<str:filename>', ai_report_download),
    path('ai/usage/summary', ai_usage_summary),
    path('', include(router.urls)),
]
