"""AI 成本估算测试（含 DeepSeek 高峰/空闲时段价）"""
from datetime import datetime
import zoneinfo

from django.test import TestCase, override_settings
from myapp.services.ai_agent.cost import estimate_cost

BJ = zoneinfo.ZoneInfo('Asia/Shanghai')


@override_settings(AI_MODEL_COST_JSON={'deepseek-v4-flash': {'input_per_m': 1.5, 'output_per_m': 4.5, 'cache_read_per_m': 0.05}})
class EstimateCostTest(TestCase):
    def test_known_model_off_peak(self):
        # 空闲时段（周日 20:00）：1M input * 1.5 + 0.5M output * 4.5 = 1.5 + 2.25 = 3.75
        off_peak = datetime(2026, 8, 23, 20, 0, tzinfo=BJ)
        self.assertAlmostEqual(estimate_cost('deepseek-v4-flash', 1_000_000, 500_000, 0, when=off_peak), 3.75, places=2)

    def test_peak_hour_doubles(self):
        # 高峰时段（周五 10:00）：3.75 * 2 = 7.5
        peak = datetime(2026, 8, 28, 10, 0, tzinfo=BJ)
        self.assertAlmostEqual(estimate_cost('deepseek-v4-flash', 1_000_000, 500_000, 0, when=peak), 7.5, places=2)

    def test_unknown_model_fallback(self):
        off_peak = datetime(2026, 8, 23, 20, 0, tzinfo=BJ)
        self.assertGreater(estimate_cost('unknown-model', 100_000, 100_000, 0, when=off_peak), 0)
