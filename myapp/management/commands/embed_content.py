"""向量嵌入回填命令 — 为缺少 embedding 的 HotArticle/NewsItem 生成语义向量（pgvector）。

用法：
  manage.py embed_content [--limit N] [--batch-size N] [--reembed] [--dry-run]
"""
from django.core.management.base import BaseCommand

from myapp.services import embeddings


class Command(BaseCommand):
    help = '为热点/资讯生成语义向量（pgvector），回填或增量'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=0,
                            help='最多嵌入条数（0=不限，默认）')
        parser.add_argument('--batch-size', type=int, default=None,
                            help='批量大小（默认取 settings.EMBED_BATCH_SIZE）')
        parser.add_argument('--reembed', action='store_true',
                            help='强制重算：忽略 embedding_model 匹配重新嵌入')
        parser.add_argument('--dry-run', action='store_true',
                            help='只统计待嵌入/待重嵌条数，不写库')

    def handle(self, *args, **options):
        from myapp.models import HotArticle, NewsItem

        limit = int(options.get('limit') or 0)
        reembed = options.get('reembed', False)
        dry = options.get('dry_run', False)

        if not embeddings.model_available():
            self.stdout.write(self.style.ERROR(
                '语义检索未启用：sentence-transformers 未安装或 EMBEDDINGS_ENABLED=False'))
            return

        slug = embeddings.model_slug()

        def pending_qs(model_cls):
            qs = model_cls.objects.all()
            if reembed:
                return qs.exclude(embedding_model=slug)
            return qs.filter(embedding__isnull=True)

        if dry:
            for model_cls, label in ((HotArticle, '热点'), (NewsItem, '资讯')):
                count = pending_qs(model_cls).count()
                self.stdout.write(f'{label}: {count} 条待嵌入'
                                  + (f'（limit {limit}）' if limit else ''))
            return

        result = embeddings.embed_missing(cap=limit, reembed=reembed, batch_size=options.get('batch_size'))
        if 'error' in result:
            self.stdout.write(self.style.ERROR(result['error']))
            return
        self.stdout.write(self.style.SUCCESS(f'已嵌入 {result["embedded"]} 条'))
