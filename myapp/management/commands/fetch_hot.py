from django.core.management.base import BaseCommand
from django.utils import timezone
from myapp.models import Platform, HotArticle


class Command(BaseCommand):
    help = '通过 AnySearch API 拉取各平台热点数据'

    def add_arguments(self, parser):
        parser.add_argument(
            '--platform', type=str, default=None,
            help='指定平台 slug（不指定则拉取全部）'
        )

    def handle(self, *args, **options):
        platform_slug = options['platform']
        if platform_slug:
            platforms = Platform.objects.filter(slug=platform_slug, is_active=True)
        else:
            platforms = Platform.objects.filter(is_active=True)

        if not platforms.exists():
            self.stdout.write(self.style.WARNING('没有可用的平台'))
            return

        total_created = 0
        total_updated = 0

        for platform in platforms:
            self.stdout.write(f'正在拉取 [{platform.name}] 的热点...')
            created, updated = self._fetch_for_platform(platform)
            total_created += created
            total_updated += updated
            self.stdout.write(
                f'  [{platform.name}] 新增 {created} 条，更新 {updated} 条'
            )

        self.stdout.write(self.style.SUCCESS(
            f'完成! 共新增 {total_created} 条，更新 {total_updated} 条热点'
        ))

    def _fetch_for_platform(self, platform):
        import subprocess
        import json
        from pathlib import Path

        skill_dir = Path.home() / '.claude' / 'skills' / 'anysearch'
        cli_script = skill_dir / 'scripts' / 'anysearch_cli.py'

        query = f'{platform.name} 今日热点'

        try:
            result = subprocess.run(
                ['python', str(cli_script), 'search', query, '--max_results', '10'],
                capture_output=True, text=True, timeout=30,
                encoding='utf-8', errors='replace',
            )
            if result.returncode != 0:
                self.stdout.write(self.style.ERROR(
                    f'  AnySearch 调用失败: {result.stderr[:200]}'
                ))
                return 0, 0

            data = json.loads(result.stdout)
        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(
                f'  AnySearch CLI 未找到: {cli_script}'
            ))
            return 0, 0
        except subprocess.TimeoutExpired:
            self.stdout.write(self.style.ERROR(f'  AnySearch 调用超时'))
            return 0, 0
        except json.JSONDecodeError:
            self.stdout.write(self.style.ERROR(
                f'  AnySearch 返回非 JSON: {result.stdout[:200]}'
            ))
            return 0, 0

        results = data.get('results', []) if isinstance(data, dict) else []

        created = 0
        updated = 0
        now = timezone.now()

        for item in results:
            url = item.get('url', '')
            if not url:
                continue

            title = item.get('title', '')[:200]
            snippet = item.get('snippet', '') or item.get('description', '')

            article, is_new = HotArticle.objects.update_or_create(
                source_url=url,
                defaults={
                    'title': title,
                    'summary': snippet,
                    'platform': platform,
                    'heat_score': item.get('rank_score', 0) or 0,
                    'published_at': item.get('published_at') or now,
                },
            )
            if is_new:
                created += 1
            else:
                updated += 1

        return created, updated
