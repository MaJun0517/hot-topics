"""AI 图表工具测试"""
from django.test import TestCase
from myapp.services.ai_agent.chart import validate_echarts_option, generate_chart


class ValidateEchartsOptionTest(TestCase):
    def test_valid_line(self):
        ok = validate_echarts_option({'series': [{'type': 'line', 'data': [1, 2, 3]}]})
        self.assertTrue(ok)

    def test_reject_function_field(self):
        self.assertFalse(validate_echarts_option({'series': [{'type': 'line', 'formatter': 'function(){}'}]}))

    def test_reject_unknown_series_type(self):
        self.assertFalse(validate_echarts_option({'series': [{'type': 'treemap'}]}))

    def test_accept_tooltip_config(self):
        ok = validate_echarts_option({'tooltip': {'trigger': 'axis'},
                                      'series': [{'type': 'line', 'data': [1, 2, 3]}]})
        self.assertTrue(ok)


class GenerateChartTest(TestCase):
    def test_returns_chart_shape(self):
        with self.assertLogs('myapp.services.ai_agent.chart', level='WARNING'):  # 无 LLM 时兜底
            result = generate_chart('近30天趋势')
        self.assertIn('_chart', result)
        self.assertIn('option', result['_chart'])
