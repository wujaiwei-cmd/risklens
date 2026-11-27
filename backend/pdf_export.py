"""Print-ready bilingual PDF rendering (landscape A4).

Uses ReportLab's built-in Simplified Chinese CID font so no font files need to
be bundled. High-impact risks are shaded and marked explicitly, making the PDF
suitable for weekly packs or a slide appendix without further editing.
"""

from __future__ import annotations

import io
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

FONT = "STSong-Light"
pdfmetrics.registerFont(UnicodeCIDFont(FONT))

INK = colors.HexColor("#19271F")
MUTED = colors.HexColor("#6F7D74")
LINE = colors.HexColor("#DCDDD5")
FOREST = colors.HexColor("#1D5A45")
FOREST_SOFT = colors.HexColor("#E9F0EA")
PAPER = colors.HexColor("#F7F5EF")
AMBER = colors.HexColor("#B9742A")
RED = colors.HexColor("#B64A3C")
RED_SOFT = colors.HexColor("#FBEDE8")
CLOSED_SOFT = colors.HexColor("#F1F2EE")
WHITE = colors.white

PAGE_WIDTH, PAGE_HEIGHT = landscape(A4)
MARGIN = 30
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN


def _style(
    name: str,
    size: float,
    leading: float,
    color: colors.Color = INK,
    *,
    space_before: float = 0,
    space_after: float = 0,
    alignment: int = TA_LEFT,
) -> ParagraphStyle:
    return ParagraphStyle(
        name,
        fontName=FONT,
        fontSize=size,
        leading=leading,
        textColor=color,
        spaceBefore=space_before,
        spaceAfter=space_after,
        alignment=alignment,
        wordWrap="CJK",
    )


STYLES = {
    "title": _style("rl-title", 24, 29, INK, space_after=2),
    "title_en": _style("rl-title-en", 12.5, 16, FOREST, space_after=8),
    "eyebrow": _style("rl-eyebrow", 7.2, 9, AMBER, space_after=4),
    "meta": _style("rl-meta", 7.6, 11, MUTED),
    "section": _style("rl-section", 12, 15, INK, space_before=9, space_after=5),
    "section_en": _style("rl-section-en", 7.6, 10, MUTED, space_after=5),
    "body_zh": _style("rl-body-zh", 8.8, 14, INK, space_after=4),
    "body_en": _style("rl-body-en", 7.9, 12.3, MUTED, space_after=9),
    "small": _style("rl-small", 7.1, 10, MUTED),
    "stat_num": _style("rl-stat-num", 18, 21, FOREST),
    "stat_label": _style("rl-stat-label", 7, 9, MUTED),
    "stat_label_alert": _style("rl-stat-label-alert", 7, 9, RED),
    "stat_num_alert": _style("rl-stat-num-alert", 18, 21, RED),
    "table_head": _style("rl-table-head", 6.7, 9, WHITE),
    "table_body": _style("rl-table-body", 6.7, 9.2, INK),
    "table_body_muted": _style("rl-table-body-muted", 6.7, 9.2, MUTED),
    "table_code": _style("rl-table-code", 6.6, 9, FOREST),
    "table_small": _style("rl-table-small", 6.0, 8.3, MUTED),
    "tag": _style("rl-tag", 5.8, 7.3, RED),
    "focus_title": _style("rl-focus-title", 7.6, 10.2, INK),
    "focus_meta": _style("rl-focus-meta", 6.5, 8.7, MUTED),
    "focus_priority": _style("rl-focus-priority", 10, 12, RED),
    "note": _style("rl-note", 6.4, 9, MUTED),
}


