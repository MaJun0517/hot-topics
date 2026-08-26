# 飞书推送

实现位于 `myapp/services/feishu.py`。接收人 `FEISHU_USER_ID` 从 `.env`（`settings.FEISHU_USER_ID`）读取，不硬编码在源码。

> ⚠️ **2026-08-26 起飞书推送已暂时移出采集链路**（`run_refresh` 只采集）。`push_report()`（热点速报）/ `push_news_digest()`（每日要闻）仍可手动调用（`manage.py news_digest --push`）。

## 环境

- lark-cli v1.0.56 已配置（npm 注册表可能超时，更新不成功不影响使用）
- 推送目标：马俊（ou_5f84f06d0df562e08ba82c33bc047982），改 `.env` 的 `FEISHU_USER_ID` 即可换人

## 推送机制

点击前端 🔄 刷新按钮 → `POST /api/refresh/` → `ingest.run_refresh()`（进程内）：
```
fetch_all → analyze_all(含LLM) → feishu.push_report
```

速报文件保存到 `logs/feishu_report.md`（不写项目根）。

## 推送格式

各平台各取 Top5，含排名、可点击链接、热度值（万）：
- 有热度数据：`🔥` + 热度（如 `🔥 1208.2万`）
- 有 `hot_level=5`（爆）的文章：`💥爆` 替代 `🔥`（按结构化字段判断，非文本匹配）
- 无热度数据（油管/RSS 等 feed 平台）：`📡` 不显示数字
- 日期标注在标题行
- 如有 AI 摘要则末尾附加"🤖 AI 趋势洞察"区块

## lark-cli 路径解析

`_resolve_lark()` 用 `shutil.which('lark-cli')` 解析完整路径，未找到则回退 `%APPDATA%\npm\lark-cli.cmd`。
原因：Windows 上 Python `subprocess.run` 无法直接找到 npm 全局安装的 `lark-cli` 命令。

## 推送实现细节

**核心机制**：`node.exe` 直接调用 lark-cli 入口脚本（`run.js`），**严禁**通过 `.cmd` 包装器。
Windows 上 `cmd.exe` 会截断命令行参数中的换行符，导致 `--markdown` 只收到第一行。
直接调用 `node.exe` 可绕过此限制，多行内容完整传递。

bash 命令使用变量传递报告内容：
```bash
content=$(cat "report.md"); node.exe run.js ... --markdown "$content"
```

## 发送命令（手动调试）

```bash
# 从文件发送
lark-cli im +messages-send --user-id ou_5f84f06d0df562e08ba82c33bc047982 --markdown "$(cat logs/feishu_report.md)"

# 查看消息历史
lark-cli im +chat-messages-list --chat-id oc_7bbd9a4b2d36314240d90c858bbab827 --sort desc --page-size 5
```
