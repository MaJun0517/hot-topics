"""
从各平台官方数据源拉取热点数据。

数据源策略（按准确性排序）：
  1. 官方 JSON API      — 抖音、微博、头条
  2. 官网页面抓取        — 小红书、央视新闻
  3. AnySearch 搜索回退  — YouTube（国内受限）

性能：所有平台并发拉取，总耗时 ≈ 最慢单个平台（约 3-5 秒）
"""
from __future__ import annotations

import re
import json
from typing import Any

import httpx
from lxml import html
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.utils import timezone

from django.core.management.base import BaseCommand
from myapp.models import Platform, HotArticle


# ---- HTTP 客户端 ----

SESSION = httpx.Client(
    headers={
        'User-Agent': (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/120.0.0.0 Safari/537.36'
        ),
    },
    timeout=20,
    follow_redirects=True,
)

# ---- 各平台抓取器 ----
# 每个函数返回 list[dict]: {title, url, heat_score, summary}


def _douyin() -> list[dict[str, Any]]:
    """抖音热榜 — 官方 JSON API"""
    r = SESSION.get(
        'https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/',
        headers={'Referer': 'https://www.douyin.com/'},
    )
    data = r.json()
    results = []
    for i, w in enumerate((data.get('word_list') or [])[:10]):
        word = w.get('word', '')
        label = w.get('label', 0)
        # label: 0=普通, 3=热, 5=爆 (或其他值)
        hot_label = {0: '', 3: '🔥', 5: '💥'}.get(label, '')
        position = w.get('position') or (i + 1)
        results.append({
            'title': word,
            'url': w.get('share_url') or f'https://www.douyin.com/search/{word}',
            'heat_score': int(w.get('hot_value', 0)),
            'summary': f'抖音热榜第{position}位 {hot_label}',
        })
    return results


def _weibo() -> list[dict[str, Any]]:
    """微博热搜 — 官方 JSON API"""
    r = SESSION.get(
        'https://weibo.com/ajax/side/hotSearch',
        headers={'Referer': 'https://weibo.com/', 'Accept': 'application/json'},
    )
    data = r.json()
    results = []
    for i, item in enumerate((data.get('data', {}).get('realtime') or [])[:10]):
        word = item.get('word', '')
        scheme = item.get('word_scheme', '')
        # word_scheme 经常是 #话题# 格式，不是 URL，需校验
        url = scheme if scheme.startswith('http') else f'https://s.weibo.com/weibo?q={word}'
        rank = i + 1
        note = item.get('note', '') or item.get('category', '')
        results.append({
            'title': word,
            'url': url,
            'heat_score': int(item.get('num', 0)),
            'summary': note or f'微博热搜第{rank}位',
        })
    return results


def _toutiao() -> list[dict[str, Any]]:
    """头条热榜 — 官方 JSON API"""
    r = SESSION.get(
        'https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc',
    )
    data = r.json()
    results = []
    for item in (data.get('data') or [])[:10]:
        cluster_id = item.get('ClusterId', '')
        url = f'https://www.toutiao.com/trending/{cluster_id}/' if cluster_id else ''
        results.append({
            'title': item.get('Title', ''),
            'url': url or item.get('Url', ''),
            'heat_score': int(item.get('HotValue', 0)),
            'summary': f'头条热搜 · {item.get("Label", "")}',
        })
    return results


def _xiaohongshu() -> list[dict[str, Any]]:
    """小红书热门 — 官网探索页抓取 __INITIAL_STATE__"""
    r = SESSION.get('https://www.xiaohongshu.com/explore')
    # 提取 __INITIAL_STATE__ JSON
    m = re.search(
        r'window\.__INITIAL_STATE__\s*=\s*({.*?})</script>',
        r.text, re.DOTALL,
    )
    if not m:
        return []

    raw = re.sub(r'(?<!\w)undefined(?!\w)', 'null', m.group(1))
    try:
        state = json.loads(raw)
    except json.JSONDecodeError:
        return []

    feeds = state.get('feed', {}).get('feeds', [])
    results = []
    for note in feeds[:10]:
        card = note.get('noteCard', {})
        user = card.get('user', {})
        interact = card.get('interactInfo', {})
        cover = card.get('cover', {})

        title = card.get('displayTitle', '')
        url = f'https://www.xiaohongshu.com/explore/{note.get("id","")}'
        liked = _parse_liked_count(interact.get('likedCount', 0))
        summary = f'@{user.get("nickName","")} · {liked}赞'

        results.append({
            'title': title,
            'url': url,
            'heat_score': liked,
            'summary': summary,
        })
    return results


def _cctv() -> list[dict[str, Any]]:
    """央视新闻 — 官网 HTML 抓取"""
    r = SESSION.get('https://news.cctv.com/')
    tree = html.fromstring(r.text)

    results = []
    seen = set()

    # 从 HTML 中提取所有带 href 的 <a>，优先匹配文章链接
    for a in tree.xpath('//a[@href]'):
        title = (a.text_content() or '').strip()
        href = (a.get('href') or '').strip()
        if not title or not href or len(title) < 8:
            continue
        if title in seen:
            continue

        # 过滤非新闻链接
        skip_patterns = ['javascript:', 'mailto:', '#', 'download', 'app', '客户端']
        if any(p in href.lower() for p in skip_patterns):
            continue

        seen.add(title)

        # 补全相对路径
        if href.startswith('//'):
            href = 'https:' + href
        elif href.startswith('/'):
            href = 'https://news.cctv.com' + href
        elif not href.startswith('http'):
            continue

        results.append({
            'title': title,
            'url': href,
            'heat_score': 0,
            'summary': '央视新闻',
        })

        if len(results) >= 10:
            break
    return results


