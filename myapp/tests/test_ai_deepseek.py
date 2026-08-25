from django.test import TestCase
from myapp.services.ai_agent.deepseek import normalize_model_name


class NormalizeModelNameTest(TestCase):
    def test_alias(self):
        self.assertEqual(normalize_model_name('deepseek-chat'), 'deepseek-v4-flash')
        self.assertEqual(normalize_model_name('deepseek-reasoner'), 'deepseek-v4-pro')
        self.assertEqual(normalize_model_name('deepseek-v4-flash'), 'deepseek-v4-flash')
