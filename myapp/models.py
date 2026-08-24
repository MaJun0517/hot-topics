from django.db import models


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
    source_url = models.URLField(verbose_name='原文链接')
    platform = models.ForeignKey(
        Platform, on_delete=models.CASCADE,
        related_name='articles', verbose_name='所属平台'
    )
    heat_score = models.IntegerField(default=0, verbose_name='热度值')
    hot_level = models.IntegerField(default=0, blank=True, verbose_name='热度等级(0普通/3热/5爆)')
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

    class Meta:
        ordering = ['-heat_score', '-created_at']
        indexes = [
            models.Index(fields=['platform', '-heat_score']),
        ]
        verbose_name = '热点文章'
        verbose_name_plural = '热点文章'

    def __str__(self):
        return self.title[:50]
