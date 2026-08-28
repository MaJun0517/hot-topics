"""AI 分析模块测试：服务 payload / 文章级回写 / LLM 兜底 / 快照 / 新鲜度 / API 端点 / refresh 回归。"""
import json
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, Client, override_settings
from django.utils import timezone

from myapp.models import Platform, HotArticle, TrendAnalysis
from myapp.services import analysis, ingest


class AnalysisServiceTest(TestCase):
    def setUp(self):
        self.p = Platform.objects.create(name='测试平台', slug='t', color='#111', icon='1')
        for i in range(3):
            HotArticle.objects.create(
                title=f'热点标题{i}', summary='测试内容', source_url=f'https://x.com/{i}',
                platform=self.p, heat_score=1000 - i, published_at=timezone.now(),
            )

    def test_payload_shape_and_serializable(self):
        insight = {'hot': {'points': [{'label': '共同焦点', 'text': '整合'}],
                           'per_platform': {'t': '平台总结'}},
                   'news': '新闻', 'llm': False}
        with patch('myapp.services.analysis._generate_trend_insight', return_value=insight):
            p = analysis.run_analysis(dry_run=True)
        self.assertEqual(p['analyzed_count'], 3)
        self.assertEqual(p['trend_insight']['hot']['points'][0]['text'], '整合')
        self.assertEqual(p['trend_insight']['news'], '新闻')
        self.assertIn('keywords', p)
        self.assertIn('sentiment', p)
        self.assertIn('rising_topics', p)
        for k in ('positive', 'neutral', 'negative'):
            self.assertIn(k, p['sentiment'])
        json.dumps(p)  # 可序列化

    def test_writes_per_article_fields(self):
        with patch('myapp.services.analysis._generate_trend_insight',
                   return_value={'text': 'x', 'llm': False}):
            analysis.run_analysis(dry_run=False)
        a = HotArticle.objects.get(heat_score=1000)
        self.assertTrue(a.ai_keywords)
        self.assertIn(a.ai_sentiment, ('positive', 'neutral', 'negative'))
        self.assertIsNotNone(a.ai_analyzed_at)

    def test_llm_failure_falls_back(self):
        hot = {'t': [{'title': '标题', 'heat': 100}]}
        with patch('myapp.services.analysis.invoke_sync', side_effect=RuntimeError('boom')):
            insight = analysis._generate_trend_insight(hot, [])
        self.assertFalse(insight['llm'])
        self.assertTrue(insight['hot']['points'])
        self.assertEqual(insight['hot']['points'][0]['label'], '共同焦点')
        self.assertTrue(insight['hot']['per_platform']['t'])

    def test_trend_insight_empty_rows(self):
        insight = analysis._generate_trend_insight({}, [])
        self.assertFalse(insight['llm'])
        self.assertIn('暂无', insight['hot']['points'][0]['text'])

    def test_keyword_cloud_filters_digits_and_entities(self):
        rows = [{'title': '英伟达营收翻倍 265人失联', 'summary': 's'}]
        names = [k['name'] for k in analysis._build_keyword_cloud(rows, topk=10)]
        self.assertNotIn('265', names)
        self.assertIn('英伟达', names)

    def test_parse_insight_json(self):
        raw = ('```json\n{"hot":{"points":[{"label":"共同焦点","text":"b"}],'
               '"per_platform":{"微博":"a"}},"news":"c"}\n```')
        parsed = analysis._parse_insight_json(raw)
        self.assertEqual(parsed['hot']['per_platform']['微博'], 'a')
        self.assertEqual(parsed['hot']['points'][0]['text'], 'b')
        self.assertEqual(parsed['news'], 'c')
        self.assertEqual(analysis._parse_insight_json('不是JSON'), {})

    def test_parse_insight_json_legacy_overview(self):
        raw = '{"hot":{"overview":"旧整合"},"news":"c"}'
        parsed = analysis._parse_insight_json(raw)
        self.assertEqual(parsed['hot']['points'][0]['text'], '旧整合')

    def test_insight_text_flattens(self):
        insight = {'hot': {'points': [{'label': '共同焦点', 'text': 'b'}],
                           'per_platform': {'微博': 'a'}},
                   'news': 'c', 'llm': True}
        text = analysis.insight_text(insight)
        self.assertIn('共同焦点：b', text)
        self.assertIn('微博：a', text)
        self.assertIn('c', text)
        self.assertIn('【热点】', text)
        self.assertIn('【新闻】', text)

    def test_save_snapshot_keeps_latest(self):
        analysis.save_snapshot({'generated_at': '2026-08-27T10:00:00+00:00', 'analyzed_count': 1})
        analysis.save_snapshot({'generated_at': '2026-08-27T11:00:00+00:00', 'analyzed_count': 2})
        self.assertEqual(TrendAnalysis.objects.count(), 1)
        self.assertEqual(TrendAnalysis.objects.first().payload['analyzed_count'], 2)