def _p(value: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(value, style)


def _e(value: Any) -> str:
    return escape(str(value or "")).replace("\n", "<br/>")


def _bilingual(zh: str, en: str, zh_style: ParagraphStyle, en_style: ParagraphStyle) -> str:
    zh_text = _e(zh)
    en_text = _e(en)
    if en_text and en_text != zh_text:
        return f'{zh_text}<br/><font color="#6F7D74">{en_text}</font>'
    return zh_text or "—"


def _header_footer(report: dict[str, Any]):
    meta = report["meta"]
    code = meta.get("report_code") or "PREVIEW"

    def draw(canvas, doc):
        canvas.saveState()
        canvas.setTitle(f"{meta['report_title_zh']} / {meta['report_title_en']}")
        canvas.setAuthor(meta.get("prepared_by") or "RiskLens")
        canvas.setSubject("Project risk register and mitigation report")
        canvas.setFillColor(FOREST)
        canvas.setFont(FONT, 7)
        canvas.drawString(MARGIN, PAGE_HEIGHT - 23, "RISKLENS  ·  PROJECT RISK REPORT")
        canvas.setFillColor(MUTED)
        canvas.drawRightString(
            PAGE_WIDTH - MARGIN,
            PAGE_HEIGHT - 23,
            f"{meta['project_name_zh']} / {meta['project_name_en']}",
        )
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, PAGE_HEIGHT - 30, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 30)
        canvas.line(MARGIN, 27, PAGE_WIDTH - MARGIN, 27)
        canvas.setFont(FONT, 6.3)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 17, f"{code}  ·  Generated {meta['generated_at_display']}")
        canvas.setFillColor(colors.HexColor("#8C978F"))
        canvas.drawCentredString(
            PAGE_WIDTH / 2,
            17,
            "Claude-assisted draft · 发布前请由项目负责人确认 / confirm before publication",
        )
        canvas.drawRightString(
            PAGE_WIDTH - MARGIN,
            17,
            f"第 {canvas.getPageNumber()} 页 / Page {canvas.getPageNumber()}",
        )
        canvas.restoreState()

    return draw


def _stats_table(report: dict[str, Any]) -> Table:
    summary = report["summary"]
    values = [
        (summary["total"], "风险总数 / Total", False),
        (summary["active"], "开放或处理中 / Active", False),
        (summary["high_impact"], "高影响 / High impact", True),
        (summary["p1_active"], "P1 风险 / P1 risks", True),
        (summary["closed"], "已关闭 / Closed", False),
    ]
    number_row = []
    label_row = []
    for value, label, alert in values:
        number_row.append(_p(str(value), STYLES["stat_num_alert"] if alert else STYLES["stat_num"]))
        label_row.append(_p(_e(label), STYLES["stat_label_alert"] if alert else STYLES["stat_label"]))
    table = Table([number_row, label_row], colWidths=[CONTENT_WIDTH / 5] * 5, rowHeights=[25, 17])
    style = [
        ("BACKGROUND", (0, 0), (-1, -1), FOREST_SOFT),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#DCE5DE")),
        ("LINEAFTER", (0, 0), (-2, -1), 0.5, WHITE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]
    # Highlight the high-impact and P1 boxes in soft red.
    for index in (2, 3):
        style.append(("BACKGROUND", (index, 0), (index, -1), RED_SOFT))
    table.setStyle(TableStyle(style))
    return table


def _changes_block(report: dict[str, Any]) -> list[Any]:
    changes = report["changes"]
    story: list[Any] = [
        _p("本期变化 / Changes Since Last Report", STYLES["section"]),
    ]
    if not changes["has_previous"]:
        story.append(_p(
            "本次为首个报告基线。后续报告会自动标记新增、更新与已关闭风险。 / "
            "This is the initial baseline. Future reports will flag new, updated and resolved risks.",
            STYLES["body_zh"],
        ))
        story.append(Spacer(1, 3))
        return story
    previous = changes["previous"]
    counts = changes["counts"]
    story.append(_p(
        f"对比基线 / Previous baseline：{_e(previous['report_code'])} · {_e(previous['generated_at_display'])}",
        STYLES["small"],
    ))
    story.append(Spacer(1, 4))
    stat_cells = [
        _p(f'{counts["new"]}  <font size="6.4" color="#6F7D74">新增 / New</font>', STYLES["focus_title"]),
        _p(f'{counts["updated"]}  <font size="6.4" color="#6F7D74">更新 / Updated</font>', STYLES["focus_title"]),
        _p(f'{counts["resolved"]}  <font size="6.4" color="#6F7D74">关闭 / Resolved</font>', STYLES["focus_title"]),
    ]
    stat_table = Table([stat_cells], colWidths=[CONTENT_WIDTH / 3] * 3, rowHeights=[22])
    stat_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PAPER),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E8E7DF")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
    ]))
    story.append(stat_table)
    story.append(Spacer(1, 5))

    lines: list[tuple[str, list[dict[str, Any]]]] = [
        ("新增 / New", changes["new"]),
        ("更新 / Updated", changes["updated"]),
        ("已关闭 / Resolved", changes["resolved"]),
    ]
    for label, items in lines:
        if not items:
            continue
        text = f"<font color='#1D5A45'>{_e(label)}：</font>"
        snippets = []
        for item in items[:4]:
            status = f"（{item['previous_status_zh']} → {item['status_zh']}）" if item.get("previous_status") and item["previous_status"] != item["status"] else ""
            snippets.append(f"{item['risk_code']} {item['title_zh']}{status}")
        text += "；".join(_e(snippet) for snippet in snippets)
        if len(items) > 4:
            text += f"；等 {len(items)} 项"
        story.append(_p(text, STYLES["small"]))
    story.append(Spacer(1, 3))
    return story


