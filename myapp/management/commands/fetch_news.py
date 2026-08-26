"""新闻采集漏斗 — 薄包装。

采集逻辑在 `myapp.services.news`（采集→硬过滤→去重→借热度→聚类→AI精筛→入库），
本命令仅作 CLI 入口，统计各阶段削减量以便调参。
"""
from django.core.management.base import BaseCommand

from myapp.services import news


class Command(BaseCommand):
    help = '跑新闻采集漏斗：采集 news 源 → 硬过滤 → 去重 → 借热度 → 聚类 → AI 精筛 → 入库'

    def handle(self, *args, **options):
        result = news.run_news_funnel()

        self.stdout.write(
            f'采集: {result["collected"]} | 过滤后: {result["after_filter"]} | '
            f'去重后: {result["after_dedup"]} | 聚类: {result["clusters"]}'
        )
        self.stdout.write(
            f'入库新增: {result["created"]} | 更新: {result["updated"]} | '
            f'入选今日要闻: {result["digest"]}'
        )
        self.stdout.write(self.style.SUCCESS('完成!'))
