"""飞书对话中继（长驻）：lark-cli event consume 子进程收消息 → AI 工作台 → 回发。

用法：manage.py feishu_chat [--model fast]

子进程契约（lark-event）：
- stderr 出现 `[event] ready event_key=im.message.receive_v1` 即订阅就绪
- stdout 每行一个事件（NDJSON）
- stdin 必须保持打开（无界运行时 EOF = 优雅退出）
- 关停用 terminate()（SIGTERM），不要 kill -9

profile 隔离：用 FEISHU_CHAT_PROFILE（默认 hot_topics，cli_aabea151f938dbd7），
不影响本机 lark-cli 默认 profile（另一项目在用）。
"""
from __future__ import annotations

import logging
import os
import shutil
import signal
import subprocess
import sys
import threading

from django.conf import settings
from django.core.management.base import BaseCommand

from myapp.services import feishu_chat

log = logging.getLogger(__name__)


def _resolve_lark() -> tuple[str | None, str | None]:
    """解析 node.exe 与 lark-cli 入口脚本 run.js 的完整路径（收消息仍走 lark-cli 子进程）。"""
    node_exe = shutil.which('node') or shutil.which('node.exe')
    lark_run_js = None
    for npm_base in [
        os.path.expandvars(r'%APPDATA%\npm'),
        os.path.expandvars(r'%LOCALAPPDATA%\npm'),
    ]:
        candidate = os.path.join(npm_base, 'node_modules', '@larksuite', 'cli', 'scripts', 'run.js')
        if os.path.isfile(candidate):
            lark_run_js = candidate
            break
    if not lark_run_js:
        lark_cli_cmd = shutil.which('lark-cli')
        if not lark_cli_cmd:
            npm_bin = os.path.join(os.path.expandvars(r'%APPDATA%\npm'), 'lark-cli.cmd')
            if os.path.isfile(npm_bin):
                lark_cli_cmd = npm_bin
        if lark_cli_cmd:
            candidate = os.path.join(os.path.dirname(lark_cli_cmd),
                                     'node_modules', '@larksuite', 'cli', 'scripts', 'run.js')
            if os.path.isfile(candidate):
                lark_run_js = candidate
    return node_exe, lark_run_js


class Command(BaseCommand):
    help = '飞书 bot 对话中继：收消息 → AI 工作台 → 回发（长驻运行）'

    def add_arguments(self, parser):
        parser.add_argument('--model', default='', help='模型档位 fast/reason（默认 FEISHU_CHAT_MODEL）')

    def handle(self, *args, **options):
        node_exe, lark_run_js = _resolve_lark()
        if not node_exe or not lark_run_js:
            self.stderr.write('node.exe 或 lark-cli 入口脚本未找到，无法启动中继')
            return
        model = options['model'] or settings.FEISHU_CHAT_MODEL
        profile = settings.FEISHU_CHAT_PROFILE

        cmd = [node_exe, lark_run_js, 'event', 'consume', 'im.message.receive_v1',
               '--as', 'bot', '--profile', profile]
        self.stdout.write(f'启动事件订阅（profile={profile}, model={model}）…')
        proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding='utf-8', errors='replace',
        )

        # 阻塞等 stderr 的 ready 标记（后台线程，读到标记后继续吞 stderr 防管道堵塞）
        ready = threading.Event()

        def _pump_stderr():
            marker = '[event] ready'
            for line in proc.stderr:
                if marker in line:
                    ready.set()
                    self.stdout.write(self.style.SUCCESS(f'事件订阅就绪：{line.strip()}'))

        t = threading.Thread(target=_pump_stderr, daemon=True)
        t.start()

        # SIGTERM/Ctrl+C → 优雅终止子进程（不 kill -9）
        def _shutdown(signum, _frame):
            self.stdout.write(f'收到信号 {signum}，正在退出…')
            try:
                proc.terminate()
            except OSError:
                pass
            sys.exit(0)

        signal.signal(signal.SIGTERM, _shutdown)
        signal.signal(signal.SIGINT, _shutdown)

        try:
            if not ready.wait(timeout=60):
                self.stderr.write('等待事件订阅就绪超时（60s），检查 lark-cli 配置/权限')
                proc.terminate()
                return
            self.stdout.write('中继运行中，等待飞书消息…（Ctrl+C 退出）')
            for line in proc.stdout:
                evt = feishu_chat.parse_event(line)
                if evt is None or feishu_chat.is_duplicate(evt['message_id']):
                    continue
                self.stdout.write(f'收到消息 from={evt["sender_id"][:16]}… text={evt["text"][:40]}')
                try:
                    feishu_chat.handle_message(evt, model)
                except Exception:  # noqa: BLE001 — 单条失败不拖垮循环
                    log.exception('处理消息失败')
                finally:
                    # agent 线程池的 ORM 连接不自动回收，长驻进程每轮清理
                    feishu_chat.close_db_connections()
        finally:
            try:
                proc.terminate()
            except OSError:
                pass
            self.stdout.write('中继已退出')
