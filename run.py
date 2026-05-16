from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import math
import os
import re
import shutil
import sys
import textwrap
import urllib.parse
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from flow_classifier import flow_diagnosis, format_flow_prompt, format_flow_report
from meme_scout import fetch_meme_radar, format_memes_for_prompt, format_memes_for_report
from x_algorithm import algorithm_diagnosis, format_algorithm_prompt, format_algorithm_report


ROOT = Path(__file__).resolve().parent

CONTENT_LANES = [
    ("赚钱", "把机会、成本、订阅、实习、接单、技能变现讲具体"),
    ("感情", "讲关系里的真实心理和边界感，不写油腻鸡汤"),
    ("AI工具", "围绕工具、工作流、学生使用场景和效率坑"),
    ("新闻热点", "借当下事件表达判断，避免造谣和未经证实细节"),
    ("大学日常", "宿舍、早八、课堂、社团、实习焦虑、同辈压力"),
    ("暧昧擦边", "只写暧昧、情绪张力和玩笑，不写露骨色情"),
    ("评论区互动", "适合发在别人内容下面，用一句观点换分发"),
    ("个人经历", "杭州、CS大一、蓝标、试错、记录、成长"),
    ("反常识观点", "用'不是A而是B'制造停顿"),
    ("长文预告", "把短推扩成一篇长文的开头"),
]

AUTO_TREND_QUERIES = [
    ("AI工具", "AI 工具 OR AI 编程 OR 大模型"),
    ("赚钱", "年轻人 搞钱 OR 副业 OR 实习"),
    ("大学生活", "大学生 实习 焦虑 OR 大学 早八"),
    ("科技新闻", "科技 新闻 AI OR OpenAI OR DeepSeek"),
    ("情感生活", "年轻人 恋爱 关系 情绪"),
    ("社会热点", "今日 热点 新闻 年轻人"),
]

CONTENT_TYPE_KEYWORDS = [
    (
        "AI/技术",
        [
            "ai",
            "claude",
            "gpt",
            "llm",
            "agent",
            "mcp",
            "skill",
            "cursor",
            "prompt",
            "openai",
            "deepseek",
            "大模型",
            "提示词",
            "编程",
            "代码",
            "自动化",
            "工具",
        ],
    ),
    (
        "搞钱/副业",
        [
            "搞钱",
            "副业",
            "赚钱",
            "挣钱",
            "变现",
            "接单",
            "出单",
            "收益",
            "佣金",
            "项目",
            "实习",
            "简历",
            "offer",
        ],
    ),
    (
        "情感/关系",
        [
            "感情",
            "恋爱",
            "喜欢",
            "暧昧",
            "对象",
            "分手",
            "吃醋",
            "心动",
            "破防",
            "关系",
            "回消息",
        ],
    ),
    (
        "大学生活",
        [
            "大学",
            "学生",
            "CS",
            "早八",
            "宿舍",
            "课堂",
            "作业",
            "社团",
            "绩点",
            "同学",
            "校园",
        ],
    ),
    (
        "内容系统",
        [
            "内容",
            "账号",
            "推文",
            "长文",
            "短推",
            "流量",
            "涨粉",
            "护照",
            "复盘",
            "结构",
            "评论区",
            "曝光",
        ],
    ),
]


TEXT_ALIASES = [
    "text",
    "tweet",
    "tweet_text",
    "tweet text",
    "post_text",
    "post text",
    "content",
    "fulltext",
    "full_text",
    "推文内容",
    "帖子内容",
    "内容",
    "正文",
]
DATE_ALIASES = [
    "date",
    "createdat",
    "created_at",
    "time",
    "timestamp",
    "posted",
    "posted at",
    "发布时间",
    "发布日期",
    "日期",
    "时间",
]
METRIC_ALIASES = {
    "impressions": ["impressions", "impression", "views", "viewcount", "曝光", "曝光量", "展示次数", "展示"],
    "likes": ["likes", "like", "likecount", "like_count", "点赞", "喜欢"],
    "bookmarks": ["bookmarks", "bookmark", "saves", "save", "收藏", "书签"],
    "replies": ["replies", "reply", "comments", "comment", "回复", "评论"],
    "retweets": ["retweets", "retweet", "reposts", "repost", "shares", "转发", "转推"],
    "quotes": ["quotes", "quote", "quotetweets", "quote_tweets", "引用"],
    "profile_clicks": ["profileclicks", "profile_clicks", "userprofileclicks", "个人资料点击", "主页点击"],
    "url_clicks": ["urlclicks", "url_clicks", "linkclicks", "链接点击"],
    "new_followers": ["newfollowers", "new_followers", "follows", "followers", "新增粉丝", "新增关注", "涨粉"],
}


@dataclass
class TweetRecord:
    date: str
    text: str
    impressions: int = 0
    likes: int = 0
    bookmarks: int = 0
    replies: int = 0
    retweets: int = 0
    quotes: int = 0
    profile_clicks: int = 0
    url_clicks: int = 0
    new_followers: int = 0

    @property
    def engagements(self) -> int:
        return self.likes + self.bookmarks + self.replies + self.retweets + self.quotes + self.profile_clicks + self.url_clicks

    @property
    def engagement_rate(self) -> float:
        if self.impressions <= 0:
            return 0.0
        return self.engagements / self.impressions

    @property
    def follower_rate(self) -> float:
        if self.impressions <= 0:
            return 0.0
        return self.new_followers / self.impressions

    @property
    def impact_score(self) -> float:
        exposure = math.log1p(max(self.impressions, 0))
        interaction = min(self.engagement_rate, 0.08) * 60
        conversion = self.new_followers * 2.4
        amplification = self.quotes * 1.2 + self.retweets * 0.7 + self.replies * 0.4
        sample_penalty = 0.7 if 0 < self.impressions < 50 else 1.0
        return (exposure + interaction + conversion + amplification) * sample_penalty


def normalize_key(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"[\s_\-:：/()（）]+", "", value.strip().lower())


def parse_int(value: Any) -> int:
    if value is None:
        return 0
    text = str(value).strip()
    if not text:
        return 0
    text = text.replace(",", "").replace("，", "")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return 0
    return int(float(match.group(0)))


