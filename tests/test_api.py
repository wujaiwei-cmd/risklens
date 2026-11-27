from __future__ import annotations

import io
import json
import zipfile

from openpyxl import load_workbook

from backend.database import database_file
from backend.repository import list_activity, list_risks

from .conftest import risk_payload


def create_risk(client, **overrides):
    response = client.post("/api/risks", json=risk_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def test_health_and_empty_state(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    register = client.get("/api/risks").json()
    assert register["total"] == 0
    preview = client.get("/api/reports/preview").json()
    assert preview["summary"]["total"] == 0
    assert preview["changes"]["has_previous"] is False


def test_create_tracks_score_priority_and_history(client):
    risk = create_risk(client)
    assert risk["risk_code"].startswith("RSK-")
    assert risk["score"] == 20
    assert risk["priority"] == "P1"
    assert risk["high_impact"] is True
    assert risk["revision"] == 1

    updated = client.patch(
        f"/api/risks/{risk['id']}",
        json={"status": "in_progress", "impact": 4, "owner": "陈默"},
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["status"] == "in_progress"
    assert body["score"] == 16
    assert body["revision"] == 2

    history = client.get(f"/api/risks/{risk['id']}/history").json()["items"]
    assert len(history) == 2
    assert history[0]["action"] == "updated"
    assert "状态" in history[0]["summary_zh"]
    assert database_file().exists()

    activity = client.get("/api/activity").json()
    assert activity["items"]
    assert any(item["entity_type"] == "risk" for item in activity["items"])


def test_similar_risk_and_validation(client):
    risk = create_risk(client)
    match = client.get(
        "/api/risks/similar",
        params={"title": "核心接口联调延迟", "title_en": "Core API integration delayed"},
    ).json()["match"]
    assert match is not None
    assert match["risk_code"] == risk["risk_code"]
    assert match["confidence"] >= 0.74

    invalid = client.post("/api/risks", json={"title_zh": ""})
    assert invalid.status_code == 422
    invalid_status = client.patch(f"/api/risks/{risk['id']}", json={"status": "unknown"})
    assert invalid_status.status_code == 422
    assert client.get("/api/risks/99999").status_code == 404


def test_settings_and_ai_local_fallback(client):
    settings = client.get("/api/settings").json()
    assert "project_name_zh" in settings
    saved = client.put(
        "/api/settings",
        json={"project_name_zh": "测试项目", "report_title_en": "Test Risk Report"},
    ).json()
    assert saved["project_name_zh"] == "测试项目"

    analysis = client.post(
        "/api/ai/analyze",
        json={
            "title_zh": "支付渠道合规复核未完成",
            "description_zh": "监管材料尚未补齐，可能阻塞上线审批。",
            "category": "compliance",
            "owner": "李婧",
            "status": "open",
            "likelihood": 3,
            "impact": 4,
        },
    )
    assert analysis.status_code == 200, analysis.text
    body = analysis.json()
    assert body["engine"] == "local"
    assert body["category"] == "compliance"
    assert body["suggestion_zh"]
    assert body["suggestion_en"]
    assert body["fallback_reason"]


def test_import_csv_merges_duplicate(client):
    existing = create_risk(client)
    csv_text = (
        "风险编号,风险标题,风险描述,分类,负责人,状态,可能性,影响程度,处理建议\n"
        f"{existing['risk_code']},核心接口联调延迟,联调继续顺延,技术,陈默,处理中,4,5,每日跟踪接口字段\n"
        "新增,供应商硬件交付延期,第二批硬件出厂检验推迟,外部,赵敏,开放,3,3,要求供应商提供交付批次证明\n"
    )
    response = client.post(
        "/api/risks/import",
        files={"file": ("risks.csv", csv_text.encode("utf-8-sig"), "text/csv")},
        data={"mode": "merge", "auto_analyze": "false"},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["summary"]["updated"] == 1
    assert result["summary"]["created"] == 1
    assert result["summary"]["failed"] == 0
    risks = client.get("/api/risks").json()["items"]
    assert len(risks) == 2
    matched = next(item for item in risks if item["id"] == existing["id"])
    assert matched["revision"] == 2
    assert matched["status"] == "in_progress"
    assert any(risk["title_zh"] == "供应商硬件交付延期" for risk in risks)


def test_import_template_headers_are_recognised(client):
    template = client.get("/api/import/template")
    assert template.status_code == 200
    workbook = load_workbook(io.BytesIO(template.content), read_only=True)
    assert workbook.sheetnames[0] == "风险导入"
    # The template ships with two sample rows; they must be valid imports.
    response = client.post(
        "/api/risks/import",
        files={
            "file": (
                "template.xlsx",
                template.content,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"mode": "merge", "auto_analyze": "false"},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["summary"]["created"] == 2, result
    assert result["summary"]["failed"] == 0
    assert result["summary"]["unknown_headers"] == []


def test_report_export_and_change_tracking(client):
    risk = create_risk(client)
    create_risk(
        client,
        title_zh="支付渠道资质复核未完成",
        title_en="Payment provider compliance review incomplete",
        category="compliance",
        impact=4,
        likelihood=3,
        owner="李婧",
    )
    export = client.post("/api/reports/export", params={"format": "all", "include_closed": "true"})
    assert export.status_code == 200, export.text
    assert export.headers["content-type"].startswith("application/zip")
    report_code = export.headers["x-report-code"]
    assert report_code.startswith("RPT-")
    archive = zipfile.ZipFile(io.BytesIO(export.content))
    names = archive.namelist()
    assert len(names) == 3
    assert any(name.endswith(".pdf") for name in names)
    assert any(name.endswith(".md") for name in names)
    assert any(name.endswith(".json") for name in names)
    pdf_name = next(name for name in names if name.endswith(".pdf"))
    md_name = next(name for name in names if name.endswith(".md"))
    json_name = next(name for name in names if name.endswith(".json"))
    assert archive.read(pdf_name).startswith(b"%PDF")
    markdown = archive.read(md_name).decode("utf-8")
    assert "风险清单 / Risk Register" in markdown
    assert "处理建议 / Response" in markdown
    payload = json.loads(archive.read(json_name))
    assert payload["report"]["schema_version"] == "1.0"
    assert len(payload["report"]["risks"]) == 2

    history = client.get("/api/reports/history").json()["items"]
    assert history[0]["report_code"] == report_code
    assert history[0]["file_paths"]
    zip_download = client.get(f"/api/reports/{history[0]['id']}/download", params={"format": "zip"})
    assert zip_download.status_code == 200
    assert zip_download.headers["content-type"].startswith("application/zip")

    # Simulate this week's changes after the report snapshot.
    client.patch(f"/api/risks/{risk['id']}", json={"status": "in_progress", "impact": 4})
    create_risk(client, title_zh="云资源预算可能超支", title_en="Cloud budget may exceed plan", category="cost")
    preview = client.get("/api/reports/preview").json()
    assert preview["changes"]["has_previous"] is True
    assert preview["changes"]["counts"]["new"] == 1
    assert preview["changes"]["counts"]["updated"] == 1
    assert preview["changes"]["previous"]["report_code"] == report_code
    assert "mở" not in preview["executive_summary"]["zh"]


def test_include_closed_filter_and_report_artifacts(client):
    risk = create_risk(client)
    closed = create_risk(
        client,
        title_zh="移动端兼容性缺陷",
        title_en="Mobile compatibility defects",
        category="quality",
        impact=2,
        likelihood=1,
        status="closed",
    )
    preview_all = client.get("/api/reports/preview", params={"include_closed": "true"}).json()
    preview_active = client.get("/api/reports/preview", params={"include_closed": "false"}).json()
    assert len(preview_all["risks"]) == 2
    assert len(preview_active["risks"]) == 1
    assert preview_active["summary"]["closed"] == 0

    pdf = client.post("/api/reports/export", params={"format": "pdf"})
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    md = client.post("/api/reports/export", params={"format": "md"})
    assert md.status_code == 200
    assert "Project Risk Report" in md.content.decode("utf-8")
    js = client.post("/api/reports/export", params={"format": "json"})
    assert js.status_code == 200
    assert json.loads(js.content)["generator"].startswith("RiskLens")

    reports = client.get("/api/reports/history").json()["items"]
    assert len(reports) == 3
    assert reports[0]["format_list"] in (["json"], ["md"], ["pdf"])
    report_id = reports[0]["id"]
    download = client.get(f"/api/reports/{report_id}/download", params={"format": reports[0]["format_list"][0]})
    assert download.status_code == 200
    assert client.get(f"/api/reports/{report_id}/download", params={"format": "zip"}).status_code == 404