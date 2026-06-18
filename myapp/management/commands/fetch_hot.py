import re
import subprocess
import sys
from pathlib import Path

from django.core.management.base import BaseCommand
from django.utils import timezone
from myapp.models import Platform, HotArticle


# 每个平台的官方搜索策略（全部使用 AnySearch 垂直搜索）
PLATFORM_SEARCH_CONFIG = {
    'douyin': {
        'query': '抖音热榜',
        'domain': 'social_media',
        'sub_domain': 'social_media.social_media',
        'params': {'keyword': '抖音热榜 今日热搜'},
    },
    'toutiao': {
        'query': '今日头条热点新闻',
        'domain': 'general',
        'sub_domain': 'general.general',
    },
    'weibo': {
        'query': '微博热搜',
        'domain': 'social_media',
        'sub_domain': 'social_media.social_media',
        'params': {'type': 'weibo_hot'},
    },
    'xiaohongshu': {
        'query': '小红书热门',
        'domain': 'social_media',
        'sub_domain': 'social_media.social_media',
        'params': {'keyword': '小红书 今日热门 热搜'},
    },
    'cctv': {
        'query': '央视新闻今日要闻',
        'domain': 'general',
        'sub_domain': 'general.general',
    },
    'youtube': {
        'query': 'YouTube trending today',
        'domain': 'general',
        'sub_domain': 'general.general',
    },
}


class Command(BaseCommand):
    help = '通过 AnySearch API（官方渠道）拉取各平台热点数据'

    def add_arguments(self, parser):
        parser.add_argument('--platform', type=str, default=None,
                           help='指定平台 slug（不指定则拉取全部）')

    def handle(self, *args, **options):
        target = options['platform']
        if target:
            platforms = Platform.objects.filter(slug=target, is_active=True)
        else:
            platforms = Platform.objects.filter(is_active=True)

        if not platforms.exists():
            self.stdout.write('没有可用的平台')
            return

        total_created = 0
        total_updated = 0

        for p in platforms:
            cfg = PLATFORM_SEARCH_CONFIG.get(p.slug)
            if not cfg:
                self.stdout.write(f'  [{p.name}] 无搜索配置，跳过')
                continue

            self.stdout.write(f'正在拉取 [{p.name}] 官方热点...')
            try:
                created, updated = self._fetch(p, cfg)
                total_created += created
                total_updated += updated
                self.stdout.write(f'  [{p.name}] 新增 {created} 条，更新 {updated} 条')
            except Exception as e:
                self.stdout.write(f'  [{p.name}] 失败: {e}')

        self.stdout.write(
            self.style.SUCCESS(f'完成! 共新增 {total_created} 条，更新 {total_updated} 条')
        )

    # ---------- helpers ----------

    def _cli(self):
        return str(Path.home() / '.claude' / 'skills' / 'anysearch' / 'scripts' / 'anysearch_cli.py')

    def _fetch(self, platform, cfg):
        cmd = [sys.executable, self._cli(), 'search', cfg['query'], '--max_results', '8']

        if cfg.get('domain'):
            cmd += ['--domain', cfg['domain']]
        if cfg.get('sub_domain'):
            cmd += ['--sub_domain', cfg['sub_domain']]
        if cfg.get('params'):
            # build key=value,... string for --sdp
            sdp = ','.join(f'{k}={v}' for k, v in cfg['params'].items())
            cmd += ['--sdp', sdp]

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=60,
                encoding='utf-8', errors='replace',
            )
        except FileNotFoundError:
            raise Exception('AnySearch CLI 未找到')
        except subprocess.TimeoutExpired:
            raise Exception('调用超时')

        if result.returncode != 0:
            raise Exception(f'CLI 错误: {result.stderr[:200]}')

        items = self._parse(result.stdout)
        if not items:
            raise Exception('未解析到结果')

        return self._save(items, platform)

    def _parse(self, text):
        """解析 AnySearch Markdown 输出"""
        items = []
        blocks = re.split(r'\n###\s+\d+\.\s*', text)

        for block in blocks:
            if not block.strip() or block.strip().startswith('##'):
                continue

            lines = block.strip().split('\n')
            title = lines[0].strip() if lines else ''

            url = ''
            snippet_parts = []

            for line in lines[1:]:
                s = line.strip()
                m = re.match(r'-\s*\*\*URL\*\*\s*:\s*(.+)', s, re.IGNORECASE)
                if m:
                    url = m.group(1).strip()
                    continue
                if s.startswith('!['):
                    continue
                if s.startswith('-'):
                    snippet_parts.append(s.lstrip('-').strip())

            if title and url:
                items.append({
                    'title': title[:200],
                    'url': url,
                    'snippet': '；'.join(snippet_parts),
                })

        return items

    def _save(self, items, platform):
        created = updated = 0
        now = timezone.now()

        for item in items:
            article, is_new = HotArticle.objects.update_or_create(
                source_url=item['url'],
                defaults={
                    'title': item['title'],
                    'summary': item['snippet'] or '',
                    'platform': platform,
                    'heat_score': self._extract_heat(item.get('snippet', '')),
                    'published_at': now,
                },
            )
            if is_new:
                created += 1
            else:
                updated += 1

        return created, updated

    def _extract_heat(self, text):
        m = re.search(r'([\d,]+\.?\d*)\s*万', text)
        if m:
            try:
                return int(float(m.group(1).replace(',', '')) * 10000)
            except ValueError:
                pass
        m = re.search(r'([\d,]+)\s*热度', text)
        if m:
            try:
                return int(m.group(1).replace(',', ''))
            except ValueError:
                pass
        return 0
