"""CSV / Excel import with validation and duplicate-aware merging."""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import ai, config, repository
from .domain import CATEGORIES, CATEGORY_LABELS, STATUSES, parse_date, parse_tags


class ImportErrorDetail(ValueError):
    """A readable validation error for one imported row."""


HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "risk_code": ("risk_code", "风险编号", "编号", "风险id", "id"),
    "title_zh": ("title_zh", "title", "风险标题", "风险名称", "风险/问题", "风险", "问题"),
    "title_en": ("title_en", "english title", "英文标题"),
    "description_zh": ("description_zh", "description", "风险描述", "问题描述", "描述", "详情"),
    "description_en": ("description_en", "english description", "英文描述"),
    "category": ("category", "类别", "分类", "风险类别"),
    "owner": ("owner", "负责人", "责任人", "处理人"),
    "status": ("status", "状态"),
    "likelihood": ("likelihood", "可能性", "发生概率", "概率"),
    "impact": ("impact", "影响程度", "影响", "严重程度"),
    "mitigation_zh": ("mitigation_zh", "mitigation", "response", "处理建议", "应对措施", "缓解措施", "措施"),
    "mitigation_en": ("mitigation_en", "english response", "英文处理建议"),
    "due_date": ("due_date", "due", "截止日期", "到期日", "目标日期"),
    "tags": ("tags", "标签"),
}


def _normal_heading(value: Any) -> str:
    text = str(value or "").strip().lower().lstrip("\ufeff")
    return re.sub(r"[\s_\-/（）()：:]+", "", text)


ALIAS_LOOKUP: dict[str, str] = {}
for canonical, aliases in HEADER_ALIASES.items():
    ALIAS_LOOKUP[_normal_heading(canonical)] = canonical
    for alias in aliases:
        ALIAS_LOOKUP[_normal_heading(alias)] = canonical


def _resolve_header(value: Any) -> str | None:
    """Match both simple and bilingual headers such as '影响程度 / Impact (1-5)'."""
    raw = str(value or "").strip()
    if not raw:
        return None
    direct = ALIAS_LOOKUP.get(_normal_heading(raw))
    if direct:
        return direct
    for part in re.split(r"[/|\n*（(]", raw):
        found = ALIAS_LOOKUP.get(_normal_heading(part))
        if found:
            return found
    return None

TEMPLATE_HEADERS = [
    ("风险标题* / Risk title", "title_zh"),
    ("英文标题 / English title", "title_en"),
    ("风险描述 / Description", "description_zh"),
    ("英文描述 / English description", "description_en"),
    ("分类 / Category", "category"),
    ("负责人 / Owner", "owner"),
    ("状态 / Status", "status"),
    ("可能性 / Likelihood (1-5)", "likelihood"),
    ("影响程度 / Impact (1-5)", "impact"),
    ("处理建议 / Response", "mitigation_zh"),
    ("英文处理建议 / English response", "mitigation_en"),
    ("截止日期 / Due date", "due_date"),
    ("标签 / Tags", "tags"),
    ("风险编号 / Risk ID (optional)", "risk_code"),
]


def _decode_csv(content: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "utf-16"):
        try:
            text = content.decode(encoding)
            if text.count("\x00") > 2:
                continue
            return text
        except UnicodeDecodeError:
            continue
    raise ImportErrorDetail("无法识别 CSV 编码，请另存为 UTF-8 后重试。")


def _rows_from_csv(content: bytes) -> list[tuple[int, dict[str, Any]]]:
    text = _decode_csv(content)
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    rows = list(reader)
    if not rows:
        return []
    header_index = next((i for i, row in enumerate(rows) if any(str(cell).strip() for cell in row)), None)
    if header_index is None:
        return []
    headers = [str(cell).strip().lstrip("\ufeff") for cell in rows[header_index]]
    result: list[tuple[int, dict[str, Any]]] = []
    for index, row in enumerate(rows[header_index + 1:], start=header_index + 2):
        if not any(str(cell).strip() for cell in row):
            continue
        result.append((index, {headers[i]: row[i] if i < len(row) else "" for i in range(len(headers)) if headers[i]}))
    return result


def _rows_from_xlsx(content: bytes) -> list[tuple[int, dict[str, Any]]]:
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise ImportErrorDetail("Excel 文件无法读取，请确认格式为 .xlsx。") from exc
    sheet = workbook.active
    iterator = sheet.iter_rows(values_only=True)
    header_row: tuple[Any, ...] | None = None
    header_number = 0
    for row_number, row in enumerate(iterator, start=1):
        if any(cell not in (None, "") for cell in row):
            header_row = row
            header_number = row_number
            break
    if header_row is None:
        return []
    headers = [str(cell).strip() if cell is not None else "" for cell in header_row]
    result: list[tuple[int, dict[str, Any]]] = []
    for row_number, row in enumerate(iterator, start=header_number + 1):
        if not any(cell not in (None, "") for cell in row):
            continue
        result.append((
            row_number,
            {headers[i]: row[i] if i < len(row) else "" for i in range(len(headers)) if headers[i]},
        ))
    workbook.close()
    return result


