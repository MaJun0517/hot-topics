"""AI 规则层 — 关键词提取 + 情感分析（纯规则，无 LLM）。

LLM 能力（趋势解读/新闻精筛）统一走 `ai_agent/`（DeepSeek 单链路），
本模块只保留免费的 jieba/词典规则，供 AI 分析服务与新闻漏斗复用。
"""
from __future__ import annotations

import re
from typing import Any

import jieba
import jieba.analyse

# jieba 自定义实体词：品牌/机构/领域词，避免被错误切分（如 英伟达 → 伟达）
_EXTRA_ENTITIES = (
    '英伟达', '特斯拉', '苹果', '华为', '小米', '谷歌', '微软', 'OpenAI',
    '阿里巴巴', '腾讯', '京东', '比亚迪', '宁德时代', '茅台', '美联储',
    '泥石流', '山洪', '堰塞湖', '台风', '失联', '救援',
)
for _w in _EXTRA_ENTITIES:
    jieba.add_word(_w)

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


# ---- jieba 关键词提取 ----

def _valid_keyword(kw: str) -> bool:
    """关键词有效性：非停用词、长度≥2、非纯数字（265/157 之类碎片）。"""
    return kw not in STOP_WORDS and len(kw) >= 2 and not re.fullmatch(r'\d+(?:\.\d+)?', kw)


def extract_keywords(title: str, summary: str = '', topk: int = 5) -> list[str]:
    """使用 jieba TF-IDF 从标题和摘要中提取关键词"""
    text = f'{title} {summary}'.strip()
    if not text:
        return []

    # TF-IDF 提取
    keywords = jieba.analyse.extract_tags(text, topK=topk, withWeight=False)

    # 排除停用词/过短词/纯数字
    return [kw for kw in keywords if _valid_keyword(kw)][:topk]


def extract_keywords_batch(
    articles: list[tuple[str, str]],
    topk: int = 10,
) -> list[str]:
    """批量分析多篇文章，提取全局高频关键词"""
    all_text = ' '.join(f'{t} {s}'.strip() for t, s in articles)
    if not all_text.strip():
        return []

    keywords = jieba.analyse.extract_tags(all_text, topK=topk, withWeight=False)
    return [kw for kw in keywords if _valid_keyword(kw)]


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


# ---- 文章级别分析 ----

def analyze_article(title: str, summary: str = '') -> dict[str, Any]:
    """对单篇文章执行完整 AI 分析"""
    return {
        'keywords': extract_keywords(title, summary),
        'sentiment': analyze_sentiment(title, summary),
    }
