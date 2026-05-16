from __future__ import annotations

import datetime as dt
import html
import json
import math
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


USER_AGENT = "Mozilla/5.0 bridge-system meme scout"

PLATFORM_SOURCES = {
    "weibo": "https://weibo.com/ajax/side/hotSearch",
    "baidu": "https://top.baidu.com/board?tab=realtime",
    "bilibili": "https://api.bilibili.com/x/web-interface/search/square?limit=30",
    "google_news": "https://news.google.com/rss/search",
    "zhihu": "https://www.zhihu.com/api/v3/feed/topstory/hot-lists/total?limit=30&desktop=true",
}

MEME_NEWS_QUERIES = [
    "网络热梗 OR 热梗 OR 年轻人",
    "大学生 热议 OR 打工人 热议 OR 年轻人 热议",
    "AI 工具 吐槽 OR 订阅 涨价 OR 副业 热议",
]

EMOTION_KEYWORDS = [
    ("发疯/抽象", ["离谱", "绷不住", "笑死", "抽象", "发疯", "整活", "破防", "抓马", "魔幻"]),
    ("吐槽", ["回应", "道歉", "争议", "翻车", "塌房", "涨价", "降薪", "裁员", "避雷", "通报"]),
    ("共鸣", ["年轻人", "大学生", "打工人", "普通人", "人生", "生活", "焦虑", "上班", "实习", "早八"]),
    ("反差", ["没想到", "竟然", "一边", "却", "反转", "首次", "创新高", "原来"]),
    ("暧昧/关系", ["恋爱", "分手", "对象", "暧昧", "结婚", "前任", "情侣", "相亲"]),
]

HIGH_RISK_KEYWORDS = [
    "中美",
    "元首",
    "特朗普",
    "警方",
    "通报",
    "死亡",
    "遇难",
    "地震",
    "坠机",
    "战争",
    "外交",
    "政治",
    "涉黄",
    "强奸",
    "自杀",
]

MEDIUM_RISK_KEYWORDS = [
    "道歉",
    "致歉",
    "争议",
    "回应",
    "处罚",
    "举报",
    "维权",
    "塌房",
    "封禁",
    "涨价",
    "刑事",
    "摆拍",
    "事故",
    "盲道",
]


@dataclass
class MemeItem:
    date: str
    platform: str
    rank: int
    topic: str
    url: str = ""
    heat: int = 0
    label: str = ""
    source: str = ""
    emotion: str = "热议"
    risk: str = "低"
    traffic_score: int = 0
    why_it_may_work: str = ""
    rewrite_angles: list[str] = field(default_factory=list)
    platforms_seen: list[str] = field(default_factory=list)


def safe_int(value: Any) -> int:
    text = str(value or "").replace(",", "").strip()
    match = re.search(r"\d+", text)
    return int(match.group(0)) if match else 0


def normalize_topic(value: str) -> str:
    return re.sub(r"[\s#【】\[\]（）()《》“”\"'：:，,。.!！?？]+", "", str(value).lower())


