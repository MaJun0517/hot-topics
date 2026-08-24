"""源驱动采集编排测试"""
from unittest.mock import patch
from django.test import TestCase
from myapp.models import Platform, Source
from myapp.services import ingest
from myapp.services.collectors.base import CollectedItem


class FetchSourcesTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='微博', slug='weibo', color='#111', icon='1')

    def test_fetch_all_runs_sources(self):
        Source.objects.create(
            name='微博热搜', slug='weibo-hot', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, backend_chain=['_probe'],
        )
        with patch('myapp.services.ingest._collect_source',
                   return_value=[CollectedItem(title='话题', url='https://x.com/1', heat_score=100)]) as m:
            result = ingest.fetch_all()
        self.assertEqual(result['created'], 1)
        m.assert_called_once()
        self.assertEqual(Source.objects.get(slug='weibo-hot').last_collected_at is not None, True)

    def test_failed_source_isolated(self):
        Source.objects.create(
            name='坏源', slug='bad', source_type=Source.SourceType.HOTLIST_PAGE,
            platform=self.p, backend_chain=['_probe'],
        )
        with patch('myapp.services.ingest._collect_source', side_effect=RuntimeError('down')):
            result = ingest.fetch_all()
        self.assertIn('bad', result['failed'])
        self.assertEqual(result['created'], 0)
