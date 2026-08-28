"""语义向量嵌入服务 — sentence-transformers 本地 bge 模型，惰性单例 + 优雅降级。

未安装 sentence-transformers/torch（见 requirements-embeddings.txt）时 `model_available()`
返回 False，调用方（工具/端点/采集钩子）走降级路径，不影响采集与对话。
`SentenceTransformer.encode` 非并发安全，用模块级锁串行化。
"""
from __future__ import annotations

import logging
import os
import threading

from django.conf import settings
from django.db import transaction

logger = logging.getLogger(__name__)

_model = None
# RLock：embed_text/embed_batch 持锁调 _get_model()，而 _get_model 内部也要锁（可重入，避免同线程死锁）
_lock = threading.RLock()

# 模型名 → 写入 embedding_model 字段的短标识（换模型时按此重嵌，防混维）
_SLUGS = {
    'BAAI/bge-small-zh-v1.5': 'bge-small-zh-v1.5',
    'BAAI/bge-m3': 'bge-m3',
}


def _slug(model_name: str) -> str:
    return _SLUGS.get(model_name, model_name.split('/')[-1])


def model_slug() -> str:
    """当前嵌入模型的短标识（写入 embedding_model 字段）。"""
    return _slug(settings.EMBEDDING_MODEL)


def model_available() -> bool:
    """嵌入是否可用：开关打开 + sentence-transformers 可导入。"""
    if not settings.EMBEDDINGS_ENABLED:
        return False
    try:
        import sentence_transformers  # noqa: F401
        return True
    except ImportError:
        return False


def _resolve_model_path() -> str:
    """解析模型来源：EMBEDDING_MODEL 已是本地路径 → 直接用；否则命中 ModelScope 缓存免下载。"""
    model = settings.EMBEDDING_MODEL
    if os.path.isdir(model):
        return model
    # ModelScope 缓存路径形如 ~/.cache/modelscope/models/BAAI--bge-small-zh-v1.5/snapshots/master
    slug = model.replace('/', '--')
    cache_dir = os.path.join(os.path.expanduser('~'), '.cache', 'modelscope', 'models', slug)
    if os.path.isdir(cache_dir):
        snap = os.path.join(cache_dir, 'snapshots', 'master')
        return snap if os.path.isdir(snap) else cache_dir
    return model


def _get_model():
    """惰性加载模型单例（首次调用约 2-5s，之后复用）。"""
    global _model
    if _model is not None:
        return _model
    with _lock:
        if _model is not None:
            return _model
        # 国内直连 HuggingFace 常被墙：默认走 hf-mirror.com 镜像；用户可用 HF_ENDPOINT 覆盖
        os.environ.setdefault('HF_ENDPOINT', 'https://hf-mirror.com')
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError('sentence-transformers 未安装（见 requirements-embeddings.txt）') from exc
        model = _resolve_model_path()
        if os.path.isdir(model):
            # 本地模型：强制离线，避免 transformers 仍尝试连 HF hub 检查而被墙卡死
            os.environ['HF_HUB_OFFLINE'] = '1'
            os.environ['TRANSFORMERS_OFFLINE'] = '1'
        _model = SentenceTransformer(model)
        logger.info('embedding 模型已加载: %s', model)
        return _model


def _truncate(text: str, max_chars: int = 1500) -> str:
    """截断超长文本（tokenizer 有长度上限，稳妥起见先截断）。"""
    return (text or '').strip()[:max_chars]


def embed_text(text: str) -> list[float] | None:
    """单条文本 → 向量（归一化）；不可用/异常返回 None。"""
    if not model_available():
        return None
    t = _truncate(text)
    if not t:
        return None
    try:
        with _lock:
            vec = _get_model().encode([t], normalize_embeddings=True)[0]
        return [float(x) for x in vec]
    except Exception as exc:
        logger.warning('embed_text failed: %s', exc)
        return None


def embed_batch(texts: list[str], batch_size: int | None = None) -> list[list[float]] | None:
    """批量编码；不可用返回 None，批次失败返回 None（调用方跳过该批）。"""
    if not model_available():
        return None
    clean = [_truncate(t) for t in texts]
    if not clean:
        return []
    bs = int(batch_size or settings.EMBED_BATCH_SIZE)
    try:
        with _lock:
            vecs = _get_model().encode(clean, batch_size=bs, normalize_embeddings=True)
        return [[float(x) for x in v] for v in vecs]
    except Exception as exc:
        logger.warning('embed_batch failed: %s', exc)
        return None


def embed_pending(cap: int | None = None) -> dict | None:
    """采集链路 best-effort 增量嵌入：模型不可用/异常都返回而不抛出（绝不阻塞采集）。

    挂到 fetch_all / run_news_funnel 末尾，三个采集入口（run_refresh / fetch_hot / fetch_news）
    都会自动补齐新增内容的向量。返回 {'embedded': n} 或 {'error': ...}；未启用返回 None。
    """
    if not model_available():
        return None
    try:
        return embed_missing(cap=int(cap or settings.EMBED_BACKFILL_CAP))
    except Exception as exc:
        logger.warning('增量嵌入失败（不阻塞采集）: %s', exc)
        return {'error': str(exc)}


def _hot_text(a) -> str:
    return f"{a.title}\n{a.summary or ''}".strip()


def _news_text(n) -> str:
    return f"{n.title}\n{n.content or ''}".strip()


def embed_missing(cap: int = 0, *, reembed: bool = False, batch_size: int | None = None) -> dict:
    """回填/增量：对 embedding 为空（或 reembed 时模型不符）的对象批量嵌入。

    cap>0 时最多嵌 cap 条（HotArticle/NewsItem 合计），cap=0 表示不限。
    返回 {'embedded': n}；模型不可用返回 {'error': ..., 'embedded': 0}。
    """
    from myapp.models import HotArticle, NewsItem

    if not model_available():
        return {'error': '语义检索未启用（sentence-transformers 未安装或 EMBEDDINGS_ENABLED=False）',
                'embedded': 0}
    cap = int(cap or 0)
    slug = model_slug()
    remaining = cap if cap > 0 else 0
    total = 0
    for model_cls, text_of in ((HotArticle, _hot_text), (NewsItem, _news_text)):
        qs = model_cls.objects.all()
        if reembed:
            qs = qs.exclude(embedding_model=slug)
        else:
            qs = qs.filter(embedding__isnull=True)
        take = qs if remaining == 0 else qs[:remaining]
        ids = list(take.values_list('id', flat=True))
        if not ids:
            continue
        rows = list(model_cls.objects.filter(id__in=ids))
        vecs = embed_batch([text_of(r) for r in rows], batch_size=batch_size)
        if vecs is None:
            return {'error': 'embed_batch 失败', 'embedded': total}
        for row, vec in zip(rows, vecs):
            row.embedding = vec
            row.embedding_model = slug
        with transaction.atomic():
            model_cls.objects.bulk_update(rows, ['embedding', 'embedding_model'])
        total += len(rows)
        if remaining:
            remaining -= len(rows)
            if remaining <= 0:
                break
    return {'embedded': total}