def request_text(url: str, timeout: int = 12, headers: dict[str, str] | None = None) -> str:
    req_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/json,application/xml,text/xml,*/*",
    }
    if headers:
        req_headers.update(headers)
    request = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
    return raw.decode("utf-8", errors="replace")


def request_json(url: str, timeout: int = 12, headers: dict[str, str] | None = None) -> Any:
    return json.loads(request_text(url, timeout=timeout, headers=headers))


def classify_emotion(topic: str) -> str:
    for emotion, keywords in EMOTION_KEYWORDS:
        if any(keyword.lower() in topic.lower() for keyword in keywords):
            return emotion
    return "热议"


def classify_risk(topic: str) -> str:
    lowered = topic.lower()
    if any(keyword.lower() in lowered for keyword in HIGH_RISK_KEYWORDS):
        return "高"
    if any(keyword.lower() in lowered for keyword in MEDIUM_RISK_KEYWORDS):
        return "中"
    return "低"


def rewrite_angles_for(topic: str, emotion: str) -> list[str]:
    angles = ["纯泛流量吐槽版", "大学生日常版", "AI工具版", "搞钱/实习版"]
    if emotion == "暧昧/关系":
        angles.insert(1, "感情暧昧版")
    if any(word in topic for word in ["涨价", "钱", "贵", "工资", "副业"]):
        angles.insert(1, "钱包破防版")
    return list(dict.fromkeys(angles))[:5]


def score_item(item: MemeItem, platform_count: int = 1) -> int:
    rank_score = max(0, 58 - item.rank * 1.6)
    heat_score = min(24, math.log10(max(item.heat, 1) + 1) * 4.5)
    emotion_bonus = {
        "发疯/抽象": 16,
        "吐槽": 14,
        "共鸣": 13,
        "反差": 11,
        "暧昧/关系": 9,
        "热议": 6,
    }.get(item.emotion, 6)
    platform_bonus = max(0, platform_count - 1) * 9
    risk_penalty = {"高": 45, "中": 12, "低": 0}.get(item.risk, 0)
    score = rank_score + heat_score + emotion_bonus + platform_bonus - risk_penalty
    return max(0, min(100, int(round(score))))


def enrich_items(items: list[MemeItem]) -> list[MemeItem]:
    platform_map: dict[str, set[str]] = {}
    for item in items:
        platform_map.setdefault(normalize_topic(item.topic), set()).add(item.platform)

    enriched: list[MemeItem] = []
    seen: set[tuple[str, str]] = set()
    for item in items:
        key = (item.platform, normalize_topic(item.topic))
        if key in seen or not item.topic:
            continue
        seen.add(key)
        item.emotion = classify_emotion(item.topic)
        item.risk = classify_risk(item.topic)
        item.rewrite_angles = rewrite_angles_for(item.topic, item.emotion)
        item.platforms_seen = sorted(platform_map.get(normalize_topic(item.topic), {item.platform}))
        item.traffic_score = score_item(item, len(item.platforms_seen))
        item.why_it_may_work = build_reason(item)
        enriched.append(item)
    return enriched


def build_reason(item: MemeItem) -> str:
    parts = [f"{item.emotion}情绪"]
    if item.rank <= 10:
        parts.append("排名靠前")
    if item.heat:
        parts.append("有热度数值")
    if len(item.platforms_seen) > 1:
        parts.append("多平台重复出现")
    if item.risk != "低":
        parts.append(f"{item.risk}风险，需要二创降风险")
    return "，".join(parts)


def fetch_weibo(limit: int = 30) -> tuple[list[MemeItem], str | None]:
    try:
        data = request_json(
            PLATFORM_SOURCES["weibo"],
            headers={"Accept": "application/json,text/plain,*/*", "Referer": "https://weibo.com/"},
        )
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return [], f"weibo 抓取失败：{exc}"

    rows = (data.get("data") or {}).get("realtime") or []
    today = dt.date.today().isoformat()
    items: list[MemeItem] = []
    for index, row in enumerate(rows[:limit], 1):
        topic = str(row.get("note") or row.get("word") or "").strip()
        if not topic:
            continue
        query = urllib.parse.quote(f"#{topic}#")
        items.append(
            MemeItem(
                date=today,
                platform="weibo",
                rank=safe_int(row.get("realpos")) or index,
                topic=topic,
                url=f"https://s.weibo.com/weibo?q={query}",
                heat=safe_int(row.get("num")),
                label=str(row.get("label_name") or row.get("small_icon_desc") or ""),
                source=PLATFORM_SOURCES["weibo"],
            )
        )
    return items, None


def fetch_baidu(limit: int = 30) -> tuple[list[MemeItem], str | None]:
    try:
        page = request_text(PLATFORM_SOURCES["baidu"])
    except (OSError, urllib.error.URLError, TimeoutError) as exc:
        return [], f"baidu 抓取失败：{exc}"

    match = re.search(r"<!--s-data:(.*?)-->", page, flags=re.S)
    if not match:
        return [], "baidu 抓取失败：没有找到热榜数据块"
    try:
        data = json.loads(html.unescape(match.group(1)))
    except json.JSONDecodeError as exc:
        return [], f"baidu 抓取失败：热榜 JSON 解析失败 {exc}"

    cards = ((data.get("data") or {}).get("cards") or [])
    rows = []
    for card in cards:
        if card.get("component") == "hotList":
            rows = card.get("content") or []
            break

    today = dt.date.today().isoformat()
    items: list[MemeItem] = []
    for index, row in enumerate(rows[:limit], 1):
        topic = str(row.get("word") or row.get("query") or "").strip()
        if not topic:
            continue
        items.append(
            MemeItem(
                date=today,
                platform="baidu",
                rank=index,
                topic=topic,
                url=str(row.get("rawUrl") or row.get("url") or ""),
                heat=safe_int(row.get("hotScore")),
                label=str(row.get("hotTag") or ""),
                source=PLATFORM_SOURCES["baidu"],
            )
        )
    return items, None


