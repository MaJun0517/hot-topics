"""异步集成测试辅助。

Django 的 asgiref.Local 在 async 任务里会用独立的 context 存储 DB 连接（与主线程同步连接
不是同一个对象），因此 TestCase 的测试事务对它不可见（FK 检查会失败），且结束后该连接
不会被 connections.close_all()（主线程）关闭，导致 test_hot_topics 无法销毁。

方案：这些图/流式集成测试用 TransactionTestCase（数据直接提交，async 上下文连接可见），
把 _run_sync 换成同步替身（ORM 跑在 async 上下文当前连接上），并在 async 任务结束前后
主动关闭所有连接（含主线程）并触发 GC，确保没有任何会话残留。
"""
import asyncio
import gc
import os

from django.db import connections

# 允许在 async 上下文直接调用同步 ORM（仅测试用）
os.environ.setdefault('DJANGO_ALLOW_ASYNC_UNSAFE', 'true')


async def _sync_run(fn, *a, **k):
    """把 agent_graph._run_sync 换成同步替身：ORM 跑在当前 async 上下文的连接上。"""
    return fn(*a, **k)


def run_async(coro):
    """await 一个协程，结束后关闭 async 上下文与主线程里的 DB 连接并 GC（防测试库无法销毁）。"""

    async def _runner():
        try:
            return await coro
        finally:
            connections.close_all()

    try:
        return asyncio.run(_runner())
    finally:
        connections.close_all()
        gc.collect()