def _focus_block(report: dict[str, Any]) -> list[Any]:
    highlights = report["highlights"]
    if not highlights:
        return []
    story: list[Any] = [
        _p("重点关注 / Focus Risks", STYLES["section"]),
    ]
    rows: list[list[Any]] = []
    for index, risk in enumerate(highlights, start=1):
        priority_style = STYLES["focus_priority"] if risk["priority"] in ("P1", "P2") else STYLES["focus_title"]
        title = _p(
            f'<font color="#B64A3C">{index:02d}</font>  {_e(risk["title_zh"])}<br/>'
            f'<font size="6.4" color="#6F7D74">{_e(risk["title_en"])}</font>',
            STYLES["focus_title"],
        )
        meta = _p(
            f'{_e(risk["risk_code"])} · {_e(risk["category_zh"])} / {_e(risk["category_en"])} · '
            f'影响 {risk["impact"]}/5 · 可能性 {risk["likelihood"]}/5 · '
            f'{_e(risk["status_zh"])} / {_e(risk["status_en"])}',
            STYLES["focus_meta"],
        )
        rows.append([
            _p(risk["priority"], priority_style),
            title,
            meta,
        ])
    table = Table(rows, colWidths=[32, 300, CONTENT_WIDTH - 332])
    style = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, LINE),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    table.setStyle(TableStyle(style))
    story.append(table)
    story.append(Spacer(1, 3))
    return story


