"""AI 报告导出测试"""
from django.test import TestCase
from myapp.services.ai_agent.report import build_workbook


class BuildWorkbookTest(TestCase):
    def test_returns_xlsx(self):
        data = build_workbook([])
        self.assertGreater(data.getvalue()[:2], b'')
        self.assertTrue(data.getvalue().startswith(b'PK'))  # xlsx zip magic
