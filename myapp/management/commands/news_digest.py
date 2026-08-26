"""重跑新闻要闻精筛（不重采）— 薄包装。

用现有 NewsItem（近新鲜度窗口）重建聚类 + AI 精筛 + 重标 digest，便于调优阈值
而不重新抓取。可选 `--push` 把要闻推送到飞书。
"""
from django.core.management.base import BaseCommand

from myapp.services import news


class Command(BaseCommand):
    help = '用现有新闻重建每日要闻（不重采）；--push 推飞书'

    def add_arguments(self, parser):
        parser.add_argument(
            '--push', action='store_true', default=False,
            help='同时推送到飞书',
        )

    def handle(self, *args, **options):
        result = news.run_news_digest()

        self.stdout.write(
            f'候选: {result["count"]} | 聚类: {result["clusters"]} | '
            f'新增: {result["created"]} | 更新: {result["updated"]} | '
            f'入选今日要闻: {result["digest"]}'
        )
        if options['push']:
            from myapp.services.feishu import push_news_digest
            self.stdout.write(push_news_digest())
        self.stdout.write(self.style.SUCCESS('完成!'))
