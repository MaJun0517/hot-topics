from rest_framework import serializers
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from myapp.models import Platform, HotArticle, NewsItem, Source, AiConversation, AiMessage, PushRecord


# --------- Auth Serializers ----------

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    nickname = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ['username', 'password', 'email', 'nickname']

    def create(self, validated_data):
        nickname = validated_data.pop('nickname', '')
        user = User.objects.create_user(
            username=validated_data['username'],
            password=validated_data['password'],
            email=validated_data.get('email', ''),
        )
        if nickname:
            user.last_name = nickname
            user.save()
        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(username=attrs['username'], password=attrs['password'])
        if not user:
            raise serializers.ValidationError('用户名或密码错误')
        attrs['user'] = user
        return attrs


class UserSerializer(serializers.ModelSerializer):
    nickname = serializers.CharField(source='last_name', read_only=True)
    is_staff = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'nickname', 'is_staff', 'date_joined']


# --------- Platform / Article Serializers ----------


class PlatformSerializer(serializers.ModelSerializer):
    class Meta:
        model = Platform
        fields = ['id', 'name', 'slug', 'color', 'icon', 'display_type', 'category',
                  'sort_order', 'is_active']


class HotArticleListSerializer(serializers.ModelSerializer):
    platform_name = serializers.CharField(source='platform.name', read_only=True)
    platform_slug = serializers.CharField(source='platform.slug', read_only=True)
    platform_color = serializers.CharField(source='platform.color', read_only=True)
    platform_icon = serializers.CharField(source='platform.icon', read_only=True)

    class Meta:
        model = HotArticle
        fields = [
            'id', 'title', 'summary', 'source_url',
            'platform', 'platform_name', 'platform_slug',
            'platform_color', 'platform_icon',
            'heat_score', 'hot_level', 'is_pinned', 'cover_image', 'published_at', 'created_at',
            # AI 分析
            'ai_keywords', 'ai_sentiment', 'ai_analyzed_at',
        ]


class HotArticleDetailSerializer(HotArticleListSerializer):
    heat_trajectory = serializers.SerializerMethodField()

    class Meta(HotArticleListSerializer.Meta):
        fields = HotArticleListSerializer.Meta.fields + [
            'ai_summary', 'ai_summary_type', 'heat_trajectory',
        ]

    def get_heat_trajectory(self, obj):
        """热度轨迹：最近最多 30 条 HeatSnapshot（P3 详情页上升轨迹）。"""
        from myapp.models import HeatSnapshot
        snaps = (HeatSnapshot.objects.filter(article_id=obj.pk)
                 .order_by('-captured_at')[:30])
        return [
            {'captured_at': s.captured_at.isoformat(), 'heat': s.heat}
            for s in snaps
        ][::-1]  # 时间正序


# --------- News（资讯流） ----------


class NewsItemListSerializer(serializers.ModelSerializer):
    class Meta:
        model = NewsItem
        fields = [
            'id', 'title', 'source_url', 'source_name', 'category',
            'heat_score', 'ai_importance', 'ai_summary', 'ai_reason',
            'cluster_key', 'cluster_size', 'is_digest',
            'published_at', 'created_at',
        ]


class NewsItemDetailSerializer(NewsItemListSerializer):
    class Meta(NewsItemListSerializer.Meta):
        fields = NewsItemListSerializer.Meta.fields + ['content', 'first_seen_at']


# --------- Source 状态（采集状态页） ----------


class SourceStatusSerializer(serializers.ModelSerializer):
    platform = serializers.CharField(source='platform.slug', read_only=True)

    class Meta:
        model = Source
        fields = ['slug', 'name', 'source_type', 'platform', 'backend_chain',
                  'is_active', 'last_collected_at', 'last_result']


# --------- AI 工作台 ----------


class AiConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = AiConversation
        fields = ['id', 'title', 'model', 'created_at', 'updated_at']
        read_only_fields = ['id', 'model', 'created_at', 'updated_at']


class AiMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AiMessage
        fields = ['id', 'role', 'content', 'model', 'tool_calls', 'tool_results',
                  'extra', 'created_at']
        read_only_fields = fields


# --------- 飞书推送 ----------


class PushRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = PushRecord
        fields = ['id', 'report_type', 'channel', 'recipient_type', 'recipient',
                  'status', 'error_message', 'message_id', 'content_preview', 'created_at']
        read_only_fields = fields
