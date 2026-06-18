from django.urls import path, include
from rest_framework.routers import DefaultRouter
from myapp.views import PlatformViewSet, ArticleViewSet

router = DefaultRouter()
router.register(r'platforms', PlatformViewSet, basename='platform')
router.register(r'articles', ArticleViewSet, basename='article')

urlpatterns = [
    path('', include(router.urls)),
]
