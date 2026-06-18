import subprocess
import sys
import django_filters
from rest_framework import viewsets, filters, status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django_filters.rest_framework import DjangoFilterBackend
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


@api_view(['POST'])
def refresh_data(request):
    """触发热点数据刷新"""
    try:
        result = subprocess.run(
            [sys.executable, 'manage.py', 'fetch_hot'],
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=120,
        )
        return Response({
            'success': True,
            'message': '数据刷新成功',
            'stdout': result.stdout[-500:],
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