def fetch_bilibili(limit: int = 30) -> tuple[list[MemeItem], str | None]:
    try:
        data = request_json(
            PLATFORM_SOURCES["bilibili"],
            headers={"Accept": "application/json,text/plain,*/*", "Referer": "https://www.bilibili.com/"},
        )
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return [], f"bilibili 抓取失败：{exc}"

    rows = (((data.get("data") or {}).get("trending") or {}).get("list") or [])
    today = dt.date.today().isoformat()
    items: list[MemeItem] = []
    for index, row in enumerate(rows[:limit], 1):
        topic = str(row.get("show_name") or row.get("keyword") or "").strip()
        if not topic:
            continue
        items.append(
            MemeItem(
                date=today,
                platform="bilibili",
                rank=index,
                topic=topic,
                url=f"https://search.bilibili.com/all?keyword={urllib.parse.quote(topic)}",
                heat=safe_int(row.get("heat_score")),
                label=str(row.get("word_type") or ""),
                source=PLATFORM_SOURCES["bilibili"],
            )
        )
    return items, None


def fetch_google_news(limit: int = 30) -> tuple[list[MemeItem], str | None]:
    today = dt.date.today().isoformat()
    items: list[MemeItem] = []
    warnings: list[str] = []
    for query in MEME_NEWS_QUERIES:
        params = urllib.parse.urlencode({"q": query, "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-Hans"})
        url = f"{PLATFORM_SOURCES['google_news']}?{params}"
        try:
            xml_text = request_text(url, headers={"Accept": "application/rss+xml, application/xml, text/xml"})
            root = ET.fromstring(xml_text)
        except (OSError, urllib.error.URLError, TimeoutError, ET.ParseError) as exc:
            warnings.append(f"google_news 查询失败：{query} | {exc}")
            continue
        for item in root.findall(".//item"):
            title_node = item.find("title")
            link_node = item.find("link")
            if title_node is None or not title_node.text:
                continue
            title = re.sub(r"\s+", " ", html.unescape(title_node.text)).strip()
            title = re.sub(r" - [^-]+$", "", title).strip()
            if not title:
                continue
            items.append(
                MemeItem(
                    date=today,
                    platform="google_news",
                    rank=len(items) + 1,
                    topic=title,
                    url=link_node.text.strip() if link_node is not None and link_node.text else url,
                    heat=0,
                    label=query,
                    source=url,
                )
            )
            if len(items) >= limit:
                break
        if len(items) >= limit:
            break
    return items[:limit], "; ".join(warnings) if warnings else None


def fetch_zhihu(limit: int = 30) -> tuple[list[MemeItem], str | None]:
    try:
        data = request_json(
            PLATFORM_SOURCES["zhihu"],
            timeout=8,
            headers={"Accept": "application/json,text/plain,*/*", "Referer": "https://www.zhihu.com/hot"},
        )
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return [], f"zhihu 抓取失败：{exc}"

    rows = data.get("data") or []
    today = dt.date.today().isoformat()
    items: list[MemeItem] = []
    for index, row in enumerate(rows[:limit], 1):
        target = row.get("target") or {}
        topic = str(target.get("title") or row.get("title") or "").strip()
        if not topic:
            continue
        url = str(target.get("url") or row.get("link") or "https://www.zhihu.com/hot")
        items.append(
            MemeItem(
                date=today,
                platform="zhihu",
                rank=index,
                topic=topic,
                url=url,
                heat=safe_int(row.get("detail_text")),
                label=str(row.get("detail_text") or ""),
                source=PLATFORM_SOURCES["zhihu"],
            )
        )
    return items, None


def select_memes(items: list[MemeItem], limit: int = 20) -> list[MemeItem]:
    low_and_medium = [item for item in items if item.risk != "高"]
    pool = low_and_medium or items
    return sorted(pool, key=lambda item: (item.traffic_score, -item.rank), reverse=True)[:limit]


def write_json(path: Path, items: list[MemeItem]) -> None:
    path.write_text(json.dumps([asdict(item) for item in items], ensure_ascii=False, indent=2), encoding="utf-8")


def item_line(item: MemeItem) -> str:
    heat = f" | 热度 {item.heat}" if item.heat else ""
    return (
        f"- {item.platform} #{item.rank} | score {item.traffic_score} | {item.risk}风险 | "
        f"{item.emotion}{heat} | {item.topic}"
    )


def write_markdown(path: Path, title: str, items: list[MemeItem], warnings: list[str]) -> None:
    lines = [
        f"# {title}",
        "",
        f"- 生成时间：{dt.datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"- 条目数：{len(items)}",
        "",
    ]
    if warnings:
        lines.extend(["## 抓取提醒", "", *[f"- {warning}" for warning in warnings], ""])
    for item in items:
        lines.extend(
            [
                f"## {item.platform} #{item.rank}：{item.topic}",
                "",
                f"- 流量分：{item.traffic_score}",
                f"- 情绪：{item.emotion}",
                f"- 风险：{item.risk}",
                f"- 热度：{item.heat or '-'}",
                f"- 理由：{item.why_it_may_work}",
                f"- 二创角度：{' / '.join(item.rewrite_angles)}",
                f"- 来源：{item.url or item.source}",
                "",
            ]
        )
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")