class AiAnalysisApiTest(TestCase):
    def setUp(self):
        self.c = Client(HTTP_HOST='localhost:8000')

    @override_settings(AI_ANALYSIS_FRESH_MINUTES=60)
    def test_get_no_snapshot(self):
        r = self.c.get('/api/ai-analysis/')
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertFalse(d['exists'])
        self.assertTrue(d['stale'])
        self.assertIsNone(d['data'])

    @override_settings(AI_ANALYSIS_FRESH_MINUTES=60)
    def test_run_creates_snapshot(self):
        payload = {'generated_at': timezone.now().isoformat(), 'analyzed_count': 3}
        with patch('myapp.services.analysis.run_analysis', return_value=payload):
            r = self.c.post('/api/ai-analysis/run/')
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertTrue(d['is_fresh'])
        self.assertEqual(d['data']['analyzed_count'], 3)
        self.assertEqual(TrendAnalysis.objects.count(), 1)

    @override_settings(AI_ANALYSIS_FRESH_MINUTES=60)
    def test_fresh_and_stale(self):
        TrendAnalysis.objects.create(generated_at=timezone.now(), payload={})
        d = self.c.get('/api/ai-analysis/').json()
        self.assertTrue(d['is_fresh'])
        self.assertFalse(d['stale'])

        TrendAnalysis.objects.all().delete()
        TrendAnalysis.objects.create(
            generated_at=timezone.now() - timedelta(hours=2), payload={})
        d = self.c.get('/api/ai-analysis/').json()
        self.assertFalse(d['is_fresh'])
        self.assertTrue(d['stale'])


class RefreshDataRegressionTest(TestCase):
    """回归：refresh 链路返回 {fetch, news, analysis}，视图不再读 feishu/analyze 旧键。"""

    def setUp(self):
        self.c = Client(HTTP_HOST='localhost:8000')

    def test_refresh_no_keyerror(self):
        with patch('myapp.services.ingest.run_refresh',
                   return_value={'fetch': {'created': 1}, 'news': {'created': 2},
                                 'analysis': {'success': True, 'analyzed_count': 3}}):
            r = self.c.post('/api/refresh/')
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertTrue(d['success'])
        self.assertEqual(d['fetch']['created'], 1)
        self.assertEqual(d['news']['created'], 2)
        self.assertEqual(d['analysis']['analyzed_count'], 3)

    def test_refresh_triggers_analysis(self):
        """采集链路自动跟跑 AI 分析并落快照（同链路触发）。"""
        payload = {'generated_at': timezone.now().isoformat(), 'analyzed_count': 3}
        with (
            patch('myapp.services.ingest.fetch_all', return_value={'created': 1}),
            patch('myapp.services.news.run_news_funnel', return_value={'created': 2}),
            patch('myapp.services.analysis.run_analysis', return_value=payload) as ra,
            patch('myapp.services.analysis.save_snapshot') as ss,
        ):
            result = ingest.run_refresh()
        ra.assert_called_once()
        ss.assert_called_once_with(payload)
        self.assertEqual(result['analysis']['success'], True)
        self.assertEqual(result['analysis']['analyzed_count'], 3)

    def test_refresh_analysis_failure_does_not_block(self):
        """AI 分析异常不应阻断采集（best-effort）。"""
        with (
            patch('myapp.services.ingest.fetch_all', return_value={'created': 1}),
            patch('myapp.services.news.run_news_funnel', return_value={'created': 2}),
            patch('myapp.services.analysis.run_analysis',
                  side_effect=RuntimeError('llm down')),
        ):
            result = ingest.run_refresh()
        self.assertEqual(result['fetch']['created'], 1)
        self.assertEqual(result['news']['created'], 2)
        self.assertEqual(result['analysis'], {'success': False, 'error': 'llm down'})

    def test_refresh_embedding_hook_degrades_when_unavailable(self):
        """语义向量增量嵌入 best-effort：模型不可用时不阻塞、不报错，embeddings 键为 None。"""
        with (
            patch('myapp.services.ingest.fetch_all', return_value={'created': 1}),
            patch('myapp.services.news.run_news_funnel', return_value={'created': 2}),
            patch('myapp.services.analysis.run_analysis', return_value={}),
            patch('myapp.services.embeddings.model_available', return_value=False),
        ):
            result = ingest.run_refresh()
        self.assertEqual(result['embeddings'], None)
        self.assertEqual(result['fetch']['created'], 1)
        self.assertEqual(result['news']['created'], 2)
