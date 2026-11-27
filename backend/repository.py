"""Data access for risks, change logs, reports and settings.

Every write goes through this module so the audit log is never bypassed.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from difflib import SequenceMatcher
from typing import Any

from .database import db
from .domain import (
    CATEGORY_LABELS,
    CATEGORIES,
    DEFAULT_SETTINGS,
    STATUS_LABELS,
    STATUS_ORDER,
    STATUSES,
    compute_priority,
    is_high_impact,
    json_dumps,
    normalize_text,
    now_iso,
    parse_tags,
    status_summary,
)

RISK_WRITABLE_FIELDS = (
    "title_zh", "title_en", "description_zh", "description_en", "category",
    "owner", "status", "likelihood", "impact", "mitigation_zh",
    "mitigation_en", "due_date", "tags",
)


def _safe_json(value: str | None) -> Any:
    if not value:
        return None
    try:
        return json.loads(value)
    except (ValueError, TypeError):
        return value


def row_to_risk(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    data = dict(row)
    tags = parse_tags(data.pop("tags_json", "[]"))
    data["tags"] = tags
    data["high_impact"] = is_high_impact(
        int(data.get("impact") or 0), str(data.get("status") or "open")
    )
    data["status_label"] = STATUS_LABELS.get(str(data.get("status")), {})
    data["category_label"] = CATEGORY_LABELS.get(str(data.get("category")), {})
    data["has_ai"] = bool(data.get("ai_model"))
    return data


def _risk_snapshot(risk: dict[str, Any]) -> dict[str, Any]:
    """A stable, JSON-safe representation used by change logs."""
    fields = (
        "id", "risk_code", "title_zh", "title_en", "description_zh",
        "description_en", "category", "owner", "status", "likelihood",
        "impact", "score", "priority", "mitigation_zh", "mitigation_en",
        "due_date", "tags", "source", "revision", "created_at", "updated_at",
    )
    return {field: risk.get(field) for field in fields if field in risk}


def _audit(
    conn: sqlite3.Connection,
    *,
    entity_type: str,
    entity_id: str | int | None,
    action: str,
    actor: str,
    summary_zh: str,
    summary_en: str,
    before: Any = None,
    after: Any = None,
    metadata: Any = None,
    when: str | None = None,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO audit_logs
            (timestamp, entity_type, entity_id, action, actor, summary_zh,
             summary_en, before_json, after_json, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            when or now_iso(), entity_type,
            str(entity_id) if entity_id is not None else None,
            action, actor, summary_zh, summary_en,
            json_dumps(before) if before is not None else None,
            json_dumps(after) if after is not None else None,
            json_dumps(metadata) if metadata is not None else None,
        ),
    )
    return int(cur.lastrowid)


def _get_in(conn: sqlite3.Connection, risk_id: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM risks WHERE id = ?", (risk_id,)).fetchone()
    return row_to_risk(row) if row else None


def get_risk(risk_id: int) -> dict[str, Any] | None:
    with db() as conn:
        return _get_in(conn, risk_id)


def create_risk(
    payload: dict[str, Any],
    *,
    source: str = "manual",
    actor: str = "user",
    when: str | None = None,
) -> dict[str, Any]:
    title_zh = str(payload.get("title_zh") or "").strip()
    if not title_zh:
        raise ValueError("Risk title (title_zh) is required.")
    timestamp = when or now_iso()
    try:
        year = datetime.fromisoformat(timestamp).year
    except ValueError:
        year = datetime.now().year
    likelihood = max(1, min(5, int(payload.get("likelihood") or 3)))
    impact = max(1, min(5, int(payload.get("impact") or 3)))
    score = likelihood * impact
    status = str(payload.get("status") or "open")
    if status not in STATUSES:
        status = "open"
    closed_at = timestamp if status == "closed" else None
    tags = parse_tags(payload.get("tags"))
    columns = {
        "title_zh": title_zh,
        "title_en": str(payload.get("title_en") or "").strip(),
        "description_zh": str(payload.get("description_zh") or "").strip(),
        "description_en": str(payload.get("description_en") or "").strip(),
        "category": payload.get("category") if payload.get("category") in CATEGORIES else "other",
        "owner": str(payload.get("owner") or "").strip(),
        "status": status,
        "likelihood": likelihood,
        "impact": impact,
        "score": score,
        "priority": compute_priority(score),
        "mitigation_zh": str(payload.get("mitigation_zh") or "").strip(),
        "mitigation_en": str(payload.get("mitigation_en") or "").strip(),
        "due_date": (str(payload.get("due_date")).strip() or None) if payload.get("due_date") else None,
        "tags_json": json_dumps(tags),
        "source": source,
        "closed_at": closed_at,
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    with db() as conn:
        placeholders = ", ".join("?" for _ in columns)
        cur = conn.execute(
            f"INSERT INTO risks ({', '.join(columns)}) VALUES ({placeholders})",
            tuple(columns.values()),
        )
        risk_id = int(cur.lastrowid)
        risk_code = f"RSK-{year}-{risk_id:03d}"
        conn.execute("UPDATE risks SET risk_code = ? WHERE id = ?", (risk_code, risk_id))
        risk = _get_in(conn, risk_id)
        assert risk is not None
        _audit(
            conn,
            entity_type="risk",
            entity_id=risk_id,
            action="created",
            actor=actor,
            summary_zh=f"创建风险 {risk_code} · {title_zh}",
            summary_en=f"Risk created {risk_code} · {risk.get('title_en') or title_zh}",
            after=_risk_snapshot(risk),
            metadata={"source": source},
            when=timestamp,
        )
        return risk


def update_risk(
    risk_id: int,
    changes: dict[str, Any],
    *,
    actor: str = "user",
    when: str | None = None,
) -> dict[str, Any] | None:
    timestamp = when or now_iso()
    with db() as conn:
        current = _get_in(conn, risk_id)
        if current is None:
            return None

        new_values: dict[str, Any] = {}
        changed_fields: list[str] = []
        for field in RISK_WRITABLE_FIELDS:
            if field not in changes:
                continue
            value = changes[field]
            if field == "tags":
                value = parse_tags(value)
                old_value = current.get("tags", [])
            else:
                if value is None and field != "due_date":
                    continue
                value = str(value).strip() if isinstance(value, str) else value
                old_value = current.get(field)

            if field == "title_zh" and not value:
                continue
            if field in ("likelihood", "impact"):
                value = max(1, min(5, int(value)))
            if field == "category" and value not in CATEGORIES:
                value = "other"
            if field == "status" and value not in STATUSES:
                continue
            if old_value == value:
                continue
            new_values[field] = value
            changed_fields.append(field)

        if not new_values:
            return current

        likelihood = int(new_values.get("likelihood", current["likelihood"]))
        impact = int(new_values.get("impact", current["impact"]))
        old_score = int(current["score"])
        score = likelihood * impact
        priority = compute_priority(score)
        if score != old_score:
            if "score" not in changed_fields:
                changed_fields.append("score")
            new_values["score"] = score
        if priority != current["priority"]:
            if "priority" not in changed_fields:
                changed_fields.append("priority")
            new_values["priority"] = priority

        status = str(new_values.get("status", current["status"]))
        if "status" in new_values:
            if status == "closed":
                new_values["closed_at"] = timestamp
            elif current.get("closed_at"):
                new_values["closed_at"] = None

        new_values["revision"] = int(current["revision"]) + 1
        new_values["updated_at"] = timestamp
        changed_fields.append("revision")

        assignments = ", ".join(f"{field} = ?" for field in new_values)
        conn.execute(
            f"UPDATE risks SET {assignments} WHERE id = ?",
            (*new_values.values(), risk_id),
        )
        after = _get_in(conn, risk_id)
        assert after is not None
        summary_before = {key: current.get(key) for key in changed_fields}
        summary_after = {key: after.get(key) for key in changed_fields}
        summary_zh, summary_en = status_summary(summary_before, summary_after)
        _audit(
            conn,
            entity_type="risk",
            entity_id=risk_id,
            action="updated",
            actor=actor,
            summary_zh=summary_zh,
            summary_en=summary_en,
            before=_risk_snapshot(current),
            after=_risk_snapshot(after),
            metadata={"changed_fields": [f for f in changed_fields if f != "revision"]},
            when=timestamp,
        )
        return after


def list_risks() -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            """
            SELECT * FROM risks
            ORDER BY
                CASE status WHEN 'closed' THEN 1 ELSE 0 END,
                impact DESC, score DESC, updated_at DESC, id ASC
            """
        ).fetchall()
    return [row_to_risk(row) for row in rows]


def summarize(risks: list[dict[str, Any]]) -> dict[str, Any]:
    by_status = {status: 0 for status in STATUSES}
    by_category = {category: 0 for category in CATEGORIES}
    for risk in risks:
        by_status[risk["status"]] = by_status.get(risk["status"], 0) + 1
        by_category[risk["category"]] = by_category.get(risk["category"], 0) + 1
    active = by_status["open"] + by_status["in_progress"]
    high_impact = sum(
        1 for risk in risks if risk["high_impact"] and risk["status"] != "closed"
    )
    p1_active = sum(
        1 for risk in risks if risk["priority"] == "P1" and risk["status"] != "closed"
    )
    return {
        "total": len(risks),
        "active": active,
        "open": by_status["open"],
        "in_progress": by_status["in_progress"],
        "closed": by_status["closed"],
        "high_impact": high_impact,
        "p1_active": p1_active,
        "by_status": by_status,
        "by_category": by_category,
    }


def find_similar_risk(
    title_zh: str,
    title_en: str = "",
    *,
    exclude_id: int | None = None,
    threshold: float = 0.74,
) -> dict[str, Any] | None:
    """Find the most likely historical counterpart for an incoming risk."""
    target_zh = normalize_text(title_zh)
    target_en = normalize_text(title_en).lower()
    if not target_zh and not target_en:
        return None
    best: tuple[float, dict[str, Any]] | None = None
    for risk in list_risks():
        if exclude_id and int(risk["id"]) == int(exclude_id):
            continue
        existing_zh = normalize_text(risk.get("title_zh") or "")
        existing_en = normalize_text(risk.get("title_en") or "").lower()
        ratio = 0.0
        if target_zh and existing_zh:
            ratio = max(ratio, SequenceMatcher(None, target_zh, existing_zh).ratio())
            if target_zh == existing_zh:
                ratio = 1.0
            elif (target_zh in existing_zh or existing_zh in target_zh):
                shorter = min(len(target_zh), len(existing_zh))
                longer = max(len(target_zh), len(existing_zh))
                if shorter / max(longer, 1) >= 0.55:
                    ratio = max(ratio, 0.86)
        if target_en and existing_en:
            en_ratio = SequenceMatcher(None, target_en, existing_en).ratio()
            ratio = max(ratio, en_ratio * 0.96)
        if ratio >= threshold and (best is None or ratio > best[0]):
            best = (ratio, risk)
    if best is None:
        return None
    ratio, risk = best
    return {
        "id": risk["id"],
        "risk_code": risk["risk_code"],
        "title_zh": risk["title_zh"],
        "title_en": risk["title_en"],
        "status": risk["status"],
        "confidence": round(ratio, 2),
    }


def find_by_code(risk_code: str) -> dict[str, Any] | None:
    if not risk_code:
        return None
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM risks WHERE lower(risk_code) = lower(?)",
            (risk_code.strip(),),
        ).fetchone()
        return row_to_risk(row) if row else None


def risk_history(risk_id: int, limit: int = 100) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            """
            SELECT * FROM audit_logs
            WHERE entity_type = 'risk' AND entity_id = ?
            ORDER BY id DESC LIMIT ?
            """,
            (str(risk_id), limit),
        ).fetchall()
    return [_audit_row(row) for row in rows]


def _audit_row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["before"] = _safe_json(data.pop("before_json", None))
    data["after"] = _safe_json(data.pop("after_json", None))
    data["metadata"] = _safe_json(data.pop("metadata_json", None))
    return data


def list_activity(limit: int = 120, before_id: int | None = None) -> dict[str, Any]:
    limit = max(1, min(500, limit))
    with db() as conn:
        if before_id:
            rows = conn.execute(
                "SELECT * FROM audit_logs WHERE id < ? ORDER BY id DESC LIMIT ?",
                (before_id, limit + 1),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?",
                (limit + 1,),
            ).fetchall()
    has_more = len(rows) > limit
    rows = rows[:limit]
    return {
        "items": [_audit_row(row) for row in rows],
        "has_more": has_more,
        "next_before_id": rows[-1]["id"] if has_more and rows else None,
    }


def record_audit_event(
    *,
    entity_type: str,
    entity_id: str | int | None,
    action: str,
    actor: str,
    summary_zh: str,
    summary_en: str,
    metadata: Any = None,
) -> None:
    with db() as conn:
        _audit(
            conn,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor=actor,
            summary_zh=summary_zh,
            summary_en=summary_en,
            metadata=metadata,
        )


def get_settings() -> dict[str, str]:
    settings = dict(DEFAULT_SETTINGS)
    with db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    for row in rows:
        settings[row["key"]] = row["value"]
    return settings


def update_settings(changes: dict[str, str], actor: str = "user") -> dict[str, str]:
    current = get_settings()
    filtered = {
        key: value for key, value in changes.items()
        if key in DEFAULT_SETTINGS and value is not None and value != current.get(key)
    }
    if not filtered:
        return current
    timestamp = now_iso()
    with db() as conn:
        for key, value in filtered.items():
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (key, value, timestamp),
            )
        _audit(
            conn,
            entity_type="settings",
            entity_id="report",
            action="updated",
            actor=actor,
            summary_zh="更新报告与项目设置",
            summary_en="Updated report and project settings",
            before={key: current.get(key) for key in filtered},
            after=filtered,
            when=timestamp,
        )
    return get_settings()


def _report_code(conn: sqlite3.Connection, report_id: int, generated_at: str) -> str:
    try:
        stamp = datetime.fromisoformat(generated_at).strftime("%Y%m%d-%H%M%S")
    except ValueError:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"RPT-{stamp}-{report_id:03d}"


def save_report(
    report: dict[str, Any],
    *,
    formats: str,
    filters: dict[str, Any],
    file_paths: dict[str, str] | None = None,
    actor: str = "user",
    generated_at: str | None = None,
    is_baseline: bool = False,
    report_code: str | None = None,
) -> dict[str, Any]:
    when = generated_at or now_iso()
    summary = report["summary"]
    with db() as conn:
        placeholder_code = f"TMP-{datetime.now().strftime('%f')}-{id(report)}"
        cur = conn.execute(
            """
            INSERT INTO reports
                (report_code, generated_at, formats, filters_json, risk_count,
                 high_impact_count, active_count, closed_count, summary_zh,
                 summary_en, file_paths_json, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                placeholder_code, when, formats, json_dumps(filters),
                summary["total"], summary["high_impact"],
                summary["active"], summary["closed"],
                report["executive_summary"]["zh"],
                report["executive_summary"]["en"],
                json_dumps(file_paths or {}), actor,
            ),
        )
        report_id = int(cur.lastrowid)
        final_code = report_code or _report_code(conn, report_id, when)
        conn.execute(
            "UPDATE reports SET report_code = ? WHERE id = ?",
            (final_code, report_id),
        )
        for risk in report["risks"]:
            conn.execute(
                """
                INSERT INTO report_items
                    (report_id, risk_id, risk_code, title_zh, title_en,
                     revision, status, impact, score, priority, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report_id, risk["id"], risk["risk_code"], risk["title_zh"],
                    risk.get("title_en") or "", risk["revision"], risk["status"],
                    risk["impact"], risk["score"], risk["priority"],
                    risk["updated_at"],
                ),
            )
        _audit(
            conn,
            entity_type="report",
            entity_id=final_code,
            action="baseline_created" if is_baseline else "exported",
            actor=actor,
            summary_zh=(
                f"建立报告基线 {final_code}"
                if is_baseline else f"生成风险报告 {final_code}"
            ),
            summary_en=(
                f"Report baseline created {report_code}"
                if is_baseline else f"Risk report generated {final_code}"
            ),
            metadata={
                "report_id": report_id,
                "formats": formats,
                "filters": filters,
                "file_paths": file_paths or {},
            },
            when=when,
        )
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return _report_row(row)


def _report_row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["filters"] = _safe_json(data.pop("filters_json", "{}")) or {}
    data["file_paths"] = _safe_json(data.pop("file_paths_json", "{}")) or {}
    data["format_list"] = [item for item in (data.get("formats") or "").split(",") if item]
    return data


def update_report_files(report_id: int, file_paths: dict[str, str]) -> None:
    with db() as conn:
        conn.execute(
            "UPDATE reports SET file_paths_json = ? WHERE id = ?",
            (json_dumps(file_paths), report_id),
        )


def get_report(report_id: int) -> dict[str, Any] | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if row is None:
            return None
        items = conn.execute(
            "SELECT * FROM report_items WHERE report_id = ? ORDER BY risk_id",
            (report_id,),
        ).fetchall()
    data = _report_row(row)
    data["items"] = [dict(item) for item in items]
    return data


def get_report_by_code(report_code: str) -> dict[str, Any] | None:
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM reports WHERE report_code = ?", (report_code,)
        ).fetchone()
        if row is None:
            return None
        items = conn.execute(
            "SELECT * FROM report_items WHERE report_id = ? ORDER BY risk_id",
            (row["id"],),
        ).fetchall()
    data = _report_row(row)
    data["items"] = [dict(item) for item in items]
    return data


def latest_report(before_id: int | None = None) -> dict[str, Any] | None:
    with db() as conn:
        if before_id:
            row = conn.execute(
                "SELECT * FROM reports WHERE id < ? ORDER BY id DESC LIMIT 1",
                (before_id,),
            ).fetchone()
        else:
            row = conn.execute("SELECT * FROM reports ORDER BY id DESC LIMIT 1").fetchone()
        if row is None:
            return None
        items = conn.execute(
            "SELECT * FROM report_items WHERE report_id = ?",
            (row["id"],),
        ).fetchall()
    data = _report_row(row)
    data["items"] = [dict(item) for item in items]
    return data


def list_reports(limit: int = 20) -> list[dict[str, Any]]:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM reports ORDER BY id DESC LIMIT ?", (max(1, min(100, limit)),)
        ).fetchall()
    return [_report_row(row) for row in rows]


def risk_count() -> int:
    with db() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM risks").fetchone()
    return int(row["n"])


def purge_all() -> None:
    """Used only by the explicit demo-reset CLI, never by a web request."""
    with db() as conn:
        for table in ("report_items", "reports", "audit_logs", "risks"):
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('risks', 'reports', 'audit_logs')")
        conn.execute("DELETE FROM settings")
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                (key, value, now_iso()),
            )