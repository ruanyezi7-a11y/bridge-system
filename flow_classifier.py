from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


NATURAL_TOPICS = [
    "娱乐",
    "八卦",
    "公众人物",
    "翻车",
    "关系",
    "恋爱",
    "结婚",
    "分手",
    "领导",
    "工资",
    "公司",
    "学校",
    "大学",
    "普通人",
    "冷知识",
    "这合法吗",
    "第一次知道",
    "奇观",
]

COMMUNITY_TOPICS = [
    "教程",
    "怎么",
    "避坑",
    "复盘",
    "清单",
    "工具",
    "方法",
    "路径",
    "案例",
    "拆解",
    "数据",
    "SOP",
    "workflow",
    "AI",
    "Claude",
    "Cursor",
    "账号",
    "冷启动",
]

QUESTION_PATTERNS = [
    r"\?",
    r"？",
    r"为什么",
    r"到底",
    r"有没有",
    r"这是什么",
    r"这合法吗",
    r"怎么看",
    r"谁懂",
    r"求",
]

EVIDENCE_PATTERNS = [
    r"图",
    r"截图",
    r"视频",
    r"照片",
    r"看到",
    r"新闻",
    r"事件",
    r"人物",
    r"网友",
    r"热搜",
    r"榜",
    r"数据",
    r"\d+",
]

VALUE_PATTERNS = [
    r"步骤",
    r"清单",
    r"SOP",
    r"模板",
    r"方法",
    r"路径",
    r"避坑",
    r"复盘",
    r"拆解",
    r"对比",
    r"标准",
    r"工具",
]


@dataclass
class FlowScore:
    record: Any
    flow: str
    natural_score: int
    community_score: int
    reasons: list[str]
    suggested_window: str
    review_window: str
    formula_fit: str


def text_of(record: Any) -> str:
    return str(getattr(record, "text", "") or "")


def has_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text, flags=re.I) for pattern in patterns)


def has_topic(text: str, topics: list[str]) -> bool:
    lowered = text.lower()
    return any(topic.lower() in lowered for topic in topics)


def contains_link(text: str) -> bool:
    return bool(re.search(r"https?://|t\.co/", text, flags=re.I))


def classify_record(record: Any) -> FlowScore:
    text = text_of(record).strip()
    length = len(text)
    reasons: list[str] = []
    natural = 0
    community = 0

    if 50 <= length <= 120:
        natural += 28
        reasons.append("50-120字，适合自然流短评")
    elif length < 50:
        natural += 8
        reasons.append("偏短，需要证据锚点支撑")
    elif length > 150:
        community += 18
        reasons.append("超过150字，更像社区价值帖或长帖")

    if has_any(text, QUESTION_PATTERNS):
        natural += 18
        reasons.append("带疑问钩子")

    if has_any(text, EVIDENCE_PATTERNS):
        natural += 16
        community += 4
        reasons.append("有事件/图/截图/数据等证据锚点")

    if has_any(text, VALUE_PATTERNS):
        community += 24
        reasons.append("有教程/清单/SOP/拆解价值")

    if has_topic(text, NATURAL_TOPICS):
        natural += 16
        reasons.append("题材接近自然破圈")

    if has_topic(text, COMMUNITY_TOPICS):
        community += 16
        reasons.append("题材接近同圈层价值")

    if contains_link(text):
        natural -= 18
        community -= 4
        reasons.append("正文含外链，自然流不利")

    if str(text).strip().startswith("@"):
        community += 12
        natural -= 6
        reasons.append("回复/互动内容，更适合社区或关系维护")

    if natural >= community + 8:
        flow = "自然引爆"
        suggested_window = "周二/周日 8-9点，或 16点/19点"
        review_window = "18-30小时后复盘，不用3小时判死刑"
    elif community >= natural + 8:
        flow = "社区价值"
        suggested_window = "目标社区活跃时段；发出后1-3小时集中互动"
        review_window = "1-3小时看评论、收藏、转发、补充"
    else:
        flow = "混合测试"
        suggested_window = "先按自然帖短发；如果有社区承接，再做1-3小时互动"
        review_window = "1-3小时看社区动作，18-30小时看自然二次分发"

    formula_fit = "高" if natural >= 55 and not contains_link(text) else ("中" if natural >= 35 else "低")
    return FlowScore(
        record=record,
        flow=flow,
        natural_score=max(0, min(100, natural)),
        community_score=max(0, min(100, community)),
        reasons=reasons[:5],
        suggested_window=suggested_window,
        review_window=review_window,
        formula_fit=formula_fit,
    )


