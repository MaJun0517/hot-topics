from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from myapp.models import Platform, HotArticle, HeatSnapshot


class CleanupHotCommandTests(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='P', slug='p', category='hot',
                                         color='#000', icon='P', display_type='ranked',
                                         sort_order=1, is_active=True)
        now = timezone.now()
        self.old = HotArticle.objects.create(
            title='旧热点', summary='s', source_url='http://a.example/old',
            platform=self.p, heat_score=1, published_at=now - timedelta(days=10))
        # updated_at 是 auto_now 字段，create 会被覆盖，需用 update() 回写旧时间
        HotArticle.objects.filter(pk=self.old.pk).update(updated_at=now - timedelta(days=10))
        self.fresh = HotArticle.objects.create(
            title='新热点', summary='s', source_url='http://a.example/new',
            platform=self.p, heat_score=100, published_at=now)
        # 旧文章关联一条热度快照，验证级联删除
        HeatSnapshot.objects.create(article=self.old, heat=1, captured_at=now - timedelta(days=10))

    def test_cleanup_deletes_old_keeps_fresh(self):
        call_command('cleanup_hot', days=7)
        self.assertFalse(HotArticle.objects.filter(pk=self.old.pk).exists())
        self.assertTrue(HotArticle.objects.filter(pk=self.fresh.pk).exists())

    def test_heat_snapshot_cascades(self):
        call_command('cleanup_hot', days=7)
        self.assertFalse(HeatSnapshot.objects.filter(article_id=self.old.pk).exists())

    def test_dry_run_does_not_delete(self):
        call_command('cleanup_hot', days=7, dry_run=True)
        self.assertTrue(HotArticle.objects.filter(pk=self.old.pk).exists())
        self.assertTrue(HotArticle.objects.filter(pk=self.fresh.pk).exists())