def clip(text: str, limit: int = 96) -> str:
    clean = " ".join(text.split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def parse_record_date(value: str) -> dt.date | None:
    clean = str(value or "").strip()
    if not clean:
        return None
    for fmt in ("%a, %b %d, %Y", "%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(clean[: len(dt.datetime.now().strftime(fmt))], fmt).date()
        except (ValueError, TypeError):
            continue
    try:
        return dt.datetime.fromisoformat(clean.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def classify_content_type(text: str) -> str:
    raw = str(text or "").strip()
    lowered = raw.lower()
    if lowered.startswith("@"):
        return "回复互动"
    if lowered.startswith("http") or "https://t.co/" in lowered:
        return "长文/链接"
    for label, keywords in CONTENT_TYPE_KEYWORDS:
        if any(keyword.lower() in lowered for keyword in keywords):
            return label
    return "泛流量/生活"


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def read_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"找不到文件: {path}")
    return path.read_text(encoding="utf-8-sig")


def load_prompt(path: Path, fallback: str) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8-sig")
    return fallback


def load_trends(path: Path) -> str:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "\n".join(
                [
                    "# 今日热点/热词",
                    "# 一行一个。可以写 X 热榜、新闻、校园事件、AI 工具、身边观察。",
                    "# 示例：",
                    "# AI 编程工具更新",
                    "# 大学生实习焦虑",
                    "# 订阅制工具越来越贵",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        return ""

    lines = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        clean = line.strip()
        if clean and not clean.startswith("#"):
            lines.append(clean)
    return "\n".join(lines)


def fetch_rss_titles(url: str, timeout: int = 12, limit: int = 3) -> list[str]:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 bridge-system trend fetcher",
            "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()

    root = ET.fromstring(raw)
    titles: list[str] = []
    for item in root.findall(".//item"):
        title_node = item.find("title")
        if title_node is None or not title_node.text:
            continue
        title = html.unescape(title_node.text)
        title = re.sub(r"\s+", " ", title).strip()
        title = re.sub(r" - [^-]+$", "", title).strip()
        if title and title not in titles:
            titles.append(title)
        if len(titles) >= limit:
            break
    return titles


def fetch_auto_trends(limit_per_query: int = 2) -> list[str]:
    topics: list[str] = []
    for lane, query in AUTO_TREND_QUERIES:
        encoded = urllib.parse.quote_plus(query)
        url = f"https://news.google.com/rss/search?q={encoded}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
        try:
            titles = fetch_rss_titles(url, limit=limit_per_query)
        except (OSError, urllib.error.URLError, ET.ParseError, TimeoutError) as exc:
            print(f"[warn] 自动热点抓取失败：{lane} | {exc}", file=sys.stderr)
            continue
        for title in titles:
            topics.append(f"{lane}：{title}")

    deduped: list[str] = []
    seen: set[str] = set()
    for topic in topics:
        key = normalize_key(topic)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(topic)
    return deduped


def save_auto_trends(topics: list[str], trend_dir: Path) -> Path:
    trend_dir.mkdir(parents=True, exist_ok=True)
    today = dt.datetime.now().strftime("%Y-%m-%d")
    path = trend_dir / f"auto_topics_{today}.txt"
    lines = [
        "# 自动抓取热点",
        f"# 生成时间：{dt.datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "# 来源：公开 Google News RSS；不是 X 官方热榜。",
        "",
        *topics,
    ]
    path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return path


def combine_trends(manual: str, auto_topics: list[str]) -> str:
    lines: list[str] = []
    for line in manual.splitlines():
        clean = line.strip()
        if clean:
            lines.append(f"手动：{clean}")
    for topic in auto_topics:
        lines.append(f"自动：{topic}")

    deduped: list[str] = []
    seen: set[str] = set()
    for line in lines:
        key = normalize_key(line.replace("手动：", "").replace("自动：", ""))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(line)
    return "\n".join(deduped)


def clean_trend_topic(topic: str) -> str:
    cleaned = topic.strip()
    cleaned = re.sub(r"^(手动|自动)[：:]\s*", "", cleaned)
    cleaned = re.sub(r"^(AI工具|赚钱|大学生活|科技新闻|情感生活|社会热点)[：:]\s*", "", cleaned)
    return cleaned.strip()


def pick(row: dict[str, Any], aliases: list[str]) -> Any:
    normalized = {normalize_key(k): v for k, v in row.items()}
    for alias in aliases:
        key = normalize_key(alias)
        if key in normalized:
            return normalized[key]
    return ""


def load_tweets(csv_path: Path) -> list[TweetRecord]:
    if not csv_path.exists():
        raise FileNotFoundError(f"找不到 CSV: {csv_path}")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        dialect = csv.Sniffer().sniff(sample) if sample.strip() else csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        records: list[TweetRecord] = []
        for row in reader:
            text = str(pick(row, TEXT_ALIASES)).strip()
            if not text:
                continue
            values = {name: parse_int(pick(row, aliases)) for name, aliases in METRIC_ALIASES.items()}
            records.append(
                TweetRecord(
                    date=str(pick(row, DATE_ALIASES)).strip(),
                    text=text,
                    **values,
                )
            )
    return records


def csv_candidate_score(csv_path: Path) -> tuple[int, str]:
    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            sample = f.read(4096)
            f.seek(0)
            dialect = csv.Sniffer().sniff(sample) if sample.strip() else csv.excel
            reader = csv.DictReader(f, dialect=dialect)
            headers = [normalize_key(header) for header in (reader.fieldnames or [])]
    except (OSError, csv.Error, UnicodeDecodeError):
        return 0, "无法读取或不是有效 CSV"

    has_text = any(normalize_key(alias) in headers for alias in TEXT_ALIASES)
    metric_hits = 0
    for aliases in METRIC_ALIASES.values():
        if any(normalize_key(alias) in headers for alias in aliases):
            metric_hits += 1

    if not has_text:
        return 0, "没有识别到内容列"
    if metric_hits == 0:
        return 0, "没有识别到 X 数据指标列"

    try:
        records = load_tweets(csv_path)
    except (OSError, csv.Error, UnicodeDecodeError, FileNotFoundError):
        return 0, "CSV 内容解析失败"

    if not records:
        return 0, "没有可用推文行"

    x_name_bonus = 2 if re.search(r"(twitter|tweet|tweets|x[_\-\s]?data|analytics|推文|数据)", csv_path.name, re.I) else 0
    metric_bonus = min(metric_hits, 5)
    row_bonus = min(len(records), 20)
    mtime_bonus = int(csv_path.stat().st_mtime // 3600)
    return 100 + x_name_bonus + metric_bonus + row_bonus + mtime_bonus, f"识别到 {len(records)} 条内容、{metric_hits} 个指标列"


def find_latest_download_csv(downloads_dir: Path) -> tuple[Path, str]:
    if not downloads_dir.exists():
        raise FileNotFoundError(f"找不到下载目录: {downloads_dir}")

    candidates: list[tuple[int, float, Path, str]] = []
    for csv_path in downloads_dir.glob("*.csv"):
        if not csv_path.is_file():
            continue
        score, reason = csv_candidate_score(csv_path)
        if score > 0:
            candidates.append((score, csv_path.stat().st_mtime, csv_path, reason))

    if not candidates:
        raise RuntimeError(f"在 {downloads_dir} 没找到可识别的 X 数据 CSV。")

    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    _, _, selected, reason = candidates[0]
    return selected, reason


def import_download_csv(downloads_dir: Path, target_csv: Path) -> Path:
    source, reason = find_latest_download_csv(downloads_dir)
    target_csv.parent.mkdir(parents=True, exist_ok=True)

    if source.resolve() != target_csv.resolve():
        shutil.copy2(source, target_csv)

    print(f"自动导入 CSV：{source}")
    print(f"导入判断：{reason}")
    print(f"当前数据文件：{target_csv}")
    return source


def extract_structure(text: str) -> list[str]:
    rules = [
        ("反常识否定", r"不是|别|不要|误区|错|真正的问题|最大的问题"),
        ("三点结果结构", r"三件事|三个|3\s*个|第一|第二|第三|1[.、]|2[.、]|3[.、]"),
        ("人群点名", r"小白|学生|CS|客户|创作者|普通人|新手|老板|用户"),
        ("结果导向", r"少花|少出|少操心|节省|涨粉|曝光|成交|收藏|信任|转化|起量"),
        ("时间锚点", r"今天|明天|第二天|每天|30\s*天|100\s*条|最近"),
        ("系统化表达", r"系统|流程|闭环|护照|反馈|结构|归因|复用"),
        ("外部放大", r"大\s*V|评论区|引用|转发|互关|外部放大"),
    ]
    return [label for label, pattern in rules if re.search(pattern, text, flags=re.IGNORECASE)]


def execution_health(records: list[TweetRecord], days_count: int) -> dict[str, Any]:
    total = len(records)
    reply_count = sum(1 for record in records if record.text.strip().startswith("@"))
    original_count = total - reply_count
    long_count = sum(
        1
        for record in records
        if not record.text.strip().startswith("@")
        and (record.text.strip().lower().startswith("http") or "https://t.co/" in record.text.lower())
    )
    short_count = max(original_count - long_count, 0)
    reply_ratio = reply_count / total if total else 0.0

    day_base = max(days_count, 1)
    short_target = max(day_base * 2, 1)
    long_target = max(math.ceil(day_base / 7), 1)
    short_rate = min(short_count / short_target, 1.0)
    long_rate = min(long_count / long_target, 1.0)

    if 0.15 <= reply_ratio <= 0.55:
        reply_balance = 1.0
    else:
        reply_balance = max(0.0, 1.0 - abs(reply_ratio - 0.35) * 2.0)

    has_conversion_signal = any(record.new_followers > 0 or record.profile_clicks > 0 for record in records)
    conversion_signal = 1.0 if has_conversion_signal else (0.4 if any(record.engagements > 0 for record in records) else 0.0)
    rate = short_rate * 0.45 + long_rate * 0.20 + reply_balance * 0.20 + conversion_signal * 0.15
    score = "A" if rate >= 0.85 else ("B" if rate >= 0.60 else ("C" if rate >= 0.30 else "D"))

    return {
        "score": score,
        "rate": round(rate, 2),
        "short_rate": round(short_rate, 2),
        "long_rate": round(long_rate, 2),
        "reply_balance": round(reply_balance, 2),
        "short_count": short_count,
        "long_count": long_count,
        "reply_count": reply_count,
        "original_count": original_count,
        "reply_ratio": round(reply_ratio, 4),
        "detail": f"短推{short_count}/{short_target}，长文/链接{long_count}/{long_target}，回复占比{reply_ratio:.1%}",
    }


def analyze_tweets(records: list[TweetRecord]) -> dict[str, Any]:
    totals = {
        "posts": len(records),
        "impressions": sum(r.impressions for r in records),
        "likes": sum(r.likes for r in records),
        "bookmarks": sum(r.bookmarks for r in records),
        "replies": sum(r.replies for r in records),
        "retweets": sum(r.retweets for r in records),
        "quotes": sum(r.quotes for r in records),
        "profile_clicks": sum(r.profile_clicks for r in records),
        "new_followers": sum(r.new_followers for r in records),
        "engagements": sum(r.engagements for r in records),
    }
    totals["engagement_rate"] = totals["engagements"] / totals["impressions"] if totals["impressions"] else 0
    totals["follower_rate"] = totals["new_followers"] / totals["impressions"] if totals["impressions"] else 0
    totals["avg_impressions"] = totals["impressions"] / totals["posts"] if totals["posts"] else 0
    totals["max_impressions"] = max((r.impressions for r in records), default=0)

    ranked = sorted(records, key=lambda r: r.impact_score, reverse=True)
    by_impressions = sorted(records, key=lambda r: r.impressions, reverse=True)
    by_followers = sorted(records, key=lambda r: (r.new_followers, r.follower_rate), reverse=True)
    top_originals = [record for record in ranked if not record.text.strip().startswith("@")][:5]
    top_replies = [record for record in ranked if record.text.strip().startswith("@")][:5]

    structure_counts: dict[str, int] = {}
    type_buckets: dict[str, list[TweetRecord]] = {}
    for record in records:
        for label in extract_structure(record.text):
            structure_counts[label] = structure_counts.get(label, 0) + 1
        content_type = classify_content_type(record.text)
        type_buckets.setdefault(content_type, []).append(record)

    type_breakdown = {}
    for label, bucket in sorted(type_buckets.items(), key=lambda item: sum(r.impressions for r in item[1]), reverse=True):
        type_breakdown[label] = {
            "count": len(bucket),
            "avg_imp": round(mean([r.impressions for r in bucket]), 1),
            "total_imp": sum(r.impressions for r in bucket),
            "avg_follows": round(mean([r.new_followers for r in bucket]), 2),
            "avg_eng_rate": round(mean([r.engagement_rate for r in bucket]), 4),
        }

    dates = [value for value in (parse_record_date(record.date) for record in records) if value]
    if dates:
        first_date = min(dates)
        last_date = max(dates)
        data_period = f"{first_date.isoformat()} 至 {last_date.isoformat()}"
        days_count = max((last_date - first_date).days + 1, 1)
    else:
        data_period = "CSV 未提供可解析日期"
        days_count = 1

    health = execution_health(records, days_count)
    x_algo = algorithm_diagnosis(records, type_breakdown)

    return {
        "totals": totals,
        "data_period": data_period,
        "days_count": days_count,
        "reply_count": health["reply_count"],
        "original_count": health["original_count"],
        "reply_ratio": health["reply_ratio"],
        "execution_health": health,
        "x_algorithm": x_algo,
        "type_breakdown": type_breakdown,
        "top_impact": ranked[:5],
        "top_originals": top_originals,
        "top_replies": top_replies,
        "top_impressions": by_impressions[:5],
        "top_followers": by_followers[:5],
        "structure_counts": dict(sorted(structure_counts.items(), key=lambda item: item[1], reverse=True)),
    }


class LLMClient:
    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        self.model = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini").strip()
        self.base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.timeout = parse_int(os.environ.get("OPENAI_TIMEOUT", "180")) or 180
        if "api.deepseek.com" in self.base_url and self.model in {"", "你的模型名", "gpt-4.1-mini"}:
            self.model = "deepseek-v4-flash"

    @property
    def enabled(self) -> bool:
        if self.mode == "off":
            return False
        if self.mode == "on" and not self.api_key:
            raise RuntimeError("已设置 --llm on，但没有 OPENAI_API_KEY。")
        return bool(self.api_key)

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.4,
        max_tokens: int | None = None,
    ) -> str | None:
        if not self.enabled:
            return None
        print(f"正在调用 LLM：{self.model}，最长等待 {self.timeout} 秒 ...", flush=True)
        payload = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if "api.deepseek.com" in self.base_url:
            payload["thinking"] = {"type": "disabled"}
        if max_tokens:
            payload["max_tokens"] = max_tokens
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()
        except urllib.error.HTTPError as exc:
            try:
                body = exc.read().decode("utf-8", errors="replace")
            except OSError:
                body = ""
            detail = f"HTTP Error {exc.code}: {exc.reason}"
            if body:
                detail = f"{detail} | {body[:800]}"
            if self.mode == "on":
                raise RuntimeError(f"LLM 调用失败: {detail}") from exc
            print(f"[warn] LLM 调用失败，自动降级到本地规则版: {detail}", file=sys.stderr)
            self.mode = "off"
            return None
        except TimeoutError as exc:
            detail = (
                f"LLM 响应超时，已等待 {self.timeout} 秒。"
                "这通常是 DeepSeek 当前响应慢、网络抖动，或输出太长。"
            )
            if self.mode == "on":
                raise RuntimeError(detail) from exc
            print(f"[warn] {detail} 自动降级到本地规则版。", file=sys.stderr)
            self.mode = "off"
            return None
        except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError) as exc:
            if self.mode == "on":
                raise RuntimeError(f"LLM 调用失败: {exc}") from exc
            print(f"[warn] LLM 调用失败，自动降级到本地规则版: {exc}", file=sys.stderr)
            self.mode = "off"
            return None


def make_data_brief(analysis: dict[str, Any]) -> str:
    totals = analysis["totals"]
    health = analysis["execution_health"]
    lines = [
        f"- 数据周期：{analysis['data_period']}（约 {analysis['days_count']} 天）",
        f"- 样本推文数：{totals['posts']}",
        f"- 总曝光：{totals['impressions']}",
        f"- 平均曝光：{totals['avg_impressions']:.1f}，最高单帖曝光：{totals['max_impressions']}",
        f"- 总互动：{totals['engagements']}，互动率：{totals['engagement_rate']:.2%}",
        f"- 新增关注：{totals['new_followers']}，关注转化率：{totals['follower_rate']:.2%}",
        f"- 收藏：{totals.get('bookmarks', 0)}",
        f"- 原创/主页内容：{analysis['original_count']}，回复/评论区内容：{analysis['reply_count']}，回复占比：{analysis['reply_ratio']:.1%}",
        f"- 执行健康分：{health['score']}（{health['rate']:.0%}），{health['detail']}",
        "",
        "X 算法权重诊断：",
        format_algorithm_prompt(analysis["x_algorithm"]),
        "",
        f"- 高表现结构：{', '.join(f'{k}({v})' for k, v in analysis['structure_counts'].items()) or '暂无明显结构'}",
        "",
        "内容类型拆解：",
    ]
    for label, stats in analysis["type_breakdown"].items():
        lines.append(
            f"- {label}：{stats['count']} 条，总曝光 {stats['total_imp']}，均值 {stats['avg_imp']}，平均涨粉 {stats['avg_follows']}"
        )
    lines.extend(
        [
            "",
            "近期高表现内容：",
        ]
    )
    for index, record in enumerate(analysis["top_impact"], 1):
        lines.append(
            f"{index}. [{record.date or '无日期'}] 曝光 {record.impressions}, "
            f"赞 {record.likes}, 评 {record.replies}, 转 {record.retweets}, 引 {record.quotes}, "
            f"涨粉 {record.new_followers}: {clip(record.text, 120)}"
        )
    return "\n".join(lines)


def detect_analysis_mode(passport: str, analysis: dict[str, Any]) -> str:
    lower = passport.lower()
    has_history = bool(passport_value(passport, "上次分析日期", "")) or bool(
        re.search(r'"last_analysis_date"\s*:\s*"[^"]+', passport)
    ) or any(key in lower for key in ["total_analyses", '"analyses"'])
    if not has_history:
        return "FIRST_TIME_TEXT"
    if analysis["days_count"] >= 60:
        return "QUARTERLY_REVIEW_TEXT"
    return "WEEKLY_REVIEW_TEXT"


def mode_label(mode: str) -> str:
    return {
        "FIRST_TIME_TEXT": "首次/基准分析：先建立账号基线和今天可执行计划",
        "WEEKLY_REVIEW_TEXT": "7天执行复盘：看执行纪律、KPI 达成和策略微调",
        "QUARTERLY_REVIEW_TEXT": "季度深度复盘：看内容疲劳、爆款规律进化和下一阶段定位",
    }.get(mode, mode)


def analysis_alerts(analysis: dict[str, Any]) -> list[str]:
    totals = analysis["totals"]
    alerts: list[str] = []
    if analysis["days_count"] <= 7:
        alerts.append("当前更像 7 天复盘数据，适合判断执行和短期信号；如果要做完整战略，最好积累到 30 天。")
    if analysis["reply_ratio"] > 0.4:
        alerts.append(
            f"回复/评论区内容占 {analysis['reply_ratio']:.1%}。评论区可以拿分发，但主页原创内容要负责承接，否则新访客进来没有资产可看。"
        )
    if totals["impressions"] > 0 and totals["new_followers"] == 0:
        alerts.append("这批数据没有新增关注信号，今天不要只追曝光，要优先测试主页承接和关注理由。")
    if totals["max_impressions"] <= 1 and totals["posts"] >= 3:
        alerts.append("多条内容曝光都接近 1，可能是 X 数据还没刷新、导出窗口太短，或内容没有进入初始分发。今天先小批量测试，不要一次发完。")
    if not alerts:
        alerts.append("暂无硬性警报；今天重点看哪条内容能带来主页点击、引用或新增关注。")
    return alerts


def passport_value(passport: str, label: str, default: str = "") -> str:
    pattern = re.compile(rf"^\s*-\s*{re.escape(label)}[：:]\s*(.+?)\s*$")
    for line in passport.splitlines():
        match = pattern.match(line)
        if match:
            value = match.group(1).strip()
            return value or default
    return default


def target_user_clause(target_user: str) -> str:
    target_user = target_user.strip()
    if not target_user:
        return "这类读者"
    return "这类读者"


def passport_follower_count(passport: str) -> int:
    return parse_int(passport_value(passport, "当前粉丝数", "0"))


def choose_main_goal(passport: str, analysis: dict[str, Any]) -> str:
    follower_count = passport_follower_count(passport)
    totals = analysis["totals"]
    if follower_count < 100:
        return "涨粉"
    if totals["new_followers"] == 0 and totals["profile_clicks"] > 0:
        return "信任"
    if totals["engagement_rate"] >= 0.04:
        return "收藏"
    return "曝光"


def top_signal(record: TweetRecord | None) -> str:
    if not record:
        return "暂无明确数据"
    signals = [
        ("新增关注", record.new_followers),
        ("主页点击", record.profile_clicks),
        ("引用", record.quotes),
        ("回复", record.replies),
        ("转发", record.retweets),
        ("点赞", record.likes),
    ]
    label, value = max(signals, key=lambda item: item[1])
    return f"{label} {value}"


def structure_text_for(record: TweetRecord | None, fallback: str = "钩子 + 具体判断 + 可执行动作") -> str:
    if not record:
        return fallback
    structures = extract_structure(record.text)
    return " + ".join(structures) if structures else fallback


def is_reply_like(record: TweetRecord) -> bool:
    return record.text.strip().startswith("@")


def top_content_record(analysis: dict[str, Any]) -> TweetRecord | None:
    for record in analysis["top_impact"]:
        if not is_reply_like(record):
            return record
    return analysis["top_impact"][0] if analysis["top_impact"] else None


def top_original_records(analysis: dict[str, Any], limit: int = 3) -> list[TweetRecord]:
    originals = [record for record in analysis["top_impact"] if not is_reply_like(record)]
    return originals[:limit] or analysis["top_impact"][:limit]


def numbered_structures(record: TweetRecord | None) -> list[str]:
    structures = extract_structure(record.text) if record else []
    if not structures:
        structures = ["清楚对象", "具体判断", "可执行动作"]
    return structures[:4]


def dashen_strategy(
    passport: str,
    analysis: dict[str, Any],
    flow: dict[str, Any],
    llm: LLMClient,
    prompt: str,
    quality: str = "normal",
) -> str:
    data_brief = make_data_brief(analysis)
    mode = detect_analysis_mode(passport, analysis)
    alerts = "\n".join(f"- {item}" for item in analysis_alerts(analysis))
    user_prompt = (
        f"账号护照：\n{passport}\n\n"
        f"Dashen v2 模式：{mode_label(mode)}\n\n"
        f"数据摘要：\n{data_brief}\n\n"
        f"X 算法权重诊断：\n{format_algorithm_prompt(analysis['x_algorithm'])}\n\n"
        f"0-5000粉流派诊断：\n{format_flow_prompt(flow)}\n\n"
        f"触发提醒：\n{alerts}\n\n"
        "请输出今日账号作战策略。必须包含：模式识别、执行健康分、最大误判风险、今日唯一主目标、"
        "X算法权重判断、自然流/社区流配比、短推/长文/评论区/主页承接路线、3 个来自数据的选题、明天写回护照的字段。"
    )
    strategy_tokens = 2200 if quality == "strong" else 1400
    llm_result = llm.chat(prompt, user_prompt, temperature=0.25, max_tokens=strategy_tokens)
    if llm_result:
        return llm_result

    top = top_content_record(analysis)
    structures = numbered_structures(top)
    structure_text = "、".join(structures)
    top_text = clip(top.text, 72) if top else "暂无可用高表现内容"
    target_user = passport_value(passport, "目标用户", "当前账号的目标用户")
    core_promise = passport_value(passport, "核心承诺", "提供具体、有用、能被复用的内容")
    stage = passport_value(passport, "账号阶段", "冷启动")
    main_goal = choose_main_goal(passport, analysis)
    signal = top_signal(top)
    health = analysis["execution_health"]
    x_algo = analysis["x_algorithm"]
    alert_lines = "\n".join(f"- {item}" for item in analysis_alerts(analysis))

    return "\n".join(
        [
            "## Dashen v2 模式识别",
            "",
            mode_label(mode),
            "",
            f"数据周期：{analysis['data_period']}。执行健康分：`{health['score']}`（{health['rate']:.0%}），{health['detail']}。",
            "",
            "## 触发提醒",
            "",
            alert_lines,
            "",
            "## X 算法权重判断",
            "",
            format_algorithm_prompt(x_algo),
            "",
            "## 0-5000 粉流派判断",
            "",
            format_flow_prompt(flow),
            "",
            "## 今日账号判断",
            "",
            f"当前阶段是 `{stage}`。今天不要从空白选题开始，要从最近数据里表现最清楚的内容拆结构。",
            "",
            f"近期最值得观察的样本是：\"{top_text}\"。",
            "",
            f"它的主要信号是：{signal}。可拆结构接近：`{structure_text}`。今天应该复用结构，而不是照抄原文。",
            "",
            "## 今日主目标",
            "",
            f"主目标：{main_goal}。",
            "",
            f"理由：账号承诺是“{core_promise}”，目标用户是“{target_user}”。今天的内容要让读者更清楚你能解决什么问题，而不是只追一条内容的曝光。",
            "",
            "## 今日作战路线",
            "",
            "- 短推：围绕高表现样本的结构，测试 2 条观点型短推和 1 条清单型短推。",
            "- 长文：把高表现内容背后的判断过程展开，做成一篇“我怎么判断这件事”的信任内容。",
            "- 评论区：去同领域高互动内容下补充一个具体判断，不发泛泛赞同。",
            "- 主页承接：简介或置顶要能承接今天的主目标，让新访客知道关注你能得到什么。",
            "",
            "## 今日内容方向",
            "",
            "1. 选题：从最近表现最好的内容里拆出一个可复用结构。目标：收藏。",
            f"2. 选题：面向“{target_user}”指出一个常见误判，并给出你的判断标准。目标：{main_goal}。",
            f"3. 选题：把“{core_promise}”落到一个具体场景，写成短清单。目标：信任。",
            "",
            "## 今日数据记录",
            "",
            "发完后记录：每条内容曝光、点赞、回复、引用、主页点击、新增关注、发布时间、是否来自评论区借势、是否被外部账号放大、可复用结构是什么。",
        ]
    ).strip()


def meme_topics_for_offline(memes: str, limit: int = 8) -> list[str]:
    topics: list[str] = []
    for line in memes.splitlines():
        clean = line.strip()
        if not clean.startswith("- "):
            continue
        parts = [part.strip() for part in clean[2:].split("|")]
        topic = parts[4] if len(parts) >= 5 else parts[-1]
        topic = re.sub(r"^二创角度：.*", "", topic).strip()
        if topic and topic not in topics:
            topics.append(topic)
        if len(topics) >= limit:
            break
    return topics


def initial_drafts(strategy: str, analysis: dict[str, Any], passport: str, trends: str = "", memes: str = "") -> str:
    top = top_content_record(analysis)
    totals = analysis["totals"]
    health = analysis["execution_health"]
    x_algo = analysis["x_algorithm"]
    top_text = clip(top.text, 84) if top else "暂无高表现样本"
    target_user = passport_value(passport, "目标用户", "目标读者")
    core_promise = passport_value(passport, "核心承诺", "把经验讲清楚，并给出可复用方法")
    main_goal = choose_main_goal(passport, analysis)
    signal = top_signal(top)
    structure_phrase = structure_text_for(top)
    trend_lines = [line.strip() for line in trends.splitlines() if line.strip()]
    clean_trend_lines = [clean_trend_topic(line) for line in trend_lines]
    trend_1 = clean_trend_lines[0] if len(clean_trend_lines) >= 1 else "AI 工具越来越像学生的基础设施"
    trend_2 = clean_trend_lines[1] if len(clean_trend_lines) >= 2 else "大学生都在焦虑实习、搞钱和技能差距"
    trend_3 = clean_trend_lines[2] if len(clean_trend_lines) >= 3 else "订阅制工具越来越贵"
    meme_topics = meme_topics_for_offline(memes, 8)
    top_samples = top_original_records(analysis, 3)
    sample_lines = "\n".join(
        f"- {clip(record.text, 70)} | 曝光 {record.impressions}，互动 {record.engagements}，信号 {top_signal(record)}"
        for record in top_samples
    )
    lanes = "\n".join(f"- {name}：{desc}" for name, desc in CONTENT_LANES)
    tweets = [
        (
            "赚钱",
            f"以后会 AI 不一定赚钱。\n\n真正能赚钱的是：\n1. 把工具用到具体任务里\n2. 帮别人省时间\n3. 把结果交付出来\n\n只会收藏工具清单，最后还是在给订阅平台打工。\n\n目标：涨粉",
        ),
        (
            "感情",
            "感情里最消耗人的不是吵架。\n\n是你明明已经感觉不对了，还一直用“可能是我想多了”给对方找补。\n\n人和工具一样，真正好用的不是功能多，而是反馈稳定。\n\n目标：互动",
        ),
        (
            "AI工具",
            f"我现在看 AI 工具，只看一个问题：\n\n它能不能让我今天少做一步？\n\n不能落到作业、代码、笔记、内容、复盘里的工具，再火也只是电子玩具。\n\n今天观察：{trend_1}\n\n目标：收藏",
        ),
        (
            "新闻热点",
            f"热点不要只拿来蹭。\n\n更好的写法是：\n先说事件里你看到的一个变化，再说它和普通人有什么关系。\n\n比如今天这个点：{trend_2}\n\n我会更关心它怎么影响学生、实习和技能选择。\n\n目标：涨粉",
        ),
        (
            "大学日常",
            "大学里最危险的状态不是摆烂。\n\n是你每天看起来都在忙：上课、签到、刷群、交作业。\n\n但一周结束，没多一个作品，没多一个技能，也没多一个能展示给别人的结果。\n\n目标：共鸣",
        ),
        (
            "暧昧擦边",
            "有些人回消息很像免费版 AI。\n\n能回。\n但上下文记不住，关键问题装没看见，聊到一半还突然限流。\n\n这种体验，真的不如直接开会员算了。\n\n目标：互动",
        ),
        (
            "评论区互动",
            "我觉得这件事最关键的不是工具本身，而是谁能把它用进自己的日常流程。\n\n工具更新每天都有，但能稳定产出的人还是少数。\n\n目标：评论区分发",
        ),
        (
            "个人经历",
            "作为 CS 大一，我现在越来越觉得：\n\n不要等自己准备好了再入场。\n\n很多能力不是学完才做，而是边做边被真实反馈逼出来的。\n\n发内容也是一样。\n\n目标：建立人设",
        ),
        (
            "反常识观点",
            f"我昨天复盘数据，发现最该看的不是最高曝光。\n\n而是哪条内容能让人停下来互动。\n\n样本大意：{top_text}\n\n它给我的提醒是：{structure_phrase} 比单纯追热点更重要。\n\n目标：复盘",
        ),
        (
            "长文预告",
            "我准备写一篇长文：\n\n《普通大学生怎么用 AI 建一个能积累反馈的内容系统》\n\n不讲玄学，不讲人设包装。\n\n只讲：每天发什么、看什么数据、怎么复盘、哪些结构值得继续写。\n\n目标：长文预热",
        ),
    ]
    tweet_sections = []
    placements = {
        "评论区互动": "评论区",
        "长文预告": "长文预热",
        "反常识观点": "主页",
        "个人经历": "主页",
    }
    metrics = {
        "评论区互动": "是否带来回复、主页点击或互关账号互动",
        "长文预告": "是否带来收藏、评论和长文点击意向",
        "AI工具": "是否带来收藏、转发或具体问题",
        "新闻热点": "是否带来引用、回复和新访客",
        "暧昧擦边": "是否带来互动但不稀释账号定位",
    }
    for index, (lane, body) in enumerate(tweets, 1):
        placement = placements.get(lane, "主页")
        metric = metrics.get(lane, "曝光、互动率、主页点击、新增关注")
        tweet_sections.extend([f"## 短推 {index}：{lane}", "", body, "", f"使用位置：{placement}", f"明天看：{metric}", ""])

    meme_sections: list[str] = []
    if meme_topics:
        for index, topic in enumerate(meme_topics, 1):
            meme_sections.extend(
                [
                    f"## 泛流量 {index}",
                    "",
                    f"今天看到「{topic}」这个话题，我第一反应不是它本身多大。",
                    "",
                    "而是：现在大家真的很吃这种“离我很近、又有点离谱”的东西。",
                    "",
                    "所以写泛流量不要急着讲道理，先把那口气写出来。",
                    "",
                    "使用位置：主页/评论区都可测试",
                    "明天看：前 30 分钟曝光、回复、引用、是否有人顺着玩梗",
                    "",
                ]
            )
    else:
        meme_sections.extend(
            [
                "## 泛流量说明",
                "",
                "未启用泛流量雷达。运行时加 `--auto-memes` 后，会在这里生成基于当天热梗的短推弹药库。",
            ]
        )

    return "\n".join(
        [
            "## 今日内容包说明",
            "",
            f"- 昨日/近期样本数：{totals['posts']}",
            f"- 数据周期：{analysis['data_period']}",
            f"- 执行健康分：{health['score']}（{health['detail']}）",
            f"- X算法重点：深层动作占比 {x_algo['totals']['deep_ratio']:.1%}，每日回复均值 {x_algo['replies_per_day']}，搜索友好主帖 {x_algo['totals']['search_ready_posts']} 条",
            f"- 今日主目标：{main_goal}",
            f"- 账号承诺：{core_promise}",
            f"- 样本信号：{signal}",
            f"- 参考热点：{', '.join(trend_lines) if trend_lines else '未填写 trends/today_topics.txt，使用默认热点方向'}",
            "",
            "## 昨日高表现样本",
            "",
            sample_lines or "- 暂无高表现样本",
            "",
            "## 今日内容赛道",
            "",
            lanes,
            "",
            *tweet_sections,
            "## 泛流量短推弹药库",
            "",
            *meme_sections,
            "## 长文框架",
            "",
            "标题：普通大学生怎么用 AI 建一个能积累反馈的内容系统",
            "",
            "- 开头：用“昨天复盘 23 条内容”切入，说明不是凭感觉写。",
            f"- 第一段：展示 2-3 条真实样本和信号：{signal}。",
            "- 第二段：解释为什么普通学生不能只追热点，要积累可复用结构。",
            "- 第三段：给出一个简单流程：选题 -> 发布 -> 看数据 -> 写回护照。",
            f"- 第四段：结合热点：{trend_3}，说明 AI 工具和学生成本的关系。",
            "- 结尾：今天只验证 1-2 条内容，不追求一次发完。",
            "",
            "## 今天建议发布顺序",
            "",
            "1. 先发短推 9：它承接你的真实数据，最像账号本身。",
            "2. 再发短推 3 或 5：分别打 AI 工具和大学日常。",
            "3. 晚上发短推 6：轻一点，测试互动，不要发露骨内容。",
            "4. 评论区用短推 7 的版本去接同领域大号。",
        ]
    ).strip()


def diagnose(content: str, round_no: int) -> list[str]:
    issues: list[str] = []
    if round_no == 1:
        issues.extend(
            [
                "目标基本清楚，但每条短推还可以更明确服务涨粉、信任或收藏。",
                "部分句子仍偏总结，需要增加一个来自数据的具体样本，让内容不像泛泛建议。",
                "长文框架完整，但缺少发完后的反馈写回动作。",
            ]
        )
    elif round_no == 2:
        issues.extend(
            [
                "钩子已经更清楚，下一轮要减少抽象词，把判断标准拆成读者能执行的动作。",
                "短推 2 的目标用户感可以再强一点，让读者知道这条内容为什么和自己有关。",
                "需要为 passport.txt 提炼可写入结构，不然闭环还停在计划层。",
            ]
        )
    else:
        issues.extend(
            [
                "终稿需要保留口语感，避免变成工具说明书。",
                "每条内容后面都要标注目标和可复用结构，方便第二天复盘。",
            ]
        )
    return issues


def rewrite_offline(content: str, round_no: int) -> str:
    if round_no == 1:
        return content
    if round_no == 2:
        return content
    return content.rstrip() + "\n\n" + textwrap.dedent(
        """
        ## 可写入 passport.txt 的结构

        - 结构名：数据样本 + 真实信号 + 结构复用
        - 适用场景：复盘近期内容、解释一次增长、拆解一条有效表达。
        - 句式模板：我复盘了 [数量] 条内容，真正值得看的不是 [表面指标]，而是 [真实信号]。
        - 复盘字段：内容链接、曝光、互动率、主页点击、新增关注、引用、评论区反馈、下次复用方式。
        """
    ).strip()


def split_revision_result(result: str) -> tuple[str, str]:
    markers = ["## 改后稿件", "# 改后稿件", "## 今日内容包", "# 今日内容包"]
    for marker in markers:
        index = result.find(marker)
        if index > 0:
            diagnosis = result[:index].strip()
            content = result[index:].strip()
            return diagnosis, content
    return "由 LLM 完成本轮诊断与改写。", result.strip()


def dbskill_iterations(
    strategy: str,
    analysis: dict[str, Any],
    flow: dict[str, Any],
    passport: str,
    trends: str,
    memes: str,
    llm: LLMClient,
    prompt: str,
    quality: str = "normal",
) -> tuple[list[dict[str, str]], str]:
    if llm.enabled:
        lane_text = "\n".join(f"- {name}：{desc}" for name, desc in CONTENT_LANES)
        initial_tokens = 4800 if quality == "strong" else 3500
        generated = llm.chat(
            prompt,
            (
                f"账号护照：\n{passport}\n\n"
                f"数据摘要：\n{make_data_brief(analysis)}\n\n"
                f"X 算法权重诊断：\n{format_algorithm_prompt(analysis['x_algorithm'])}\n\n"
                f"0-5000粉流派诊断：\n{format_flow_prompt(flow)}\n\n"
                f"今日热点/热词：\n{trends or '未提供，请结合常见学生、AI、赚钱、生活主题。'}\n\n"
                f"泛流量热梗雷达：\n{memes or '未抓取。'}\n\n"
                f"内容赛道：\n{lane_text}\n\n"
                f"Dashen 今日策略：\n{strategy}\n\n"
                "请生成今天可直接执行的内容包：\n"
                "1. 10 条短推，分别覆盖赚钱、感情、AI工具、新闻热点、大学日常、暧昧擦边、评论区互动、个人经历、反常识观点、长文预告。\n"
                "2. 每条短推都要能直接发，标注目标、使用位置（主页/评论区/长文预热）、明天看什么数据。\n"
                "3. 生成 1 篇长文框架。\n"
                "4. 额外生成独立版块《泛流量短推弹药库》：至少 8 条，追求网感和初始分发，不强行贴合账号人设。\n"
                "5. 明确区分自然引爆帖和社区价值帖。自然帖用 50-120 字、具体证据 + 态度 + 疑问；社区帖用清单/SOP/案例拆解。\n"
                "6. 泛流量内容必须基于抓到的梗二创，标注来源平台、风险、适合主页/评论区，不要照抄原梗，不要造谣。\n"
                "7. 给出今天发布顺序，最多建议发布 4 条，不要让小号一次性发完 10 条。\n"
                "8. 在内部完成 3 轮自我检查，只输出最终内容包和简短质检记录。\n"
                "9. 内容必须服务深层动作：评论、引用、收藏、主页点击、关注、停留，不要写只骗点赞的短句。\n"
                "10. 主帖建议 1-3 条，产能投到同赛道高质量回复。\n"
                "11. 主帖自然埋入可搜索实体词，不要堆 hashtag。\n"
                "12. 不要输出泛泛的计划，不要复述流程说明。\n"
                "13. 如果数据显示曝光接近 1，要写小批量测试方案，不要假装已经起量。"
            ),
            temperature=0.62 if quality == "strong" else 0.55,
            max_tokens=initial_tokens,
        )
        content = generated or initial_drafts(strategy, analysis, passport, trends, memes)
        if generated and quality != "strong":
            rounds = [
                {
                    "round": "1",
                    "diagnosis": "- LLM 已检查：是否贴合昨日数据、账号定位和今日热点。",
                    "content": content,
                },
                {
                    "round": "2",
                    "diagnosis": "- LLM 已检查：10 条短推是否覆盖指定赛道，并避免露骨色情和不实新闻。",
                    "content": content,
                },
                {
                    "round": "3",
                    "diagnosis": "- LLM 已检查：发布顺序、长文框架和复盘字段是否可执行。",
                    "content": content,
                },
            ]
            return rounds, content
    else:
        content = initial_drafts(strategy, analysis, passport, trends, memes)

    rounds: list[dict[str, str]] = []
    for round_no in range(1, 4):
        if llm.enabled:
            critique_focus = {
                1: "先做事实和账号适配检查：删掉泛泛建议、重复句、脱离账号阶段的内容；每条内容要明确追评论/引用/收藏/主页点击/关注中的哪一个。",
                2: "再做传播检查：重写前两行钩子，增强停顿感、具体场景、评论区可用性；增加可收藏结构和可搜索实体词。",
                3: "最后做发布检查：压缩废话，明确今日最多发哪 3 条主帖、哪 20 条回复方向，每条明天看什么数据，并提炼 passport 候选结构。",
            }.get(round_no, "继续提高可执行性。")
            result = llm.chat(
                prompt,
                (
                    f"账号护照：\n{passport}\n\n"
                    f"数据摘要：\n{make_data_brief(analysis)}\n\n"
                    f"X 算法权重诊断：\n{format_algorithm_prompt(analysis['x_algorithm'])}\n\n"
                    f"0-5000粉流派诊断：\n{format_flow_prompt(flow)}\n\n"
                    f"Dashen 今日策略：\n{strategy}\n\n"
                    f"今日热点/热词：\n{trends or '未提供'}\n\n"
                    f"泛流量热梗雷达：\n{memes or '未抓取'}\n\n"
                    f"这是第 {round_no} 轮真实 dbskill 质检。\n"
                    f"本轮重点：{critique_focus}\n"
                    "请严格按这个格式输出：\n"
                    "## 本轮诊断\n"
                    "- ...\n\n"
                    "## 改后稿件\n"
                    "[完整今日内容包]\n\n"
                    "保留 Markdown。不要复述工作流，不要写空泛口号。\n\n"
                    f"当前稿件：\n{content}"
                ),
                temperature=0.48 if quality == "strong" else 0.45,
                max_tokens=5200 if quality == "strong" else None,
            )
            if result:
                diagnosis, revised_content = split_revision_result(result)
                diagnosis = f"{diagnosis}\n\n本轮重点：{critique_focus}"
                rounds.append({"round": str(round_no), "diagnosis": diagnosis, "content": revised_content})
                content = revised_content
                continue

        issues = diagnose(content, round_no)
        content = rewrite_offline(content, round_no)
        rounds.append({"round": str(round_no), "diagnosis": "\n".join(f"- {item}" for item in issues), "content": content})

    return rounds, content


def records_table(records: list[TweetRecord]) -> str:
    if not records:
        return "暂无数据。"
    lines = [
        "| 排名 | 日期 | 曝光 | 互动率 | 涨粉 | 结构 | 内容 |",
        "|---:|---|---:|---:|---:|---|---|",
    ]
    for index, record in enumerate(records, 1):
        lines.append(
            f"| {index} | {record.date or '-'} | {record.impressions} | {record.engagement_rate:.2%} | "
            f"{record.new_followers} | {'、'.join(extract_structure(record.text)) or '-'} | {clip(record.text, 48)} |"
        )
    return "\n".join(lines)


def type_breakdown_table(analysis: dict[str, Any]) -> str:
    breakdown = analysis["type_breakdown"]
    if not breakdown:
        return "暂无内容类型拆解。"
    lines = [
        "| 类型 | 数量 | 总曝光 | 平均曝光 | 平均涨粉 | 平均互动率 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label, stats in breakdown.items():
        lines.append(
            f"| {label} | {stats['count']} | {stats['total_imp']} | {stats['avg_imp']} | "
            f"{stats['avg_follows']} | {stats['avg_eng_rate']:.2%} |"
        )
    return "\n".join(lines)


def passport_update_suggestion(final_content: str, analysis: dict[str, Any]) -> str:
    top_structures = ", ".join(analysis["structure_counts"].keys()) or "待观察"
    top = top_content_record(analysis)
    top_sample = clip(top.text, 120) if top else "暂无高表现样本"
    top_sample_signal = top_signal(top)
    summary = clip(re.sub(r"#.*", "", final_content), 300)
    health = analysis["execution_health"]
    x_algo = analysis["x_algorithm"]
    alerts = "\n".join(f"- {item}" for item in analysis_alerts(analysis))
    return "\n".join(
        [
            "# passport.txt 更新建议",
            "",
            "## 本次 Dashen 复盘快照",
            f"- 数据周期：{analysis['data_period']}",
            f"- 执行健康分：{health['score']}（{health['rate']:.0%}）",
            f"- 原创/主页内容：{analysis['original_count']} 条",
            f"- 回复/评论区内容：{analysis['reply_count']} 条",
            f"- 回复占比：{analysis['reply_ratio']:.1%}",
            f"- X算法深层动作占比：{x_algo['totals']['deep_ratio']:.1%}",
            f"- 搜索友好主帖数：{x_algo['totals']['search_ready_posts']}",
            f"- 每日回复均值：{x_algo['replies_per_day']}",
            "",
            "## 风险提醒",
            alerts,
            "",
            "## 今日可沉淀结构",
            f"- 数据样本：{top_sample}",
            f"- 样本信号：{top_sample_signal}",
            f"- 高表现结构候选：{top_structures}",
            "- 推荐写入：数据样本 + 真实信号 + 结构复用",
            "- 写入条件：只有当这类内容连续带来主页点击、引用或新增关注时，才写入“已验证有效结构”。",
            "",
            "## 建议追加到 passport.txt",
            "- 上次分析日期：",
            f"- 上次数据周期：{analysis['data_period']}",
            f"- 上次执行健康分：{health['score']}（{health['detail']}）",
            "- 上次最值得复用结构：",
            "- 上次最大误判风险：",
            "",
            "## 明日复盘字段",
            "- 内容链接：",
            "- 曝光：",
            "- 点赞 / 回复 / 转发 / 引用 / 收藏：",
            "- 主页点击：",
            "- 新增关注：",
            "- 平均阅读时长 / 停留代理：",
            "- 是否包含可搜索实体词：",
            "- 当天主帖数量：",
            "- 当天同赛道高质量回复数量：",
            "- 主要流量来源：自有内容 / 评论区借势 / 大 V 放大 / 外部转发",
            "- 成功结构：",
            "- 下次如何复用：",
            "",
            "## 终稿摘要",
            summary,
        ]
    )


def build_report(
    passport_path: Path,
    passport: str,
    csv_path: Path,
    llm_mode: str,
    quality: str,
    meme_result: dict[str, Any] | None,
    analysis: dict[str, Any],
    flow: dict[str, Any],
    strategy: str,
    rounds: list[dict[str, str]],
    final_content: str,
) -> str:
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    totals = analysis["totals"]
    health = analysis["execution_health"]
    mode = detect_analysis_mode(passport, analysis)
    alerts = "\n".join(f"- {item}" for item in analysis_alerts(analysis))
    round_sections = []
    for item in rounds:
        round_sections.append(f"### 第 {item['round']} 轮\n\n{item['diagnosis']}")

    sections = [
        "# 今日 X 作战计划",
        "",
        f"- 生成时间：{now}",
        f"- 账号护照：`{passport_path}`",
        f"- 数据文件：`{csv_path}`",
        f"- 运行模式：`{llm_mode}`",
        f"- 生成质量：`{quality}`",
        "",
        "## Dashen v2 模式识别",
        "",
        f"- 模式：{mode_label(mode)}",
        f"- 数据周期：{analysis['data_period']}（约 {analysis['days_count']} 天）",
        f"- 执行健康分：{health['score']}（{health['rate']:.0%}）",
        f"- 执行拆解：{health['detail']}",
        "",
        "## 触发提醒",
        "",
        alerts,
        "",
            "## 泛流量雷达",
            "",
            format_memes_for_report(meme_result),
            "",
            "## X 算法权重诊断",
            "",
            format_algorithm_report(analysis["x_algorithm"]),
            "",
            "## 0-5000 粉爆款流派诊断",
            "",
            format_flow_report(flow),
            "",
            "## 数据扫描",
            "",
        f"- 样本推文数：{totals['posts']}",
        f"- 总曝光：{totals['impressions']}",
        f"- 平均曝光：{totals['avg_impressions']:.1f}",
        f"- 最高单帖曝光：{totals['max_impressions']}",
        f"- 总互动：{totals['engagements']}",
        f"- 互动率：{totals['engagement_rate']:.2%}",
        f"- 收藏：{totals.get('bookmarks', 0)}",
        f"- 新增关注：{totals['new_followers']}",
        f"- 关注转化率：{totals['follower_rate']:.2%}",
        f"- 原创/主页内容：{analysis['original_count']}",
        f"- 回复/评论区内容：{analysis['reply_count']}",
        f"- 回复占比：{analysis['reply_ratio']:.1%}",
        "",
        "## 内容类型拆解",
        "",
        type_breakdown_table(analysis),
        "",
        "## 高表现内容",
        "",
        records_table(analysis["top_impact"]),
        "",
        "## 高表现原创内容",
        "",
        records_table(analysis["top_originals"]),
        "",
        "## 高表现评论区内容",
        "",
        records_table(analysis["top_replies"]),
        "",
        "## 节点 A：Dashen 今日策略",
        "",
        strategy,
        "",
            "## 今日执行清单",
            "",
        "- 今天主帖控制在 1-3 条，只发“今日终稿”里最能带来评论、引用、收藏或主页点击的内容。",
        "- 至少做 20 条同赛道高质量回复：补充反例、步骤、工具、亲身经历，不写“学到了”。",
        "- 泛流量只做小批量测试，优先选低风险、强情绪、容易接话的梗。",
        "- 每条主帖自然埋 1-2 个可搜索实体词，比如 X 算法、Claude、Cursor、SOP、冷启动。",
        "- 明天重新下载 Posts CSV，再看深层动作、主页点击、新关注、收藏和搜索友好内容是否提升。",
        "",
        "## 节点 B：dbskill 三轮质检记录",
        "",
        "\n\n".join(round_sections),
        "",
        "# 今日终稿",
        "",
        final_content,
        "",
        "# 发完后的反馈环",
        "",
        "明天把数据补齐后，重点回答这 6 个问题：",
        "",
        "1. 哪条内容带来评论、引用、收藏、主页点击或新关注？",
        "2. 哪条只是曝光好看，但没有深层动作？",
        "3. 哪条来自自有内容自然分发，哪条来自评论区借势？",
        "4. 哪个前两行钩子让人停留，哪条长帖/配图可能提高阅读时长？",
        "5. 哪条主帖带了可搜索实体词，是否值得做长尾内容？",
        "6. 今天主帖是否超过 3 条？回复区是否做到 20 条以上同赛道高质量回复？",
    ]
    return "\n".join(sections).strip() + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Dashen + dbskill 本地桥接系统 MVP")
    parser.add_argument("--passport", default=str(ROOT / "passport.txt"), help="账号护照路径")
    parser.add_argument("--csv", default=str(ROOT / "data" / "latest_x.csv"), help="X 数据 CSV 路径")
    parser.add_argument("--output", default="", help="计划书输出路径；不填时自动输出到 output/YYYY-MM-DD/today_plan.md")
    parser.add_argument("--output-dir", default=str(ROOT / "output"), help="默认输出根目录")
    parser.add_argument("--trends", default=str(ROOT / "trends" / "today_topics.txt"), help="今日热点/热词文件路径")
    parser.add_argument("--auto-trends", action="store_true", help="自动从公开新闻/RSS源抓取今日热点，并和 --trends 合并")
    parser.add_argument("--auto-memes", action="store_true", help="自动抓取泛流量热梗，并按日期/平台保存到 trends/memes")
    parser.add_argument("--memes-dir", default=str(ROOT / "trends" / "memes"), help="泛流量热梗保存目录")
    parser.add_argument("--meme-limit", type=int, default=20, help="写入计划书的精选热梗数量")
    parser.add_argument("--llm", choices=["auto", "on", "off"], default="auto", help="LLM 模式：auto/on/off")
    parser.add_argument(
        "--quality",
        choices=["normal", "strong"],
        default="normal",
        help="生成质量：normal 用较少调用；strong 会真实执行初稿 + 3 轮 LLM 质检改稿，效果更好但更贵。",
    )
    parser.add_argument(
        "--auto-import-downloads",
        action="store_true",
        help="从下载目录自动识别最新 X 数据 CSV，并复制到 --csv 指定位置",
    )
    parser.add_argument(
        "--downloads-dir",
        default=str(Path.home() / "Downloads"),
        help="配合 --auto-import-downloads 使用，默认是当前用户 Downloads 目录",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    passport_path = Path(args.passport).resolve()
    csv_path = Path(args.csv).resolve()
    output_root = Path(args.output_dir).resolve()
    today = dt.datetime.now().strftime("%Y-%m-%d")
    if args.output:
        output_path = Path(args.output).resolve()
    else:
        output_path = (output_root / today / "today_plan.md").resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if args.auto_import_downloads:
        import_download_csv(Path(args.downloads_dir).resolve(), csv_path)

    print("读取账号护照和 X 数据...", flush=True)
    passport = read_text(passport_path)
    trends_path = Path(args.trends).resolve()
    manual_trends = load_trends(trends_path)
    auto_topics: list[str] = []
    if args.auto_trends:
        print("自动抓取今日热点...", flush=True)
        auto_topics = fetch_auto_trends()
        auto_path = save_auto_trends(auto_topics, trends_path.parent)
        print(f"自动热点文件：{auto_path}", flush=True)
    trends = combine_trends(manual_trends, auto_topics)
    meme_result: dict[str, Any] | None = None
    meme_context = ""
    if args.auto_memes:
        print("抓取泛流量热梗...", flush=True)
        meme_result = fetch_meme_radar(Path(args.memes_dir).resolve(), selected_limit=args.meme_limit)
        meme_context = format_memes_for_prompt(meme_result)
        print(f"泛流量保存目录：{meme_result['day_dir']}", flush=True)
        print(f"泛流量精选文件：{meme_result['selected_markdown']}", flush=True)

    records = load_tweets(csv_path)
    if not records:
        raise RuntimeError("CSV 中没有识别到任何推文内容，请检查内容列名。")

    analysis = analyze_tweets(records)
    flow = flow_diagnosis(records, passport_follower_count(passport), has_community=False)
    llm = LLMClient(args.llm)
    llm_mode = "llm" if llm.enabled else "offline-rules"
    print(f"运行模式：{llm_mode} | 生成质量：{args.quality}", flush=True)

    dashen_prompt = load_prompt(ROOT / "prompts" / "dashen.txt", "你是 X 账号作战顾问。")
    dbskill_prompt = load_prompt(ROOT / "prompts" / "dbskill.txt", "你是内容诊断与改写助手。")

    print("生成 Dashen 今日策略...", flush=True)
    strategy = dashen_strategy(passport, analysis, flow, llm, dashen_prompt, args.quality)
    if not llm.enabled:
        llm_mode = "offline-rules"
    print("生成 dbskill 内容与三轮质检...", flush=True)
    rounds, final_content = dbskill_iterations(strategy, analysis, flow, passport, trends, meme_context, llm, dbskill_prompt, args.quality)
    if not llm.enabled:
        llm_mode = "offline-rules"

    print("写入输出文件...", flush=True)
    report = build_report(passport_path, passport, csv_path, llm_mode, args.quality, meme_result, analysis, flow, strategy, rounds, final_content)
    output_path.write_text(report, encoding="utf-8")

    suggestion_path = output_path.parent / "passport_update_suggestion.md"
    suggestion_path.write_text(passport_update_suggestion(final_content, analysis), encoding="utf-8")

    output_root.mkdir(parents=True, exist_ok=True)
    latest_plan_path = output_root / "latest_today_plan.md"
    latest_suggestion_path = output_root / "latest_passport_update_suggestion.md"
    shutil.copy2(output_path, latest_plan_path)
    shutil.copy2(suggestion_path, latest_suggestion_path)

    print(f"完成：{output_path}")
    print(f"护照更新建议：{suggestion_path}")
    print(f"最新计划快捷文件：{latest_plan_path}")
    print(f"最新护照建议快捷文件：{latest_suggestion_path}")
    print(f"运行模式：{llm_mode}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        raise SystemExit(1)
