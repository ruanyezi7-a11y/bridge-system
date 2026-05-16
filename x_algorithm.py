from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass
from typing import Any


DEEP_ACTION_WEIGHTS = {
    "likes": 0.5,
    "retweets": 1.0,
    "replies": 13.5,
    "quotes": 12.0,
    "profile_clicks": 12.0,
    "bookmarks": 10.0,
    "url_clicks": 4.0,
    "new_followers": 30.0,
}

SEARCH_KEYWORDS = [
    "X",
    "Twitter",
    "算法",
    "Phoenix",
    "Grox",
    "AI",
    "Claude",
    "GPT",
    "Gemini",
    "DeepSeek",
    "Cursor",
    "Vercel",
    "Supabase",
    "Notion",
    "SOP",
    "workflow",
    "自动化",
    "变现",
    "冷启动",
    "账号",
]

AI_SLOP_WORDS = [
    "赋能",
    "闭环",
    "底层逻辑",
    "顶层设计",
    "抓手",
    "矩阵",
    "生态",
    "深度解析",
    "重磅",
    "99%",
    "你绝对想不到",
]


@dataclass
class AlgorithmPostScore:
    record: Any
    score: float
    score_per_1000_imp: float
    deep_points: float
    shallow_points: float
    deep_ratio: float
    dwell_proxy: float
    search_score: int
    warning: str


