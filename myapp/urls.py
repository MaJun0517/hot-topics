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
    path('', include(router.urls)),
]