def _map_headers(raw: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    mapped: dict[str, Any] = {}
    unknown: list[str] = []
    for header, value in raw.items():
        canonical = _resolve_header(header)
        if canonical is None:
            if str(header).strip():
                unknown.append(str(header).strip())
            continue
        mapped[canonical] = value
    return mapped, unknown


def _parse_score(value: Any, label: str) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    raw = str(value).strip().lower()
    word_map = {
        "1": 1, "2": 2, "3": 3, "4": 4, "5": 5,
        "极低": 1, "very low": 1, "很低": 1,
        "低": 2, "low": 2,
        "中": 3, "medium": 3, "moderate": 3,
        "高": 4, "high": 4,
        "极高": 5, "critical": 5, "very high": 5, "严重": 5,
    }
    if raw in word_map:
        return word_map[raw]
    match = re.search(r"[1-5]", raw)
    if match:
        return int(match.group(0))
    raise ImportErrorDetail(f"{label}必须是 1-5 之间的整数（也可填写 高/中/低）。")


def _parse_category(value: Any) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    raw = str(value).strip().lower()
    if raw in CATEGORIES:
        return raw
    for key, labels in CATEGORY_LABELS.items():
        if raw in (labels["zh"].lower(), labels["en"].lower()):
            return key
    aliases = {
        "交付": "schedule", "进度计划": "schedule",
        "费用": "cost", "预算": "cost",
        "缺陷": "quality", "测试": "quality",
        "人力": "resource", "人员": "resource",
        "供应商": "external", "厂商": "external", "外部": "external",
        "安全": "compliance", "法务": "compliance",
        "需求": "scope", "需求变更": "scope",
        "tech": "technical", "vendor": "external", "legal": "compliance",
        "resource management": "resource",
    }
    return aliases.get(raw, "other")


def _parse_status(value: Any) -> str | None:
    if value is None or str(value).strip() == "":
        return None
    raw = str(value).strip().lower().replace("-", "_")
    aliases = {
        "open": "open", "开放": "open", "待处理": "open", "未开始": "open",
        "pending": "open", "new": "open", "新增": "open",
        "in_progress": "in_progress", "in progress": "in_progress",
        "处理中": "in_progress", "进行中": "in_progress", "应对中": "in_progress",
        "mitigating": "in_progress", "active": "in_progress",
        "closed": "closed", "关闭": "closed", "已关闭": "closed", "完成": "closed",
        "resolved": "closed", "done": "closed",
    }
    if raw not in aliases:
        raise ImportErrorDetail("状态仅支持：开放 / 处理中 / 已关闭（Open / In Progress / Closed）。")
    return aliases[raw]


def _normalise_row(raw: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    mapped, unknown = _map_headers(raw)
    values: dict[str, Any] = {}
    title = str(mapped.get("title_zh") or "").strip()
    if not title:
        raise ImportErrorDetail("缺少风险标题（title_zh / 风险标题）。")
    values["title_zh"] = title[:160]
    for field in ("title_en", "description_zh", "description_en", "owner", "mitigation_zh", "mitigation_en"):
        value = mapped.get(field)
        if value is not None and str(value).strip() != "":
            values[field] = str(value).strip()[:8000]

    category = _parse_category(mapped.get("category"))
    if category:
        values["category"] = category
    status = _parse_status(mapped.get("status"))
    if status:
        values["status"] = status
    impact = _parse_score(mapped.get("impact"), "影响程度 / Impact")
    if impact is not None:
        values["impact"] = impact
    likelihood = _parse_score(mapped.get("likelihood"), "可能性 / Likelihood")
    if likelihood is not None:
        values["likelihood"] = likelihood

    due = mapped.get("due_date")
    if isinstance(due, (datetime, date)):
        values["due_date"] = parse_date(due)
    elif due is not None and str(due).strip() != "":
        values["due_date"] = parse_date(due)

    tags = parse_tags(mapped.get("tags"))
    if tags:
        values["tags"] = tags

    raw_code = mapped.get("risk_code")
    if raw_code is not None and str(raw_code).strip():
        values["risk_code"] = str(raw_code).strip()[:40]
    if not values.get("title_en"):
        values.pop("title_en", None)
    if not values.get("description_en"):
        values.pop("description_en", None)
    return values, unknown


def preview_input(file_name: str, content: bytes) -> dict[str, Any]:
    """Parse + validate without writing. Useful for API diagnostics and tests."""
    if len(content) > config.MAX_UPLOAD_BYTES:
        raise ImportErrorDetail(f"文件超过 {config.MAX_UPLOAD_BYTES // 1024 // 1024} MB 限制。")
    suffix = file_name.lower().rsplit(".", 1)[-1] if "." in file_name else ""
    if suffix in ("xlsx", "xlsm"):
        raw_rows = _rows_from_xlsx(content)
    elif suffix in ("csv", "txt"):
        raw_rows = _rows_from_csv(content)
    elif suffix == "xls":
        raise ImportErrorDetail("暂不支持旧版 .xls，请在 Excel 中另存为 .xlsx 或 CSV。")
    else:
        raise ImportErrorDetail("仅支持 .csv、.xlsx 文件。")
    if len(raw_rows) > config.MAX_IMPORT_ROWS:
        raise ImportErrorDetail(f"单次最多导入 {config.MAX_IMPORT_ROWS} 行。")
    if not raw_rows:
        raise ImportErrorDetail("文件中没有可导入的数据行。")
    parsed: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    unknown_headers: set[str] = set()
    for row_number, raw in raw_rows:
        try:
            values, unknown = _normalise_row(raw)
            unknown_headers.update(unknown)
            parsed.append({"row_number": row_number, "values": values})
        except ImportErrorDetail as exc:
            errors.append({"row_number": row_number, "error": str(exc)})
    if not parsed and errors:
        raise ImportErrorDetail("没有校验通过的数据行：" + "；".join(
            f"第 {item['row_number']} 行 {item['error']}" for item in errors[:3]
        ))
    return {
        "rows": parsed,
        "row_errors": errors,
        "unknown_headers": sorted(unknown_headers),
        "total_rows": len(raw_rows),
    }


def _analysis_enrichment(values: dict[str, Any], existing: dict[str, Any] | None) -> dict[str, Any]:
    payload = {**(existing or {}), **values}
    analysis = ai.analyse(payload)
    enriched: dict[str, Any] = {}
    if not payload.get("title_en") and analysis.get("title_en"):
        enriched["title_en"] = analysis["title_en"]
    if not payload.get("description_en") and analysis.get("description_en"):
        enriched["description_en"] = analysis["description_en"]
    if not payload.get("mitigation_zh") and analysis.get("suggestion_zh"):
        enriched["mitigation_zh"] = analysis["suggestion_zh"]
    if not payload.get("mitigation_en") and analysis.get("suggestion_en"):
        enriched["mitigation_en"] = analysis["suggestion_en"]
    if existing is None:
        if "category" not in values and analysis.get("category"):
            enriched["category"] = analysis["category"]
        if "impact" not in values and analysis.get("suggested_impact"):
            enriched["impact"] = analysis["suggested_impact"]
        if "likelihood" not in values and analysis.get("suggested_likelihood"):
            enriched["likelihood"] = analysis["suggested_likelihood"]
    return enriched


def import_rows(
    *,
    file_name: str,
    content: bytes,
    mode: str = "merge",
    auto_analyze: bool = False,
    actor: str = "import",
) -> dict[str, Any]:
    if mode not in ("merge", "skip"):
        raise ImportErrorDetail("导入模式必须是 merge 或 skip。")
    parsed = preview_input(file_name, content)
    outcomes: list[dict[str, Any]] = []
    created = updated = skipped = failed = 0
    errors = list(parsed["row_errors"])
    used_ai = 0

    for item in parsed["rows"]:
        row_number = item["row_number"]
        values = item["values"]
        try:
            explicit_code = values.pop("risk_code", None)
            existing = None
            code_match = None
            if explicit_code:
                existing = repository.find_by_code(str(explicit_code))
                code_match = str(explicit_code)
            if existing is None:
                match = repository.find_similar_risk(
                    str(values.get("title_zh") or ""),
                    str(values.get("title_en") or ""),
                )
                if match:
                    existing = repository.get_risk(int(match["id"]))
                    code_match = match["risk_code"]
                    confidence = match["confidence"]
                else:
                    confidence = None
            else:
                confidence = 1.0

            if existing and mode == "skip":
                skipped += 1
                outcomes.append({
                    "row_number": row_number, "action": "skipped",
                    "risk_code": existing["risk_code"], "title": existing["title_zh"],
                    "message": "已存在相同风险，按设置跳过。",
                    "confidence": confidence,
                })
                continue

            if auto_analyze:
                values = {**values, **_analysis_enrichment(values, existing)}
                used_ai += 1

            if existing:
                risk = repository.update_risk(
                    int(existing["id"]), values, actor=actor
                )
                updated += 1
                outcomes.append({
                    "row_number": row_number, "action": "updated",
                    "risk_id": existing["id"], "risk_code": risk["risk_code"],
                    "title": risk["title_zh"], "matched_code": code_match,
                    "confidence": confidence,
                    "message": "匹配到已有风险并更新。",
                })
            else:
                risk = repository.create_risk(values, source="import", actor=actor)
                created += 1
                outcomes.append({
                    "row_number": row_number, "action": "created",
                    "risk_id": risk["id"], "risk_code": risk["risk_code"],
                    "title": risk["title_zh"], "confidence": confidence,
                    "message": "已创建新风险。",
                })
        except Exception as exc:
            failed += 1
            errors.append({"row_number": row_number, "error": str(exc)})

    summary = {
        "file_name": file_name,
        "mode": mode,
        "total_rows": parsed["total_rows"],
        "created": created,
        "updated": updated,
        "skipped": skipped,
        "failed": failed + len(parsed["row_errors"]),
        "auto_analyzed": used_ai,
        "unknown_headers": parsed["unknown_headers"],
    }
    repository.record_audit_event(
        entity_type="import",
        entity_id=None,
        action="imported",
        actor=actor,
        summary_zh=(
            f"批量导入 {file_name}：新建 {created} 项、更新 {updated} 项、"
            f"跳过 {skipped} 项、失败 {summary['failed']} 项"
        ),
        summary_en=(
            f"Imported {file_name}: {created} created, {updated} updated, "
            f"{skipped} skipped, {summary['failed']} failed"
        ),
        metadata={"summary": summary, "outcomes": outcomes, "errors": errors[:20]},
    )
    return {"summary": summary, "outcomes": outcomes, "errors": errors}


def template_workbook() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "风险导入"
    header_fill = PatternFill("solid", fgColor="1D5A45")
    header_font = Font(color="FFFFFF", bold=True)
    for column, (label, _) in enumerate(TEMPLATE_HEADERS, start=1):
        cell = sheet.cell(row=1, column=column, value=label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        sheet.column_dimensions[get_column_letter(column)].width = max(16, min(34, len(label) + 6))
    samples = [
        [
            "支付渠道合规复核未完成", "Payment provider compliance review pending",
            "第三方支付渠道的资质复核尚未完成，可能影响上线审批。",
            "Provider due-diligence is incomplete and may block launch approval.",
            "合规", "李婧", "处理中", 4, 3,
            "由合规负责人本周拉通法务，补齐材料并取得书面结论。",
            "Compliance lead to close the evidence gaps and obtain written approval this week.",
            "2026-12-15", "上线,合规", "",
        ],
        [
            "核心接口联调延后", "Core API integration delayed",
            "接口契约仍有 2 个字段未确认，联调窗口顺延 3 天。",
            "Two contract fields remain unconfirmed; integration slips by three days.",
            "技术", "陈默", "开放", 5, 4,
            "冻结接口契约，按日跟踪未决字段并保留回滚开关。",
            "Freeze the API contract, track open fields daily and keep a rollback switch.",
            "2026-12-08", "接口,里程碑", "",
        ],
    ]
    for row_index, sample in enumerate(samples, start=2):
        for column, value in enumerate(sample, start=1):
            sheet.cell(row=row_index, column=column, value=value)
    sheet.freeze_panes = "A2"
    sheet.row_dimensions[1].height = 32

    help_sheet = workbook.create_sheet("填写说明")
    help_sheet.column_dimensions["A"].width = 26
    help_sheet.column_dimensions["B"].width = 90
    guide = [
        ("必填 / Required", "风险标题 title_zh"),
        ("评分 / Scores", "可能性、影响程度均为 1-5；也可填 高/中/低 或 High/Medium/Low。"),
        ("状态 / Status", "开放 Open / 处理中 In Progress / 已关闭 Closed。"),
        ("分类 / Category", "进度、成本、质量、资源、技术、外部、合规、范围、其他，或对应英文。"),
        ("重复识别 / Dedup", "导入时先按风险编号，再按标题相似度匹配；默认更新已有风险，历史版本会完整记录。"),
        ("日期 / Date", "建议使用 YYYY-MM-DD；Excel 日期格式也可自动识别。"),
        ("说明 / Note", "删除示例行后再填写自己的数据；单次最多 500 行、8 MB。"),
    ]
    for row_index, (key, value) in enumerate(guide, start=1):
        help_sheet.cell(row=row_index, column=1, value=key).font = Font(bold=True, color="1D5A45")
        help_sheet.cell(row=row_index, column=2, value=value).alignment = Alignment(wrap_text=True)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()