from django.contrib.auth.models import User
from django.db import models
from pgvector.django import HnswIndex, VectorField


class Platform(models.Model):
    class DisplayType(models.TextChoices):
        RANKED = 'ranked', '排行榜'
        FEED = 'feed', '信息流'

    name = models.CharField(max_length=50, verbose_name='平台名称')
    slug = models.SlugField(unique=True, verbose_name='URL标识')
    color = models.CharField(max_length=7, default='#58a6ff', verbose_name='主题色')
    icon = models.CharField(max_length=10, default='📰', verbose_name='图标')
    display_type = models.CharField(
        max_length=10,
        choices=DisplayType.choices,
        default=DisplayType.RANKED,
        verbose_name='展示方式',
    )
    class Category(models.TextChoices):
        HOT = 'hot', '热榜'
        NEWS = 'news', '资讯'
    category = models.CharField(
        max_length=10,
        choices=Category.choices,
        default=Category.HOT,
        verbose_name='分类',
        help_text='hot=热榜模块, news=资讯/新闻流模块',
    )
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='启用')

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = '平台'
        verbose_name_plural = '平台'

    def __str__(self):
        return self.name


class HotArticle(models.Model):
    title = models.CharField(max_length=200, verbose_name='标题')
    summary = models.TextField(verbose_name='摘要')
    source_url = models.URLField(max_length=500, verbose_name='原文链接')
    platform = models.ForeignKey(
        Platform, on_delete=models.CASCADE,
        related_name='articles', verbose_name='所属平台'
    )
    heat_score = models.IntegerField(default=0, verbose_name='热度值')
    hot_level = models.IntegerField(default=0, blank=True, verbose_name='热度等级(0普通/3热/5爆)')
    is_pinned = models.BooleanField(default=False, blank=True, verbose_name='置顶')
    cover_image = models.URLField(blank=True, null=True, verbose_name='封面图')
    published_at = models.DateTimeField(verbose_name='发布时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='入库时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    # AI 分析字段
    ai_keywords = models.JSONField(default=list, blank=True, verbose_name='AI关键词')
    ai_summary = models.TextField(blank=True, default='', verbose_name='AI摘要')
    ai_summary_type = models.CharField(
        max_length=20, blank=True, default='',
        verbose_name='摘要类型(platform/cross)',
        help_text='platform=单平台趋势摘要, cross=跨平台洞察, 空=无 LLM 摘要',
    )
    ai_sentiment = models.CharField(max_length=10, blank=True, default='', verbose_name='情感倾向')
    ai_analyzed_at = models.DateTimeField(null=True, blank=True, verbose_name='AI分析时间')
    first_seen_at = models.DateTimeField(null=True, blank=True, verbose_name='首次上榜时间')
    # 语义检索（pgvector）：embedding_model 记录生成模型，换模型（如升 bge-m3 1024 维）时重嵌
    embedding = VectorField(dimensions=512, null=True, blank=True, verbose_name='语义向量')
    embedding_model = models.CharField(max_length=64, blank=True, default='', verbose_name='嵌入模型')

    class Meta:
        ordering = ['-is_pinned', '-heat_score', '-created_at']
        indexes = [
            models.Index(fields=['platform', '-heat_score']),
            HnswIndex(name='hotarticle_embedding_hnsw', fields=['embedding'],
                      m=16, ef_construction=64, opclasses=['vector_cosine_ops']),
        ]
        verbose_name = '热点文章'
        verbose_name_plural = '热点文章'

    def __str__(self):
        return self.title[:50]


class NewsItem(models.Model):
    """资讯流条目（无"热"概念的内容：RSS/新闻）。独立表，不进热榜查询。

    与 HotArticle 语义不同：无 heat 概念，`heat_score` 是"借热度"（匹配热榜标题
    的代理信号）；`ai_importance` 是 AI 精筛的重要度；`is_digest` 标记今日要闻。
    """
    title = models.CharField(max_length=300, verbose_name='标题')
    content = models.TextField(blank=True, default='', verbose_name='正文/摘要')
    source_url = models.URLField(max_length=500, unique=True, verbose_name='原文链接')
    source_name = models.CharField(max_length=100, blank=True, default='', verbose_name='来源名')
    class Category(models.TextChoices):
        OFFICIAL = 'official', '官方新闻'
        TECH = 'tech', '科技圈'
    category = models.CharField(
        max_length=10, blank=True, default='tech',
        choices=Category.choices, verbose_name='新闻分类',
    )
    heat_score = models.IntegerField(default=0, verbose_name='借热热度')
    ai_importance = models.IntegerField(default=0, verbose_name='AI重要度(1-10)')
    ai_summary = models.TextField(blank=True, default='', verbose_name='AI摘要')
    ai_reason = models.TextField(blank=True, default='', verbose_name='AI入选理由')
    cluster_key = models.CharField(max_length=64, blank=True, default='', verbose_name='聚类键')
    cluster_size = models.IntegerField(default=1, verbose_name='同事件篇数')
    is_digest = models.BooleanField(default=False, verbose_name='是否入选今日要闻')
    published_at = models.DateTimeField(null=True, blank=True, verbose_name='发布时间')
    first_seen_at = models.DateTimeField(null=True, blank=True, verbose_name='首次收录时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='入库时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    # 语义检索（pgvector）：embedding_model 记录生成模型，换模型时重嵌
    embedding = VectorField(dimensions=512, null=True, blank=True, verbose_name='语义向量')
    embedding_model = models.CharField(max_length=64, blank=True, default='', verbose_name='嵌入模型')

    class Meta:
        ordering = ['-ai_importance', '-heat_score', '-published_at']
        indexes = [
            models.Index(fields=['is_digest', '-ai_importance']),
            models.Index(fields=['-published_at']),
            models.Index(fields=['cluster_key']),
            HnswIndex(name='newsitem_embedding_hnsw', fields=['embedding'],
                      m=16, ef_construction=64, opclasses=['vector_cosine_ops']),
        ]
        verbose_name = '资讯'
        verbose_name_plural = '资讯'

    def __str__(self):
        return self.title[:50]


class Source(models.Model):
    class SourceType(models.TextChoices):
        HOTLIST_PAGE = 'hotlist_page', '热榜页'
        AGENT_REACH = 'agent_reach', 'Agent-Reach 平台'
        KEYWORD_SEARCH = 'keyword_search', '关键词检索'
        RSS = 'rss', 'RSS'

    name = models.CharField(max_length=100, verbose_name='源名称')
    slug = models.SlugField(unique=True, verbose_name='URL标识')
    source_type = models.CharField(
        max_length=20, choices=SourceType.choices, verbose_name='源类型',
    )
    platform = models.ForeignKey(
        Platform, on_delete=models.CASCADE, related_name='sources', verbose_name='展示平台',
    )
    class NewsCategory(models.TextChoices):
        OFFICIAL = 'official', '官方新闻'
        TECH = 'tech', '科技圈'
    news_category = models.CharField(
        max_length=10, blank=True, default='tech',
        choices=NewsCategory.choices,
        verbose_name='新闻分类',
        help_text='仅 news 分类平台下的源有效：official=官方权威新闻, tech=科技圈',
    )
    params = models.JSONField(default=dict, blank=True, verbose_name='参数')
    backend_chain = models.JSONField(default=list, blank=True, verbose_name='后端链优先级')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    interval_minutes = models.IntegerField(
        default=0, verbose_name='周期间隔(分钟)',
        help_text='周期任务间隔，预留字段，首版不启用（0=仅手动）',
    )
    last_collected_at = models.DateTimeField(null=True, blank=True, verbose_name='上次采集时间')
    last_result = models.JSONField(default=dict, blank=True, verbose_name='上次采集结果')

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = '数据源'
        verbose_name_plural = '数据源'

    def __str__(self):
        return self.name


class HeatSnapshot(models.Model):
    article = models.ForeignKey(
        HotArticle, on_delete=models.CASCADE, related_name='heat_snapshots',
        verbose_name='热点文章',
    )
    heat = models.IntegerField(default=0, verbose_name='热度值')
    captured_at = models.DateTimeField(verbose_name='采样时间')

    class Meta:
        ordering = ['captured_at']
        constraints = [
            models.UniqueConstraint(
                fields=['article', 'captured_at'], name='uniq_article_captured_at',
            ),
        ]
        verbose_name = '热度快照'
        verbose_name_plural = '热度快照'

    def __str__(self):
        return f'{self.article_id}@{self.captured_at}'


class AiConversation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ai_conversations', verbose_name='用户')
    title = models.CharField(max_length=100, default='新对话', verbose_name='标题')
    model = models.CharField(max_length=20, default='fast', verbose_name='模型档位')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'AI会话'
        verbose_name_plural = 'AI会话'

    def __str__(self):
        return self.title


class AiMessage(models.Model):
    conversation = models.ForeignKey(AiConversation, on_delete=models.CASCADE, related_name='messages')
    role = models.CharField(max_length=20)  # user/assistant/tool/system
    content = models.TextField(blank=True, default='')
    model = models.CharField(max_length=30, blank=True, default='')
    tool_calls = models.JSONField(default=list, blank=True)
    tool_results = models.JSONField(default=dict, blank=True)
    extra = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'AI消息'
        verbose_name_plural = 'AI消息'


class AiToolRun(models.Model):
    conversation = models.ForeignKey(AiConversation, on_delete=models.CASCADE, related_name='tool_runs')
    message = models.ForeignKey(AiMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name='tool_runs')
    tool_name = models.CharField(max_length=100)
    arguments = models.JSONField(default=dict, blank=True)
    result = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, default='running')  # running/success/error
    latency_ms = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'AI工具运行'
        verbose_name_plural = 'AI工具运行'


class AiUsage(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='ai_usage')
    conversation = models.ForeignKey(AiConversation, on_delete=models.CASCADE, null=True, blank=True, related_name='usage')
    message = models.ForeignKey(AiMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name='usage')
    model = models.CharField(max_length=30)
    input_tokens = models.IntegerField(default=0)
    output_tokens = models.IntegerField(default=0)
    total_tokens = models.IntegerField(default=0)
    cache_read_tokens = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'AI用量'
        verbose_name_plural = 'AI用量'


class AiApproval(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', '待确认'
        APPROVED = 'approved', '已批准'
        REJECTED = 'rejected', '已拒绝'

    conversation = models.ForeignKey(AiConversation, on_delete=models.CASCADE, related_name='approvals')
    tool_name = models.CharField(max_length=100)
    arguments = models.JSONField(default=dict, blank=True)
    description = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    resolution_note = models.TextField(blank=True, default='')
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']
        verbose_name = 'AI审批'
        verbose_name_plural = 'AI审批'


class TrendAnalysis(models.Model):
    """AI 分析快照（单行最新）。手动「AI 分析」生成的四块内容（趋势解读/关键词/情感/上升话题）。

    与 HotArticle.ai_* 字段解耦：分析结果整体快照持久化，前端 GET 直接展示；
    新鲜度窗口内不重算（settings.AI_ANALYSIS_FRESH_MINUTES）。
    """
    generated_at = models.DateTimeField(db_index=True, verbose_name='生成时间')
    payload = models.JSONField(default=dict, verbose_name='分析快照')

    class Meta:
        ordering = ['-generated_at']
        verbose_name = 'AI 分析快照'
        verbose_name_plural = 'AI 分析快照'

    def __str__(self):
        return f'TrendAnalysis@{self.generated_at}'


class PushRecord(models.Model):
    """飞书推送记录（一次推送一条，含发送结果与内容预览）。"""

    class ReportType(models.TextChoices):
        REPORT = 'report', '热点速报'
        DIGEST = 'digest', '每日要闻'

    class TargetType(models.TextChoices):
        USER = 'user', '用户'
        CHAT = 'chat', '群聊'

    class Status(models.TextChoices):
        SUCCESS = 'success', '成功'
        FAILED = 'failed', '失败'

    report_type = models.CharField(max_length=10, choices=ReportType.choices, verbose_name='推送类型')
    channel = models.CharField(max_length=10, default='card', verbose_name='渠道')  # card/markdown
    recipient_type = models.CharField(max_length=10, choices=TargetType.choices, default=TargetType.USER, verbose_name='接收人类型')
    recipient = models.CharField(max_length=128, default='', verbose_name='接收人')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.FAILED, verbose_name='状态')
    error_message = models.TextField(blank=True, default='', verbose_name='错误信息')
    message_id = models.CharField(max_length=128, blank=True, default='', verbose_name='飞书消息ID')
    content_preview = models.TextField(blank=True, default='', verbose_name='内容预览')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name='推送时间')

    class Meta:
        ordering = ['-created_at']
        verbose_name = '飞书推送记录'
        verbose_name_plural = '飞书推送记录'

    def __str__(self):
        return f'PushRecord@{self.report_type}:{self.status}'