def _youtube() -> list[dict[str, Any]]:
    """YouTube Trending — AnySearch 回退（国内网络受限）"""
    return _anysearch_fallback(
        query='YouTube trending today',
        domain='general',
        sub_domain='general.general',
    )


# ---- AnySearch 回退（保留作为兜底方案）----

def _anysearch_fallback(query, domain='general', sub_domain='general.general', params=None):
    """调用 AnySearch CLI 搜索"""
    import subprocess
    import sys
    from pathlib import Path

    cli = str(Path.home() / '.claude' / 'skills' / 'anysearch' / 'scripts' / 'anysearch_cli.py')
    cmd = [sys.executable, cli, 'search', query, '--max_results', '8',
           '--domain', domain, '--sub_domain', sub_domain]
    if params:
        cmd += ['--sdp', ','.join(f'{k}={v}' for k, v in params.items())]

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60,
            encoding='utf-8', errors='replace',
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []

    if result.returncode != 0:
        return []

    return _parse_anysearch_output(result.stdout)


def _parse_anysearch_output(text: str) -> list[dict[str, Any]]:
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
                'heat_score': _extract_heat_num('；'.join(snippet_parts)),
                'summary': '；'.join(snippet_parts),
            })
    return items


def _parse_liked_count(val: Any) -> int:
    """解析小红书 likedCount（可能是 '4万' 或 12345）"""
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str):
        m = re.match(r'([\d.]+)\s*万', val)
        if m:
            return int(float(m.group(1)) * 10000)
        try:
            return int(val)
        except ValueError:
            pass
    return 0


def _extract_heat_num(text: str) -> int:
    """从文本中提取热度数值"""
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


# ---- 抓取器注册表 ----

PLATFORM_SCRAPERS = {
    'douyin':      _douyin,
    'weibo':       _weibo,
    'toutiao':     _toutiao,
    'xiaohongshu': _xiaohongshu,
    'cctv':        _cctv,
    'youtube':     _youtube,
}


# ---- Django 命令 ----

class Command(BaseCommand):
    help = '从各平台官方数据源拉取热点数据（并发执行，约 3-5 秒完成）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--platform', type=str, default=None,
            help='指定平台 slug（不指定则拉取全部）',
        )

    def handle(self, *args, **options):
        target = options['platform']
        if target:
            platforms = list(Platform.objects.filter(slug=target, is_active=True))
        else:
            platforms = list(Platform.objects.filter(is_active=True))

        if not platforms:
            self.stdout.write('没有可用的平台')
            return

        # 准备抓取任务
        tasks = []
        for p in platforms:
            scraper = PLATFORM_SCRAPERS.get(p.slug)
            if not scraper:
                self.stdout.write(f'  [{p.name}] 无抓取器，跳过')
                continue
            tasks.append((p, scraper))

        if not tasks:
            self.stdout.write('没有可执行的抓取任务')
            return

        self.stdout.write(f'正在并发拉取 {len(tasks)} 个平台的热点数据...\n')

        total_created = 0
        total_updated = 0

        # 并发拉取所有平台
        with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
            future_map = {
                executor.submit(self._fetch_one, p, scraper): p
                for p, scraper in tasks
            }
            for future in as_completed(future_map):
                p = future_map[future]
                try:
                    items = future.result()
                    if items is None:
                        self.stdout.write(f'  [{p.name}] 拉取失败')
                        continue
                    if not items:
                        self.stdout.write(f'  [{p.name}] 未获取到数据')
                        continue
                    created, updated = self._save(items, p)
                    total_created += created
                    total_updated += updated
                    self.stdout.write(
                        f'  [{p.name}] [OK] 新增 {created} 条，更新 {updated} 条'
                    )
                except Exception as e:
                    self.stdout.write(f'  [{p.name}] [FAIL] 失败: {e}')

        self.stdout.write(
            '\n' + self.style.SUCCESS(
                f'完成! 共新增 {total_created} 条，更新 {total_updated} 条'
            )
        )

    def _fetch_one(self, platform, scraper):
        """单个平台抓取（在线程中执行）"""
        try:
            return scraper()
        except Exception:
            return None

    def _save(self, items, platform):
        """保存热点数据到数据库，先清空旧数据再导入新数据，确保榜单最新"""
        if not items:
            return 0, 0

        # 删除该平台的旧热点，保证每次抓取后 DB 只有当前榜数据
        HotArticle.objects.filter(platform=platform).delete()

        created = 0
        seen_urls = set()
        now = timezone.now()

        for item in items:
            url = item.get('url', '')
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)

            HotArticle.objects.create(
                source_url=url,
                title=item.get('title', '')[:200],
                summary=item.get('summary', ''),
                platform=platform,
                heat_score=item.get('heat_score', 0),
                published_at=now,
            )
            created += 1

        return created, 0