def fetch_meme_radar(output_root: Path, per_platform_limit: int = 30, selected_limit: int = 20) -> dict[str, Any]:
    today = dt.date.today().isoformat()
    day_dir = output_root / today
    day_dir.mkdir(parents=True, exist_ok=True)

    fetchers = {
        "weibo": fetch_weibo,
        "baidu": fetch_baidu,
        "bilibili": fetch_bilibili,
        "google_news": fetch_google_news,
        "zhihu": fetch_zhihu,
    }

    all_items: list[MemeItem] = []
    warnings: list[str] = []
    platform_files: dict[str, str] = {}

    for platform, fetcher in fetchers.items():
        items, warning = fetcher(per_platform_limit)
        if warning:
            warnings.append(warning)
            print(f"[warn] {warning}", file=sys.stderr)
        all_items.extend(items)
        platform_path = day_dir / f"{platform}.json"
        platform_files[platform] = str(platform_path)
        write_json(platform_path, enrich_items(items))

    all_items = enrich_items(all_items)
    selected = select_memes(all_items, selected_limit)

    all_json_path = day_dir / "all_memes.json"
    selected_json_path = day_dir / "selected_memes.json"
    all_md_path = day_dir / "all_memes.md"
    selected_md_path = day_dir / "selected_memes.md"
    write_json(all_json_path, all_items)
    write_json(selected_json_path, selected)
    write_markdown(all_md_path, "泛流量雷达全量抓取", sorted(all_items, key=lambda item: item.traffic_score, reverse=True), warnings)
    write_markdown(selected_md_path, "泛流量精选弹药库", selected, warnings)

    latest_dir = output_root / "latest"
    latest_dir.mkdir(parents=True, exist_ok=True)
    write_json(latest_dir / "selected_memes.json", selected)
    write_markdown(latest_dir / "selected_memes.md", "泛流量精选弹药库", selected, warnings)

    return {
        "date": today,
        "day_dir": str(day_dir),
        "platform_files": platform_files,
        "all_count": len(all_items),
        "selected_count": len(selected),
        "selected": [asdict(item) for item in selected],
        "all_json": str(all_json_path),
        "selected_json": str(selected_json_path),
        "all_markdown": str(all_md_path),
        "selected_markdown": str(selected_md_path),
        "warnings": warnings,
        "sources": PLATFORM_SOURCES,
    }


def format_memes_for_prompt(result: dict[str, Any] | None, limit: int = 12) -> str:
    if not result:
        return ""
    selected = result.get("selected") or []
    lines = [
        f"泛流量抓取日期：{result.get('date')}",
        f"保存目录：{result.get('day_dir')}",
        "",
    ]
    for item in selected[:limit]:
        angles = " / ".join(item.get("rewrite_angles") or [])
        lines.append(
            f"- {item.get('platform')} #{item.get('rank')} | score {item.get('traffic_score')} | "
            f"{item.get('risk')}风险 | {item.get('emotion')} | {item.get('topic')} | 二创角度：{angles}"
        )
    return "\n".join(lines).strip()


def format_memes_for_report(result: dict[str, Any] | None, limit: int = 15) -> str:
    if not result:
        return "未启用泛流量雷达。运行时加 `--auto-memes` 可抓取并保存。"
    selected = result.get("selected") or []
    lines = [
        f"- 抓取日期：{result.get('date')}",
        f"- 保存目录：`{result.get('day_dir')}`",
        f"- 全量条目：{result.get('all_count')}",
        f"- 精选条目：{result.get('selected_count')}",
        f"- 精选文件：`{result.get('selected_markdown')}`",
        "",
        "| 排名 | 平台 | 流量分 | 风险 | 情绪 | 话题 |",
        "|---:|---|---:|---|---|---|",
    ]
    for index, item in enumerate(selected[:limit], 1):
        lines.append(
            f"| {index} | {item.get('platform')} #{item.get('rank')} | {item.get('traffic_score')} | "
            f"{item.get('risk')} | {item.get('emotion')} | {item.get('topic')} |"
        )
    warnings = result.get("warnings") or []
    if warnings:
        lines.extend(["", "抓取提醒：", *[f"- {warning}" for warning in warnings]])
    return "\n".join(lines).strip()


if __name__ == "__main__":
    root = Path(__file__).resolve().parent / "trends" / "memes"
    result = fetch_meme_radar(root)
    print(json.dumps({"day_dir": result["day_dir"], "selected_count": result["selected_count"]}, ensure_ascii=False, indent=2))
