"""AI 成本估算测试"""
from django.test import TestCase, override_settings
from myapp.services.ai_agent.cost import estimate_cost


@override_settings(AI_MODEL_COST_JSON={'deepseek-v4-flash': {'input_per_m': 1.5, 'output_per_m': 4.5, 'cache_read_per_m': 0.05}})
class EstimateCostTest(TestCase):
    def test_known_model(self):
        # 1M input * 1.5 + 0.5M output * 4.5 = 1.5 + 2.25 = 3.75
        self.assertAlmostEqual(estimate_cost('deepseek-v4-flash', 1_000_000, 500_000, 0), 3.75, places=2)

    def test_unknown_model_fallback(self):
        self.assertGreater(estimate_cost('unknown-model', 100_000, 100_000, 0), 0)
