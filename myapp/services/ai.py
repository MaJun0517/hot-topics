"""
AI 服务层 — 热点内容智能分析

功能：
  - 关键词提取 (jieba TF-IDF)
  - 热点趋势摘要 (LLM API)
  - 情感倾向分析 (基于词典)

LLM 后端支持：OpenAI / Anthropic / DeepSeek / Ollama 等兼容 API。
通过 .env 配置，可选启用。
"""

import logging
from typing import Any

import jieba
import jieba.analyse
import httpx
from django.conf import settings

logger = logging.getLogger(__name__)

# ---- 停用词（常见中文无意义词汇 + 英文干扰词 + 平台名）----
STOP_WORDS = {
    # 中文虚词/代词/时间
    '的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一',
    '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', '着',
    '没有', '看', '好', '自己', '这', '他', '她', '它', '们', '那', '些',
    '什么', '怎么', '如何', '为什么', '可以', '这个', '那个', '还是',
    '但', '但是', '如果', '因为', '所以', '不过', '然后', '之后', '已经',
    '比较', '太', '非常', '真的', '觉得', '知道', '应该', '可能', '一定',
    '一下', '一点', '很多', '很少', '全部', '所有', '大家', '一样',
    '现在', '今天', '昨天', '明天', '今年', '去年', '最近', '目前',
    '视频', '播放', '评论', '点赞', '分享', '关注', '转发',
    # 英文干扰词
    'hot', 'new', 'top', 'trending', 'today', 'videos', 'trends',
    # 平台名称
    '抖音', '微博', '头条', '小红书', '央视', '油管',
    '热榜', '热搜', '热门', '热点',
    # jieba 分词碎片
    '致肝', '不论', '哪些', '可不', '不到', '这是', '这是',
    '而在', '及其', '与此', '与此', '愈发', '愈加',
}


def _llm_enabled() -> bool:
    """LLM 是否启用 — 统一从 django settings 读取（单一配置源，见 settings.AI_LLM_*）"""
    return bool(settings.AI_LLM_ENABLED and settings.AI_LLM_API_KEY)


def llm_enabled() -> bool:
    """公开的 LLM 可用性判断，供管理命令/编排层使用"""
    return _llm_enabled()


# ---- jieba 关键词提取 ----

def extract_keywords(title: str, summary: str = '', topk: int = 5) -> list[str]:
    """使用 jieba TF-IDF 从标题和摘要中提取关键词"""
    text = f'{title} {summary}'.strip()
    if not text:
        return []

    # TF-IDF 提取
    keywords = jieba.analyse.extract_tags(text, topK=topk, withWeight=False)

    # 排除停用词和过短词
    result = []
    for kw in keywords:
        if kw not in STOP_WORDS and len(kw) >= 2:
            result.append(kw)
    return result[:topk]


def extract_keywords_batch(
    articles: list[tuple[str, str]],
    topk: int = 10,
) -> list[str]:
    """批量分析多篇文章，提取全局高频关键词"""
    all_text = ' '.join(f'{t} {s}'.strip() for t, s in articles)
    if not all_text.strip():
        return []

    keywords = jieba.analyse.extract_tags(all_text, topK=topk, withWeight=False)
    return [kw for kw in keywords if kw not in STOP_WORDS and len(kw) >= 2]


# ---- 情感分析 ----

def analyze_sentiment(title: str, summary: str = '') -> str:
    """基于词典规则的情感倾向分析（正面/负面/中性）"""
    text = f'{title} {summary}'

    pos_words = {
        '上涨', '暴涨', '利好', '突破', '创新', '夺冠', '冠军', '第一',
        '火爆', '热门', '爆款', '惊艳', '推荐', '必看', '精彩', '厉害',
        '点赞', '好评', '好看', '好吃', '好玩', '好用', '赢了', '成功',
        '惊喜', '福利', '免费', '优惠', '最佳', '最美', '最强',
        '好消息', '期待', '开心', '幸福', '优秀', '完美', '伟大', '温暖',
        '治愈', '搞笑', '有趣', '牛', '棒', '赞', '爱', '美',
        '骄傲', '奇迹', '荣耀', '辉煌', '逆袭', '传奇', '英雄',
        '发布', '亮相', '开幕', '签约', '落成', '开通', '投产',
        '增长', '提升', '进步', '改善', '优化', '领先',
        '新纪录', '里程碑', '历史性',
    }
    neg_words = {
        '下跌', '暴跌', '崩盘', '亏损', '失败', '事故', '危机', '死亡',
        '受伤', '消失', '倒闭', '裁员', '抗议', '冲突', '战争', '袭击',
        '爆炸', '火灾', '地震', '洪水', '疫情', '病毒', '丑闻', '违规',
        '罚款', '下架', '封禁', '争议', '问题', '缺陷', '召回', '道歉',
        '悲剧', '遗憾', '可惜', '惨', '烂', '差', '坑', '骗', '假',
        '悲哀', '愤怒', '悲伤', '焦虑', '恐怖', '可怕', '糟糕', '难受',
        '出局', '淘汰', '惨败', '溃败', '爆冷', '失利',
        '坠毁', '枪击', '刺杀', '遇难', '牺牲', '失踪',
        '断供', '崩了', '瘫痪', '泄露', '曝光', '被查',
        '谴责', '制裁', '索赔', '调查', '严惩',
        '悲剧', '惨案', '灭门', '碎尸', '肢解',
    }

    pos_count = sum(1 for w in pos_words if w in text)
    neg_count = sum(1 for w in neg_words if w in text)

    if pos_count > neg_count:
        return 'positive'
    elif neg_count > pos_count:
        return 'negative'
    return 'neutral'