def _risk_table(report: dict[str, Any]) -> Table:
    headers = [
        "编号 / ID",
        "风险 / Risk",
        "影响 / Impact",
        "优先级<br/>Priority",
        "状态 / Status",
        "处理建议 / Response",
        "负责人 / Owner",
        "更新 / Updated",
    ]
    rows: list[list[Any]] = [[_p(header, STYLES["table_head"]) for header in headers]]
    high_rows: list[int] = []
    closed_rows: list[int] = []

    for risk in report["risks"]:
        marker = ""
        if risk["high_impact"]:
            marker = '<font color="#B64A3C" size="5.9">● HIGH IMPACT / 高影响</font><br/>'
            high_rows.append(len(rows))
        if risk["status"] == "closed":
            closed_rows.append(len(rows))
        risk_cell = _p(
            marker
            + f'<font size="7.2">{_e(risk["title_zh"])}</font><br/>'
            + f'<font color="#4B5B52">{_e(risk["title_en"])}</font><br/>'
            + f'<font color="#7A857D" size="5.9">{_e(risk["category_zh"])} / {_e(risk["category_en"])}</font>',
            STYLES["table_body_muted"] if risk["status"] == "closed" else STYLES["table_body"],
        )
        impact_cell = _p(
            f'{_e(risk["impact_zh"])} <font size="8" color="#1D5A45">{risk["impact"]}/5</font><br/>'
            f'{_e(risk["impact_en"])}<br/>'
            f'<font color="#6F7D74">可能性 {risk["likelihood"]}/5</font>',
            STYLES["table_body"],
        )
        priority_cell = _p(
            f'<font size="8.5" color="{"#B64A3C" if risk["priority"] in ("P1", "P2") else "#1D5A45"}">{risk["priority"]}</font><br/>'
            f'<font color="#6F7D74">评分 {risk["score"]}</font>',
            STYLES["table_body"],
        )
        status_cell = _p(
            f'{_e(risk["status_zh"])}<br/><font color="#6F7D74">{_e(risk["status_en"])}</font>',
            STYLES["table_body_muted"] if risk["status"] == "closed" else STYLES["table_body"],
        )
        response_cell = _p(
            _bilingual(
                risk["mitigation_zh"] or "待补充处置动作 / Response to be confirmed",
                risk["mitigation_en"],
                STYLES["table_body"],
                STYLES["table_small"],
            ),
            STYLES["table_body"] if risk["status"] != "closed" else STYLES["table_body_muted"],
        )
        owner_cell = _p(_e(risk["owner"] or "—"), STYLES["table_body"])
        updated_cell = _p(_e(risk["updated_at_display"]), STYLES["table_small"])
        rows.append([
            _p(f'<font color="#1D5A45">{_e(risk["risk_code"])}</font>', STYLES["table_code"]),
            risk_cell,
            impact_cell,
            priority_cell,
            status_cell,
            response_cell,
            owner_cell,
            updated_cell,
        ])

    col_widths = [56, 180, 66, 54, 60, 244, 65, 57]
    table = Table(rows, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), FOREST),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.45, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for row_index in range(1, len(rows)):
        if row_index % 2 == 0:
            style.append(("BACKGROUND", (0, row_index), (-1, row_index), PAPER))
    for row_index in high_rows:
        style.append(("BACKGROUND", (0, row_index), (-1, row_index), RED_SOFT))
    for row_index in closed_rows:
        style.append(("BACKGROUND", (0, row_index), (-1, row_index), CLOSED_SOFT))
    table.setStyle(TableStyle(style))
    return table


def render_pdf(report: dict[str, Any]) -> bytes:
    meta = report["meta"]
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=39,
        bottomMargin=34,
        title=f"{meta['report_title_zh']} / {meta['report_title_en']}",
        author=meta.get("prepared_by") or "RiskLens",
        subject="Project risk register and mitigation report",
        creator="RiskLens",
    )
    story: list[Any] = []
    story.append(Spacer(1, 3))
    story.append(_p("PROJECT RISK REPORT  /  项目风险报告", STYLES["eyebrow"]))
    story.append(_p(_e(meta["report_title_zh"]), STYLES["title"]))
    story.append(_p(_e(meta["report_title_en"]), STYLES["title_en"]))
    story.append(_p(
        f'{_e(meta["project_name_zh"])} / {_e(meta["project_name_en"])}    ·    '
        f'{_e(meta["generated_at_display"])}    ·    '
        f'{_e(meta["scope_zh"])} / {_e(meta["scope_en"])}    ·    '
        f'{_e(meta["prepared_by"])}',
        STYLES["meta"],
    ))
    story.append(Spacer(1, 8))
    story.append(_stats_table(report))
    story.append(Spacer(1, 6))
    story.append(_p("执行摘要 / Executive Summary", STYLES["section"]))
    story.append(_p(_e(report["executive_summary"]["zh"]), STYLES["body_zh"]))
    story.append(_p(_e(report["executive_summary"]["en"]), STYLES["body_en"]))
    story.extend(_changes_block(report))
    story.extend(_focus_block(report))
    story.append(PageBreak())
    story.append(_p("风险清单 / Risk Register", STYLES["section"]))
    story.append(_p(
        f'{len(report["risks"])} 项风险 · 红色底色表示高影响（影响程度 ≥ 4）且未关闭 / '
        f'{len(report["risks"])} risks · red rows indicate open high-impact risks (impact ≥ 4).',
        STYLES["small"],
    ))
    story.append(_p(
        f'{_e(report["definitions"]["score"])}  ·  {_e(report["definitions"]["priority"])}  ·  '
        f'{_e(report["definitions"]["high_impact"])}',
        STYLES["note"],
    ))
    story.append(Spacer(1, 5))
    story.append(_risk_table(report))
    doc.build(story, onFirstPage=_header_footer(report), onLaterPages=_header_footer(report))
    return buffer.getvalue()