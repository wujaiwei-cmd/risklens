"""Risk report composition and Markdown/JSON rendering."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

from . import repository
from .domain import (
    CATEGORY_LABELS,
    IMPACT_LABELS,
    PRIORITIES,
    STATUS_LABELS,
    now_iso,
    today_iso,
)


def _display_datetime(value: str | None, *, time: bool = True) -> str:
    if not value:
        return "—"
    try:
        dt = datetime.fromisoformat(value)
        return dt.strftime("%Y-%m-%d %H:%M" if time else "%Y-%m-%d")
    except ValueError:
        return value[:16] if time else value[:10]


def _bilingual(labels: dict[str, str] | None) -> str:
    if not labels:
        return "—"
    return f"{labels.get('zh', '')} / {labels.get('en', '')}"


def _report_risk(risk: dict[str, Any]) -> dict[str, Any]:
    status = risk["status"]
    impact = int(risk["impact"])
    likelihood = int(risk["likelihood"])
    return {
        "id": risk["id"],
        "risk_code": risk["risk_code"],
        "title_zh": risk["title_zh"],
        "title_en": risk.get("title_en") or "",
        "description_zh": risk.get("description_zh") or "",
        "description_en": risk.get("description_en") or "",
        "category": risk["category"],
        "category_zh": CATEGORY_LABELS.get(risk["category"], {}).get("zh", risk["category"]),
        "category_en": CATEGORY_LABELS.get(risk["category"], {}).get("en", risk["category"]),
        "owner": risk.get("owner") or "",
        "status": status,
        "status_zh": STATUS_LABELS[status]["zh"],
        "status_en": STATUS_LABELS[status]["en"],
        "likelihood": likelihood,
        "likelihood_zh": IMPACT_LABELS[likelihood]["zh"],
        "likelihood_en": IMPACT_LABELS[likelihood]["en"],
        "impact": impact,
        "impact_zh": IMPACT_LABELS[impact]["zh"],
        "impact_en": IMPACT_LABELS[impact]["en"],
        "score": int(risk["score"]),
        "priority": risk["priority"],
        "mitigation_zh": risk.get("mitigation_zh") or "",
        "mitigation_en": risk.get("mitigation_en") or "",
        "due_date": risk.get("due_date"),
        "tags": risk.get("tags") or [],
        "high_impact": bool(risk.get("high_impact")),
        "revision": int(risk.get("revision") or 1),
        "created_at": risk.get("created_at"),
        "updated_at": risk.get("updated_at"),
        "updated_at_display": _display_datetime(risk.get("updated_at"), time=False),
    }


def _change_item(risk: dict[str, Any], previous: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "id": risk["id"],
        "risk_code": risk["risk_code"],
        "title_zh": risk["title_zh"],
        "title_en": risk.get("title_en") or "",
        "status": risk["status"],
        "status_zh": STATUS_LABELS[risk["status"]]["zh"],
        "status_en": STATUS_LABELS[risk["status"]]["en"],
        "previous_status": previous.get("status") if previous else None,
        "previous_status_zh": (
            STATUS_LABELS.get(previous["status"], {}).get("zh") if previous else None
        ),
        "previous_status_en": (
            STATUS_LABELS.get(previous["status"], {}).get("en") if previous else None
        ),
        "impact": risk["impact"],
        "score": risk["score"],
        "priority": risk["priority"],
        "revision": risk.get("revision", 1),
        "previous_revision": previous.get("revision") if previous else None,
        "reopened": bool(previous and previous.get("status") == "closed" and risk["status"] != "closed"),
    }


def build_report(
    include_closed: bool = True,
    previous_report: dict[str, Any] | None = None,
    *,
    use_latest_previous: bool = True,
) -> dict[str, Any]:
    """Compose a complete report object from current SQLite state.

    Change detection is snapshot-based: every export records its included risk
    revisions. The next report can therefore say what is new, updated or closed
    without relying on fragile diffing of prose.
    """
    if previous_report is None and use_latest_previous:
        previous_report = repository.latest_report()
    all_risks = repository.list_risks()
    included = [risk for risk in all_risks if include_closed or risk["status"] != "closed"]
    risks = [_report_risk(risk) for risk in included]
    summary = repository.summarize(included)
    settings = repository.get_settings()
    generated_at = now_iso()

    previous_items = {
        int(item["risk_id"]): item
        for item in (previous_report.get("items", []) if previous_report else [])
    }
    current_by_id = {int(risk["id"]): risk for risk in all_risks}
    included_ids = {int(risk["id"]) for risk in included}
    new_changes: list[dict[str, Any]] = []
    updated_changes: list[dict[str, Any]] = []
    resolved_changes: list[dict[str, Any]] = []

    for risk in included:
        previous = previous_items.get(int(risk["id"]))
        if previous is None:
            new_changes.append(_change_item(risk))
            continue
        status_changed = previous["status"] != risk["status"]
        revision_changed = int(previous.get("revision") or 0) != int(risk["revision"])
        metrics_changed = (
            int(previous.get("impact") or 0) != int(risk["impact"])
            or int(previous.get("score") or 0) != int(risk["score"])
            or previous.get("priority") != risk["priority"]
        )
        if risk["status"] == "closed" and previous["status"] != "closed":
            resolved_changes.append(_change_item(risk, previous))
        elif status_changed or revision_changed or metrics_changed:
            updated_changes.append(_change_item(risk, previous))

    # Closed risks can be excluded from the detailed table while still being
    # reported as resolved since the previous snapshot.
    for risk in all_risks:
        if int(risk["id"]) in included_ids:
            continue
        previous = previous_items.get(int(risk["id"]))
        if previous is not None and previous["status"] != "closed" and risk["status"] == "closed":
            resolved_changes.append(_change_item(risk, previous))

    highlights = sorted(
        [row for row in risks if row["status"] != "closed"],
        key=lambda row: (row["impact"], row["score"], row["updated_at"] or ""),
        reverse=True,
    )[:3]

    active = summary["active"]
    high = summary["high_impact"]
    total = summary["total"]
    closed_count = summary["closed"]
    top_titles = "、".join(row["title_zh"] for row in highlights[:2]) or "暂无"
    top_titles_en = "; ".join(row["title_en"] or row["title_zh"] for row in highlights[:2]) or "none"
    if previous_report:
        previous_date = _display_datetime(previous_report.get("generated_at"), time=False)
        zh = (
            f"截至 {today_iso()}，本期共跟踪 {total} 项风险，其中 {active} 项开放或处理中，"
            f"{high} 项为高影响风险（影响程度 ≥ 4），{closed_count} 项已关闭。"
            f"与上期（{previous_date}）相比，新增 {len(new_changes)} 项、"
            f"状态或内容更新 {len(updated_changes)} 项、关闭 {len(resolved_changes)} 项。"
            f"当前重点关注：{top_titles}。"
        )
        en = (
            f"As of {today_iso()}, {total} risks are tracked: {active} open or in progress, "
            f"{high} high-impact (impact ≥ 4) and {closed_count} closed. Since the previous "
            f"report ({previous_date}): {len(new_changes)} added, "
            f"{len(updated_changes)} updated and {len(resolved_changes)} closed. "
            f"Current focus: {top_titles_en}."
        )
    else:
        zh = (
            f"本报告建立首个风险跟踪基线，共记录 {total} 项风险，其中 {active} 项开放或处理中，"
            f"{high} 项为高影响风险（影响程度 ≥ 4），{closed_count} 项已关闭。"
            f"当前重点关注：{top_titles}。后续报告将自动标记新增、更新和已关闭风险。"
        )
        en = (
            f"This report establishes the initial risk baseline with {total} tracked risks: "
            f"{active} open or in progress, {high} high-impact (impact ≥ 4) and {closed_count} closed. "
            f"Current focus: {top_titles_en}. Future reports will automatically flag new, "
            f"updated and closed risks."
        )

    report_title_zh = settings.get("report_title_zh") or "项目风险报告"
    report_title_en = settings.get("report_title_en") or "Project Risk Report"
    scope_zh = "全部风险（含已关闭）" if include_closed else "开放与处理中风险"
    scope_en = "All risks (incl. closed)" if include_closed else "Open & in-progress risks"
    previous_meta = None
    if previous_report:
        previous_meta = {
            "report_code": previous_report.get("report_code"),
            "generated_at": previous_report.get("generated_at"),
            "generated_at_display": _display_datetime(previous_report.get("generated_at")),
        }

    by_category = []
    for category, count in summary["by_category"].items():
        if count:
            by_category.append({
                "category": category,
                "zh": CATEGORY_LABELS[category]["zh"],
                "en": CATEGORY_LABELS[category]["en"],
                "count": count,
            })

    return {
        "schema_version": "1.0",
        "meta": {
            "report_code": None,
            "generated_at": generated_at,
            "generated_at_display": _display_datetime(generated_at),
            "date": generated_at[:10],
            "project_name_zh": settings.get("project_name_zh", ""),
            "project_name_en": settings.get("project_name_en", ""),
            "report_title_zh": report_title_zh,
            "report_title_en": report_title_en,
            "prepared_by": settings.get("prepared_by", ""),
            "scope_zh": scope_zh,
            "scope_en": scope_en,
            "include_closed": include_closed,
        },
        "summary": {
            **summary,
            "by_category_detail": by_category,
            "priority_order": list(PRIORITIES),
        },
        "executive_summary": {"zh": zh, "en": en},
        "highlights": highlights,
        "changes": {
            "has_previous": bool(previous_report),
            "previous": previous_meta,
            "new": new_changes,
            "updated": updated_changes,
            "resolved": resolved_changes,
            "counts": {
                "new": len(new_changes),
                "updated": len(updated_changes),
                "resolved": len(resolved_changes),
                "total": len(new_changes) + len(updated_changes) + len(resolved_changes),
            },
        },
        "risks": risks,
        "definitions": {
            "score": "风险评分 = 影响程度 × 可能性（1–5 × 1–5） / Score = Impact × Likelihood",
            "priority": "P1 ≥ 16；P2 10–15；P3 5–9；P4 ≤ 4",
            "high_impact": "高影响 = 影响程度 ≥ 4 且状态非已关闭 / High impact = impact ≥ 4 and not closed",
        },
    }


def _md_cell(value: Any, default: str = "—") -> str:
    text = str(value or "").strip()
    if not text:
        return default
    return text.replace("|", "\\|").replace("\n", "<br>")


def _bilingual_cell(zh: str, en: str) -> str:
    zh = _md_cell(zh)
    en = _md_cell(en)
    if en and en != zh:
        return f"{zh}<br>{en}"
    return zh


def _short_title(item: dict[str, Any]) -> str:
    title_en = f" / {item.get('title_en')}" if item.get("title_en") else ""
    return f"`{item['risk_code']}` {item['title_zh']}{title_en}"


def render_markdown(report: dict[str, Any]) -> str:
    meta = report["meta"]
    summary = report["summary"]
    changes = report["changes"]
    highlights = report["highlights"]
    risks = report["risks"]
    code = meta.get("report_code") or "DRAFT（尚未归档 / not archived）"
    lines: list[str] = []
    lines.append(f"# {meta['report_title_zh']} / {meta['report_title_en']}")
    lines.append("")
    lines.append(f"**项目 / Project：** {meta['project_name_zh']} / {meta['project_name_en']}  ")
    lines.append(f"**生成时间 / Generated：** {meta['generated_at_display']}  ")
    lines.append(f"**报告编号 / Report ID：** {code}  ")
    lines.append(f"**统计范围 / Scope：** {meta['scope_zh']} / {meta['scope_en']}  ")
    lines.append(f"**编制 / Prepared by：** {meta['prepared_by']}")
    lines.append("")
    lines.append("## 执行摘要 / Executive Summary")
    lines.append("")
    lines.append(report["executive_summary"]["zh"])
    lines.append("")
    lines.append(report["executive_summary"]["en"])
    lines.append("")
    lines.append("## 风险概览 / Risk Snapshot")
    lines.append("")
    lines.append("| 指标 / Metric | 数值 / Value |")
    lines.append("| --- | ---: |")
    lines.append(f"| 跟踪风险 / Tracked risks | {summary['total']} |")
    lines.append(f"| 开放或处理中 / Open or in progress | {summary['active']} |")
    lines.append(f"| 高影响 / High impact | {summary['high_impact']} |")
    lines.append(f"| P1 风险 / P1 risks | {summary['p1_active']} |")
    lines.append(f"| 已关闭 / Closed | {summary['closed']} |")
    lines.append("")
    if changes["has_previous"]:
        previous = changes["previous"]
        lines.append("## 本期变化 / Changes Since Last Report")
        lines.append("")
        lines.append(
            f"对比基线 / Baseline：{previous['report_code']} · {previous['generated_at_display']}  "
        )
        lines.append("")
        lines.append(f"- **新增 / New：** {changes['counts']['new']} 项")
        for item in changes["new"][:8]:
            lines.append(f"  - {_short_title(item)}（{item['priority']} · {item['status_zh']} / {item['status_en']}）")
        lines.append(f"- **更新 / Updated：** {changes['counts']['updated']} 项")
        for item in changes["updated"][:8]:
            if item.get("previous_status") and item["previous_status"] != item["status"]:
                transition = f"{item['previous_status_zh']} → {item['status_zh']} / {item['previous_status_en']} → {item['status_en']}"
            else:
                transition = "内容或评分更新 / Content or score updated"
            lines.append(f"  - {_short_title(item)}（{transition}）")
        lines.append(f"- **本期关闭 / Resolved：** {changes['counts']['resolved']} 项")
        for item in changes["resolved"][:8]:
            lines.append(f"  - {_short_title(item)}（{item['previous_status_zh']} → {item['status_zh']}）")
        lines.append("")
    if highlights:
        lines.append("## 重点关注 / Focus Risks")
        lines.append("")
        for index, item in enumerate(highlights, start=1):
            lines.append(
                f"{index}. **{item['title_zh']} / {item['title_en']}** — "
                f"{item['priority']} · 影响 {item['impact_zh']} {item['impact']}/5 · "
                f"{item['status_zh']} / {item['status_en']} · `{item['risk_code']}`"
            )
        lines.append("")
    lines.append("## 风险清单 / Risk Register")
    lines.append("")
    lines.append("| 编号 / ID | 风险 / Risk | 影响 / Impact | 优先级 / Priority | 状态 / Status | 处理建议 / Response | 负责人 / Owner | 更新 / Updated |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for risk in risks:
        high_flag = "🔴 **高影响 / High**<br>" if risk["high_impact"] else ""
        risk_cell = (
            f"{high_flag}**{_md_cell(risk['title_zh'])}**<br>"
            f"{_md_cell(risk['title_en'])}<br>"
            f"*{_md_cell(risk['category_zh'])} / {_md_cell(risk['category_en'])}*"
        )
        impact_cell = (
            f"{risk['impact_zh']} {risk['impact']}/5<br>{risk['impact_en']}<br>"
            f"可能性 {risk['likelihood']}/5"
        )
        priority_cell = f"**{risk['priority']}** · {risk['score']}"
        status_cell = f"{risk['status_zh']}<br>{risk['status_en']}"
        response_cell = _bilingual_cell(risk["mitigation_zh"], risk["mitigation_en"])
        lines.append(
            "| "
            + " | ".join([
                f"`{risk['risk_code']}`",
                risk_cell,
                impact_cell,
                priority_cell,
                status_cell,
                response_cell,
                _md_cell(risk["owner"]),
                risk["updated_at_display"],
            ])
            + " |"
        )
    lines.append("")
    lines.append("## 口径说明 / Notes")
    lines.append("")
    lines.append(f"- {report['definitions']['score']}")
    lines.append(f"- 优先级 / Priority：{report['definitions']['priority']}")
    lines.append(f"- {report['definitions']['high_impact']}")
    lines.append("- 状态定义 / Status：开放 Open · 处理中 In Progress · 已关闭 Closed")
    lines.append("")
    lines.append("---")
    lines.append("Generated by RiskLens · Claude-assisted project risk reporting")
    lines.append("")
    return "\n".join(lines)


def report_json_bytes(report: dict[str, Any]) -> bytes:
    payload = {
        "schema_version": report["schema_version"],
        "exported_at": now_iso(),
        "generator": "RiskLens 1.0",
        "report": report,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")
    return slug[:80] or "risk-report"