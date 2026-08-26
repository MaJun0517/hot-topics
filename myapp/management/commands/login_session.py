"""登录会话采集命令 — 有头浏览器手动登录一次，保存 Playwright storage_state。

用法：manage.py login_session <source_slug>
打开浏览器到源 URL，用户登录完成后回到终端回车，会话保存到 sessions/<slug>.json
（.gitignore 已忽略，含敏感 cookie）。采集时 playwright 后端加载该会话，绕过登录墙。

注意：登录态有有效期 + 平台风控风险，建议用冷门小号；失效时重跑本命令。
"""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from myapp.models import Source


class Command(BaseCommand):
    help = '有头登录一次并保存 Playwright 会话（sessions/<slug>.json），供采集复用'

    def add_arguments(self, parser):
        parser.add_argument('slug', type=str, help='源 slug（如 zhihu-hot）')

    def handle(self, *args, **options):
        slug = options['slug']
        source = Source.objects.filter(slug=slug).first()
        if not source:
            self.stderr.write(f'源 {slug} 不存在')
            return
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.stderr.write('未安装 playwright：pip install playwright && playwright install chromium')
            return
        url = (source.params or {}).get('url')
        if not url:
            self.stderr.write(f'源 {slug} 未配置 params.url')
            return

        out = Path(settings.PLAYWRIGHT_SESSION_DIR)
        out.mkdir(parents=True, exist_ok=True)
        path = out / f'{slug}.json'

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            try:
                ctx = browser.new_context()
                page = ctx.new_page()
                page.goto(url)
                self.stdout.write(f'请在浏览器中完成登录，然后回到终端按回车保存会话…')
                input()
                ctx.storage_state(path=str(path))
            finally:
                browser.close()
        self.stdout.write(self.style.SUCCESS(f'会话已保存: {path}'))