def parse_date(value: str) -> dt.date | None:
    clean = str(value or "").strip()
    for fmt in ("%a, %b %d, %Y", "%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(clean[: len(dt.datetime.now().strftime(fmt))], fmt).date()
        except (ValueError, TypeError):
            continue
    try:
        return dt.datetime.fromisoformat(clean.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def value(record: Any, name: str) -> int:
    return int(getattr(record, name, 0) or 0)


def is_reply(record: Any) -> bool:
    return str(getattr(record, "text", "")).strip().startswith("@")


def text_len_score(text: str) -> float:
    length = len(str(text or ""))
    if length < 25:
        return 0.0
    if length < 80:
        return 4.0
    if length < 180:
        return 9.0
    if length < 420:
        return 15.0
    return 18.0


def dwell_proxy(record: Any) -> float:
    text = str(getattr(record, "text", "") or "")
    score = text_len_score(text)
    if "\n" in text:
        score += 2.0
    if re.search(r"1[.、]|2[.、]|3[.、]|第一|第二|第三|清单|步骤|SOP|对比|标准|错误", text, re.I):
        score += 4.0
    if "http" in text.lower():
        score += 2.0
    return min(24.0, score)


def search_score(text: str) -> int:
    lowered = str(text or "").lower()
    return sum(1 for keyword in SEARCH_KEYWORDS if keyword.lower() in lowered)


def ai_slop_penalty(text: str) -> float:
    lowered = str(text or "").lower()
    hits = sum(1 for word in AI_SLOP_WORDS if word.lower() in lowered)
    return min(18.0, hits * 4.0)


def score_record(record: Any) -> AlgorithmPostScore:
    shallow = value(record, "likes") * DEEP_ACTION_WEIGHTS["likes"]
    deep = (
        value(record, "retweets") * DEEP_ACTION_WEIGHTS["retweets"]
        + value(record, "replies") * DEEP_ACTION_WEIGHTS["replies"]
        + value(record, "quotes") * DEEP_ACTION_WEIGHTS["quotes"]
        + value(record, "profile_clicks") * DEEP_ACTION_WEIGHTS["profile_clicks"]
        + value(record, "bookmarks") * DEEP_ACTION_WEIGHTS["bookmarks"]
        + value(record, "url_clicks") * DEEP_ACTION_WEIGHTS["url_clicks"]
        + value(record, "new_followers") * DEEP_ACTION_WEIGHTS["new_followers"]
    )
    dwell = dwell_proxy(record)
    penalty = ai_slop_penalty(str(getattr(record, "text", "")))
    score = max(0.0, shallow + deep + dwell - penalty)
    impressions = max(value(record, "impressions"), 1)
    deep_ratio = deep / max(deep + shallow, 1.0)
    per_1000 = score / impressions * 1000
    warning = ""
    if value(record, "likes") >= 10 and deep <= 0:
        warning = "点赞多但深层动作弱"
    elif value(record, "impressions") >= 500 and value(record, "new_followers") == 0 and value(record, "profile_clicks") == 0:
        warning = "曝光有了但不转化"
    elif penalty:
        warning = "AI味/标题党词需要改"
    return AlgorithmPostScore(
        record=record,
        score=round(score, 2),
        score_per_1000_imp=round(per_1000, 2),
        deep_points=round(deep, 2),
        shallow_points=round(shallow, 2),
        deep_ratio=round(deep_ratio, 4),
        dwell_proxy=round(dwell, 2),
        search_score=search_score(str(getattr(record, "text", ""))),
        warning=warning,
    )


def score_records(records: list[Any]) -> list[AlgorithmPostScore]:
    return sorted((score_record(record) for record in records), key=lambda item: item.score, reverse=True)


def daily_original_counts(records: list[Any]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for record in records:
        if is_reply(record):
            continue
        date = parse_date(str(getattr(record, "date", "")))
        key = date.isoformat() if date else "unknown"
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def algorithm_diagnosis(records: list[Any], type_breakdown: dict[str, Any] | None = None) -> dict[str, Any]:
    scores = score_records(records)
    totals = {
        "algorithm_score": round(sum(item.score for item in scores), 2),
        "deep_points": round(sum(item.deep_points for item in scores), 2),
        "shallow_points": round(sum(item.shallow_points for item in scores), 2),
        "dwell_proxy": round(sum(item.dwell_proxy for item in scores), 2),
        "search_ready_posts": sum(1 for item in scores if item.search_score >= 2),
    }
    totals["deep_ratio"] = round(totals["deep_points"] / max(totals["deep_points"] + totals["shallow_points"], 1), 4)

    original_counts = daily_original_counts(records)
    overpost_days = {day: count for day, count in original_counts.items() if count > 3}
    reply_count = sum(1 for record in records if is_reply(record))
    dates = [parse_date(str(getattr(record, "date", ""))) for record in records]
    valid_dates = [date for date in dates if date]
    days = max((max(valid_dates) - min(valid_dates)).days + 1, 1) if valid_dates else 1
    replies_per_day = reply_count / days

    dominant_type = ""
    dominant_ratio = 0.0
    if type_breakdown:
        total_count = sum(stats.get("count", 0) for stats in type_breakdown.values())
        if total_count:
            dominant_type, dominant_stats = max(type_breakdown.items(), key=lambda item: item[1].get("count", 0))
            dominant_ratio = dominant_stats.get("count", 0) / total_count

    warnings: list[str] = []
    if totals["deep_ratio"] < 0.45:
        warnings.append("深层动作占比低：不要用点赞判断内容，要追评论、引用、主页点击、关注和收藏。")
    if overpost_days:
        warnings.append("有日期主帖超过 3 条：作者多样性会让同作者后续候选被折扣。")
    if replies_per_day < 20:
        warnings.append("回复杠杆不足：冷启动期建议每天 20-40 条同赛道高质量回复。")
    if dominant_ratio < 0.45:
        warnings.append("内容画像偏散：算法不知道稳定推给哪群人，泛流量要和主轴分仓。")
    if totals["search_ready_posts"] < max(2, len(records) * 0.08):
        warnings.append("搜索长尾不足：主帖里要自然放 Claude、Cursor、X 算法、SOP 等可搜索实体词。")
    if not warnings:
        warnings.append("算法信号没有硬伤；继续把主帖控制在 1-3 条，产能投到高质量回复。")

    return {
        "totals": totals,
        "top_algorithm_posts": scores[:8],
        "low_conversion_posts": [
            item
            for item in scores
            if value(item.record, "impressions") >= 300
            and value(item.record, "profile_clicks") == 0
            and value(item.record, "new_followers") == 0
        ][:5],
        "daily_original_counts": original_counts,
        "overpost_days": overpost_days,
        "reply_count": reply_count,
        "replies_per_day": round(replies_per_day, 1),
        "dominant_type": dominant_type,
        "dominant_ratio": round(dominant_ratio, 4),
        "warnings": warnings,
    }


def format_score_table(items: list[AlgorithmPostScore], limit: int = 8) -> str:
    if not items:
        return "暂无数据。"
    lines = [
        "| 排名 | 算法分 | 深层占比 | 每千曝光分 | 搜索词 | 警告 | 内容 |",
        "|---:|---:|---:|---:|---:|---|---|",
    ]
    for index, item in enumerate(items[:limit], 1):
        text = " ".join(str(getattr(item.record, "text", "")).split())
        if len(text) > 54:
            text = text[:53] + "…"
        lines.append(
            f"| {index} | {item.score} | {item.deep_ratio:.1%} | {item.score_per_1000_imp} | "
            f"{item.search_score} | {item.warning or '-'} | {text} |"
        )
    return "\n".join(lines)


def format_algorithm_report(diagnosis: dict[str, Any]) -> str:
    totals = diagnosis["totals"]
    overpost = diagnosis["overpost_days"]
    warnings = diagnosis["warnings"]
    lines = [
        f"- 估算算法分：{totals['algorithm_score']}",
        f"- 深层动作分：{totals['deep_points']}",
        f"- 浅层点赞分：{totals['shallow_points']}",
        f"- 深层动作占比：{totals['deep_ratio']:.1%}",
        f"- 留存代理分：{totals['dwell_proxy']}",
        f"- 搜索友好主帖数：{totals['search_ready_posts']}",
        f"- 每日回复均值：{diagnosis['replies_per_day']}",
        f"- 主画像类型：{diagnosis['dominant_type'] or '暂无'}（{diagnosis['dominant_ratio']:.1%}）",
        f"- 主帖超过 3 条的日期：{', '.join(f'{day}({count})' for day, count in overpost.items()) if overpost else '无'}",
        "",
        "算法提醒：",
        *[f"- {warning}" for warning in warnings],
        "",
        "高算法分内容：",
        "",
        format_score_table(diagnosis["top_algorithm_posts"]),
    ]
    low = diagnosis.get("low_conversion_posts") or []
    if low:
        lines.extend(["", "曝光有但不转化的内容：", "", format_score_table(low, 5)])
    return "\n".join(lines).strip()


def format_algorithm_prompt(diagnosis: dict[str, Any]) -> str:
    totals = diagnosis["totals"]
    warnings = "; ".join(diagnosis["warnings"])
    return "\n".join(
        [
            f"- 深层动作占比：{totals['deep_ratio']:.1%}",
            f"- 留存代理分：{totals['dwell_proxy']}",
            f"- 搜索友好主帖数：{totals['search_ready_posts']}",
            f"- 每日回复均值：{diagnosis['replies_per_day']}，冷启动目标 20-40 条同赛道高质量回复",
            f"- 主帖超过 3 条的日期：{diagnosis['overpost_days'] or '无'}",
            f"- 主画像类型：{diagnosis['dominant_type'] or '暂无'}，集中度 {diagnosis['dominant_ratio']:.1%}",
            f"- 算法提醒：{warnings}",
            "- 生成内容时优先让读者评论、引用、收藏、点头像、关注、停留；不要追点赞。",
            "- 主帖每天 1-3 条，泛流量可以测，但每周保留 2-3 条垂直精品，避免画像被带偏。",
        ]
    )
