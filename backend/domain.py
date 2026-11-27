"""Small, dependency-free domain helpers shared by API, imports and reports."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from typing import Any

STATUSES = ("open", "in_progress", "closed")
STATUS_LABELS = {
    "open": {"zh": "开放", "en": "Open"},
    "in_progress": {"zh": "处理中", "en": "In Progress"},
    "closed": {"zh": "已关闭", "en": "Closed"},
}
STATUS_ORDER = {"open": 0, "in_progress": 1, "closed": 2}

CATEGORIES = (
    "schedule",
    "cost",
    "quality",
    "resource",
    "technical",
    "external",
    "compliance",
    "scope",
    "other",
)
CATEGORY_LABELS = {
    "schedule": {"zh": "进度", "en": "Schedule"},
    "cost": {"zh": "成本", "en": "Cost"},
    "quality": {"zh": "质量", "en": "Quality"},
    "resource": {"zh": "资源", "en": "Resource"},
    "technical": {"zh": "技术", "en": "Technical"},
    "external": {"zh": "外部 / 供应商", "en": "External / Vendor"},
    "compliance": {"zh": "合规", "en": "Compliance"},
    "scope": {"zh": "范围", "en": "Scope"},
    "other": {"zh": "其他", "en": "Other"},
}
PRIORITIES = ("P1", "P2", "P3", "P4")
IMPACT_LABELS = {
    1: {"zh": "极低", "en": "Very Low"},
    2: {"zh": "低", "en": "Low"},
    3: {"zh": "中", "en": "Medium"},
    4: {"zh": "高", "en": "High"},
    5: {"zh": "极高", "en": "Critical"},
}

FIELD_LABELS = {
    "title_zh": ("标题", "Title"),
    "title_en": ("英文标题", "English title"),
    "description_zh": ("描述", "Description"),
    "description_en": ("英文描述", "English description"),
    "category": ("分类", "Category"),
    "owner": ("负责人", "Owner"),
    "status": ("状态", "Status"),
    "likelihood": ("可能性", "Likelihood"),
    "impact": ("影响程度", "Impact"),
    "score": ("风险评分", "Score"),
    "priority": ("优先级", "Priority"),
    "mitigation_zh": ("处理建议", "Response"),
    "mitigation_en": ("英文处理建议", "English response"),
    "due_date": ("截止日期", "Due date"),
    "tags": ("标签", "Tags"),
    "ai_summary_zh": ("AI 摘要", "AI summary"),
    "ai_summary_en": ("英文 AI 摘要", "English AI summary"),
    "ai_rationale_zh": ("AI 判断依据", "AI rationale"),
    "ai_rationale_en": ("英文 AI 判断依据", "English AI rationale"),
    "ai_model": ("AI 模型", "AI model"),
    "ai_analyzed_at": ("AI 分析时间", "AI analyzed at"),
}

DEFAULT_SETTINGS = {
    "project_name_zh": "星图计划 · 履约交付",
    "project_name_en": "Project Atlas · Delivery",
    "report_title_zh": "项目风险报告",
    "report_title_en": "Project Risk Report",
    "prepared_by": "项目管理办公室 / PMO",
}


def now_iso() -> str:
    """Local ISO timestamp with offset (readable in exports and SQLite)."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def today_iso() -> str:
    return datetime.now().astimezone().date().isoformat()


def compute_priority(score: int) -> str:
    if score >= 16:
        return "P1"
    if score >= 10:
        return "P2"
    if score >= 5:
        return "P3"
    return "P4"


def is_high_impact(impact: int, status: str = "open") -> bool:
    return impact >= 4 and status != "closed"


def parse_tags(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except (ValueError, TypeError):
            pass
        return [part.strip() for part in re.split(r"[,，;；]", value) if part.strip()]
    return []


def normalize_text(value: str) -> str:
    """Normalize a title for duplicate matching across whitespace/punctuation."""
    text = unicodedata.normalize("NFKC", value or "").lower()
    return re.sub(r"[\s\-_—–,，.。:：;；()（）【】\[\]「」\"'“”]+", "", text)


def json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def field_change_text(field: str, before: Any, after: Any) -> tuple[str, str]:
    label_zh, label_en = FIELD_LABELS.get(field, (field, field))

    def display(key: str, value: Any) -> str:
        if key == "status":
            return f"{STATUS_LABELS.get(value, {}).get('zh', value)} / {STATUS_LABELS.get(value, {}).get('en', value)}"
        if key == "category":
            return f"{CATEGORY_LABELS.get(value, {}).get('zh', value)} / {CATEGORY_LABELS.get(value, {}).get('en', value)}"
        if value is None or value == "":
            return "—"
        if isinstance(value, list):
            return "、".join(value) or "—"
        return str(value)

    return (
        f"{label_zh}：{display(field, before)} → {display(field, after)}",
        f"{label_en}: {display(field, before)} → {display(field, after)}",
    )


def status_summary(before: dict, after: dict) -> tuple[str, str]:
    changed = []
    for field, (label_zh, label_en) in FIELD_LABELS.items():
        if field not in after:
            continue
        old = before.get(field)
        new = after.get(field)
        if field == "tags":
            old = parse_tags(old)
            new = parse_tags(new)
        if old != new:
            changed.append((field, old, new))
    if not changed:
        return ("风险已更新", "Risk updated")

    zh_parts: list[str] = []
    en_parts: list[str] = []
    for field, old, new in changed[:5]:
        zh, en = field_change_text(field, old, new)
        zh_parts.append(zh)
        en_parts.append(en)
    if len(changed) > 5:
        zh_parts.append(f"等 {len(changed)} 项变更")
        en_parts.append(f"{len(changed)} fields changed in total")
    return ("；".join(zh_parts), "; ".join(en_parts))


def relative_time_label(iso_value: str | None) -> str:
    if not iso_value:
        return ""
    try:
        dt = datetime.fromisoformat(iso_value)
        if dt.tzinfo is None:
            dt = dt.astimezone()
        delta = datetime.now().astimezone() - dt
        seconds = int(delta.total_seconds())
    except ValueError:
        return iso_value
    if seconds < 60:
        return "刚刚"
    if seconds < 3600:
        return f"{seconds // 60} 分钟前"
    if seconds < 86400:
        return f"{seconds // 3600} 小时前"
    if seconds < 86400 * 7:
        return f"{seconds // 86400} 天前"
    return dt.date().isoformat()


def parse_date(value: Any) -> str | None:
    """Accept Excel dates, ISO dates and a few common user formats."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if hasattr(value, "date") and not isinstance(value, str):
        try:
            return value.date().isoformat()
        except (TypeError, ValueError):
            pass
    raw = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(raw[:19], fmt).date().isoformat()
        except ValueError:
            continue
    return raw[:10] or None