def flow_diagnosis(records: list[Any], follower_count: int = 0, has_community: bool = False) -> dict[str, Any]:
    scores = [classify_record(record) for record in records]
    natural_count = sum(1 for item in scores if item.flow == "自然引爆")
    community_count = sum(1 for item in scores if item.flow == "社区价值")
    mixed_count = len(scores) - natural_count - community_count
    if has_community:
        recommended_mix = {"自然引爆": 0.40, "社区价值": 0.40, "回复互动": 0.20}
    else:
        recommended_mix = {"自然引爆": 0.60, "社区价值": 0.25, "回复互动": 0.15}

    warnings: list[str] = []
    if follower_count and follower_count <= 5000:
        warnings.append("当前处在0-5000粉阶段：先分清自然流和社区流，不要用同一套指标复盘。")
    if natural_count == 0:
        warnings.append("近期缺少自然引爆型短帖：需要训练陌生人一眼停下来的能力。")
    if community_count == 0:
        warnings.append("近期缺少社区价值帖：需要清单、教程、案例拆解来沉淀信任。")
    if not warnings:
        warnings.append("自然流和社区流都有样本，下一步要分开复盘时间窗口。")

    top_natural = sorted(scores, key=lambda item: item.natural_score, reverse=True)[:6]
    top_community = sorted(scores, key=lambda item: item.community_score, reverse=True)[:6]

    return {
        "follower_stage": "0-5000" if follower_count <= 5000 else "5000+",
        "has_community": has_community,
        "recommended_mix": recommended_mix,
        "counts": {
            "自然引爆": natural_count,
            "社区价值": community_count,
            "混合测试": mixed_count,
            "total": len(scores),
        },
        "warnings": warnings,
        "top_natural": top_natural,
        "top_community": top_community,
    }


def format_mix(mix: dict[str, float]) -> str:
    return " / ".join(f"{key}{value:.0%}" for key, value in mix.items())


def format_flow_table(items: list[FlowScore]) -> str:
    if not items:
        return "暂无数据。"
    lines = [
        "| 类型 | 自然分 | 社区分 | 公式适配 | 复盘窗口 | 内容 |",
        "|---|---:|---:|---|---|---|",
    ]
    for item in items:
        text = " ".join(text_of(item.record).split())
        if len(text) > 50:
            text = text[:49] + "…"
        lines.append(
            f"| {item.flow} | {item.natural_score} | {item.community_score} | {item.formula_fit} | "
            f"{item.review_window} | {text} |"
        )
    return "\n".join(lines)


def format_flow_report(diagnosis: dict[str, Any]) -> str:
    counts = diagnosis["counts"]
    mix = diagnosis["recommended_mix"]
    lines = [
        f"- 阶段：{diagnosis['follower_stage']} 粉",
        f"- 推荐配比：{format_mix(mix)}",
        f"- 当前样本：自然引爆 {counts['自然引爆']} / 社区价值 {counts['社区价值']} / 混合测试 {counts['混合测试']}",
        "",
        "提醒：",
        *[f"- {warning}" for warning in diagnosis["warnings"]],
        "",
        "自然引爆候选：",
        "",
        format_flow_table(diagnosis["top_natural"]),
        "",
        "社区价值候选：",
        "",
        format_flow_table(diagnosis["top_community"]),
        "",
        "最优自然流公式：周二或周日 8-9点 / 16点 / 19点，50-120字，不带外链，带问号，讲一件具体的事 + 一个态度 + 一个疑问。",
    ]
    return "\n".join(lines).strip()


def format_flow_prompt(diagnosis: dict[str, Any]) -> str:
    counts = diagnosis["counts"]
    return "\n".join(
        [
            f"- 低粉阶段：{diagnosis['follower_stage']}",
            f"- 推荐配比：{format_mix(diagnosis['recommended_mix'])}",
            f"- 近期样本分类：自然引爆 {counts['自然引爆']}，社区价值 {counts['社区价值']}，混合测试 {counts['混合测试']}",
            "- 自然引爆帖：写给陌生人，50-120字，不带外链，最好有图/截图/事件/人物，结构是具体证据 + 反常识态度 + 疑问。",
            "- 社区价值帖：写给同类人，教程/清单/SOP/案例拆解/圈层立场，目标是收藏、评论、补充、转发。",
            "- 自然帖不要用3小时数据判死刑，要看18-30小时；社区帖看发出后1-3小时的集中互动。",
            "- 没社区时建议 60% 自然引爆、25% 价值帖、15% 回复；有小社区时 40% 自然、40% 社区价值、20% 回复。",
        ]
    )
