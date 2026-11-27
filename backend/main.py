"""FastAPI application entry point for RiskLens."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import __version__, ai, config, importer, repository
from .database import init_db
from .export_service import generate_export, resolve_report_file
from .reporting import build_report, render_markdown
from .schemas import RiskAnalyzeRequest, RiskCreate, RiskUpdate, SettingsUpdate, StatusUpdate

logger = logging.getLogger("risklens")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if config.AUTO_SEED_DEMO and repository.risk_count() == 0:
        from .seed import seed_demo

        result = seed_demo()
        logger.info("Demo seed: %s", result)
    yield


app = FastAPI(
    title="RiskLens API",
    version=__version__,
    description="Claude-assisted project risk register, tracking and bilingual reporting.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:8000", "http://127.0.0.1:8000",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Report-Code", "X-Report-Id"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.get("/api/health", tags=["system"])
def health() -> dict:
    return {
        "status": "ok",
        "name": config.APP_NAME,
        "version": __version__,
        "ai_configured": config.ai_configured(),
    }


@app.get("/api/system/status", tags=["system"])
def system_status() -> dict:
    risks = repository.list_risks()
    summary = repository.summarize(risks)
    latest = repository.list_reports(limit=1)
    last_report = None
    if latest:
        item = latest[0]
        last_report = {
            "id": item["id"],
            "report_code": item["report_code"],
            "generated_at": item["generated_at"],
            "formats": item["format_list"],
            "created_by": item["created_by"],
            "is_baseline": item["formats"] == "baseline",
            "risk_count": item["risk_count"],
            "high_impact_count": item["high_impact_count"],
        }
    return {
        "app": {"name": config.APP_NAME, "version": __version__},
        "ai": ai.health_summary(),
        "storage": config.public_settings(),
        "summary": summary,
        "last_report": last_report,
        "frontend_built": config.FRONTEND_DIST.exists(),
        "demo_seeded": any(risk.get("source") == "demo" for risk in risks),
    }


@app.get("/api/settings", tags=["system"])
def get_settings() -> dict:
    return repository.get_settings()


@app.put("/api/settings", tags=["system"])
def put_settings(payload: SettingsUpdate) -> dict:
    changes = payload.model_dump(exclude_unset=True)
    return repository.update_settings(changes)


@app.get("/api/risks", tags=["risks"])
def get_risks() -> dict:
    risks = repository.list_risks()
    return {
        "items": risks,
        "summary": repository.summarize(risks),
        "total": len(risks),
    }


@app.get("/api/risks/similar", tags=["risks"])
def similar_risk(
    title: str = Query(min_length=1, max_length=200),
    title_en: str = Query(default="", max_length=220),
    exclude_id: int | None = None,
) -> dict:
    match = repository.find_similar_risk(title, title_en, exclude_id=exclude_id)
    return {"match": match}


@app.post("/api/risks", status_code=201, tags=["risks"])
def create_risk(payload: RiskCreate) -> dict:
    return repository.create_risk(payload.model_dump(), source="manual", actor="user")


@app.get("/api/risks/{risk_id}", tags=["risks"])
def get_risk(risk_id: int) -> dict:
    risk = repository.get_risk(risk_id)
    if risk is None:
        raise HTTPException(status_code=404, detail="风险不存在 / Risk not found.")
    return risk


@app.patch("/api/risks/{risk_id}", tags=["risks"])
def update_risk(risk_id: int, payload: RiskUpdate) -> dict:
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("due_date") == "":
        changes["due_date"] = None
    risk = repository.update_risk(risk_id, changes, actor="user")
    if risk is None:
        raise HTTPException(status_code=404, detail="风险不存在 / Risk not found.")
    return risk


@app.patch("/api/risks/{risk_id}/status", tags=["risks"])
def update_status(risk_id: int, payload: StatusUpdate) -> dict:
    risk = repository.update_risk(risk_id, {"status": payload.status}, actor="user")
    if risk is None:
        raise HTTPException(status_code=404, detail="风险不存在 / Risk not found.")
    return risk


@app.get("/api/risks/{risk_id}/history", tags=["risks"])
def get_risk_history(risk_id: int) -> dict:
    if repository.get_risk(risk_id) is None:
        raise HTTPException(status_code=404, detail="风险不存在 / Risk not found.")
    return {"items": repository.risk_history(risk_id)}


@app.post("/api/risks/import", tags=["import"])
async def import_risks(
    file: UploadFile = File(...),
    mode: str = Form(default="merge"),
    auto_analyze: bool = Form(default=False),
) -> dict:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="上传文件为空 / The uploaded file is empty.")
    if len(content) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"文件超过 {config.MAX_UPLOAD_BYTES // 1024 // 1024} MB 限制。",
        )
    try:
        return await run_in_threadpool(
            importer.import_rows,
            file_name=file.filename or "upload.csv",
            content=content,
            mode=mode,
            auto_analyze=auto_analyze,
            actor="import",
        )
    except importer.ImportErrorDetail as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/import/template", tags=["import"])
def download_import_template() -> Response:
    try:
        payload = importer.template_workbook()
    except Exception as exc:  # pragma: no cover - defensive
        raise HTTPException(status_code=500, detail=f"模板生成失败：{exc}") from exc
    return Response(
        content=payload,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="RiskLens_Import_Template.xlsx"',
            "Cache-Control": "no-store",
        },
    )


@app.post("/api/ai/analyze", tags=["ai"])
def analyze_risk(payload: RiskAnalyzeRequest) -> dict:
    return ai.analyse(payload.model_dump())


@app.get("/api/activity", tags=["audit"])
def activity(
    limit: int = Query(default=120, ge=1, le=500),
    before_id: int | None = None,
) -> dict:
    return repository.list_activity(limit=limit, before_id=before_id)


@app.get("/api/reports/preview", tags=["reports"])
def preview_report(include_closed: bool = Query(default=True)) -> dict:
    report = build_report(include_closed=include_closed)
    return {**report, "markdown": render_markdown(report)}


@app.get("/api/reports/history", tags=["reports"])
def report_history(limit: int = Query(default=20, ge=1, le=100)) -> dict:
    reports = repository.list_reports(limit=limit)
    return {
        "items": [
            {
                **report,
                "is_baseline": report["formats"] == "baseline",
            }
            for report in reports
        ]
    }


@app.post("/api/reports/export", tags=["reports"])
def export_report(
    format: str = Query(default="all", pattern="^(all|pdf|md|json)$"),
    include_closed: bool = Query(default=True),
) -> Response:
    try:
        result = generate_export(fmt=format, include_closed=include_closed, actor="user")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Report export failed")
        raise HTTPException(status_code=500, detail=f"报告生成失败：{exc}") from exc
    headers = {
        "Content-Disposition": f'attachment; filename="{result["download_name"]}"',
        "X-Report-Code": result["report"]["report_code"],
        "X-Report-Id": str(result["report"]["id"]),
        "Access-Control-Expose-Headers": "Content-Disposition, X-Report-Code, X-Report-Id",
    }
    return Response(content=result["bytes"], media_type=result["mime"], headers=headers)


@app.get("/api/reports/{report_id}", tags=["reports"])
def report_detail(report_id: int) -> dict:
    report = repository.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="报告不存在 / Report not found.")
    return report


@app.get("/api/reports/{report_id}/download", tags=["reports"])
def download_report_artifact(
    report_id: int,
    format: str = Query(default="pdf", pattern="^(pdf|md|json|all|zip)$"),
) -> FileResponse:
    report = repository.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="报告不存在 / Report not found.")
    try:
        path, media_type, filename = resolve_report_file(report, format)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return FileResponse(path, media_type=media_type, filename=filename)


# --- Static React application -------------------------------------------------

if config.FRONTEND_DIST.exists():
    assets_dir = config.FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")


@app.get("/", include_in_schema=False, response_model=None)
def index():
    index_file = config.FRONTEND_DIST / "index.html"
    if not index_file.exists():
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Frontend build not found. Run: cd frontend && npm install && npm run build",
                "api_docs": "/docs",
            },
        )
    return FileResponse(index_file, headers={"Cache-Control": "no-cache"})


@app.get("/{full_path:path}", include_in_schema=False, response_model=None)
def spa_fallback(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "API route not found."})
    dist = config.FRONTEND_DIST.resolve()
    candidate = (dist / full_path).resolve()
    if dist in candidate.parents and candidate.is_file():
        return FileResponse(candidate)
    index_file = dist / "index.html"
    if index_file.exists():
        return FileResponse(index_file, headers={"Cache-Control": "no-cache"})
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Frontend build not found. Run: cd frontend && npm install && npm run build",
            "api_docs": "/docs",
        },
    )