# ---- LLM 热点摘要生成 ----

async def _call_llm(
    prompt: str,
    max_tokens: int = 300,
    system_prompt: str | None = None,
    temperature: float = 0.7,
) -> str | None:
    """调用 LLM API 生成文本"""
    if not _llm_enabled():
        return None

    headers = {
        'Authorization': f'Bearer {settings.AI_LLM_API_KEY}',
        'Content-Type': 'application/json',
    }
    payload = {
        'model': settings.AI_LLM_MODEL,
        'messages': [
            {
                'role': 'system',
                'content': system_prompt or '你是一个中文热点趋势分析助手。请用简洁专业的语言回复，控制在一段话以内。',
            },
            {'role': 'user', 'content': prompt},
        ],
        'max_tokens': max_tokens,
        'temperature': temperature,
    }

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(settings.AI_LLM_API_URL, json=payload, headers=headers)
            if r.status_code == 200:
                data = r.json()
                return data['choices'][0]['message']['content'].strip()
            else:
                logger.warning(f'LLM API error: {r.status_code} {r.text[:200]}')
                return None
    except Exception as e:
        logger.warning(f'LLM call failed: {e}')
        return None


def call_llm_sync(
    prompt: str,
    max_tokens: int = 300,
    system_prompt: str | None = None,
    temperature: float = 0.7,
) -> str | None:
    """同步包装器，供 Django 管理命令使用"""
    import asyncio
    try:
        return asyncio.run(_call_llm(
            prompt, max_tokens=max_tokens,
            system_prompt=system_prompt, temperature=temperature,
        ))
    except Exception as e:
        logger.warning(f'LLM sync call failed: {e}')
        return None


# ---- 文章级别分析 ----

def analyze_article(title: str, summary: str = '') -> dict[str, Any]:
    """对单篇文章执行完整 AI 分析"""
    return {
        'keywords': extract_keywords(title, summary),
        'sentiment': analyze_sentiment(title, summary),
    }


# ---- 趋势摘要生成 ----

def generate_trend_summary(
    platform_name: str,
    articles: list[dict[str, Any]],
) -> str | None:
    """生成某个平台的热点趋势摘要（LLM）"""
    if not articles or not _llm_enabled():
        return None

    titles = '\n'.join(
        f'{i+1}. {a["title"]} (热度:{a.get("heat_score",0)})'
        for i, a in enumerate(articles[:10])
    )
    prompt = (
        f'以下是"{platform_name}"平台当前最热门的 {len(articles[:10])} 条内容：\n\n'
        f'{titles}\n\n'
        f'请用 2-3 句话概括该平台当前的热点趋势和主要话题方向。'
    )

    return call_llm_sync(prompt)


def generate_cross_platform_insight(
    platform_articles: dict[str, list[dict[str, Any]]],
) -> str | None:
    """生成跨平台热点洞察（LLM）"""
    if not platform_articles or not _llm_enabled():
        return None

    parts = []
    for platform_name, articles in platform_articles.items():
        if not articles:
            continue
        top3 = '、'.join(a['title'][:30] for a in articles[:3])
        parts.append(f'• {platform_name}: {top3}')

    if not parts:
        return None

    prompt = (
        '以下是各平台当前的热点内容（各取 Top 3）：\n\n'
        + '\n'.join(parts)
        + '\n\n请分析：各平台热点之间有何异同？有没有跨平台的共同话题？用 3-4 句话总结。'
    )

    return call_llm_sync(prompt)
