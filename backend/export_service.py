"""Generate report artifacts, persist their metadata and bundle downloads."""

from __future__ import annotations

import io
import shutil
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from . import config, repository
from .pdf_export import render_pdf
from .reporting import build_report, render_markdown, report_json_bytes

FORMAT_INFO = {
    "pdf": ("application/pdf", "pdf"),
    "md": ("text/markdown; charset=utf-8", "md"),
    "json": ("application/json; charset=utf-8", "json"),
    "all": ("application/zip", "zip"),
    "zip": ("application/zip", "zip"),
}


def _new_report_code() -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = uuid.uuid4().hex[:4].upper()
    return f"RPT-{stamp}-{suffix}"


def _safe_filename_date(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%Y-%m-%d")
    except ValueError:
        return datetime.now().strftime("%Y-%m-%d")


def _zip_bytes(files: dict[str, bytes], names: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for fmt, payload in files.items():
            archive.writestr(names[fmt], payload)
    return buffer.getvalue()


def generate_export(
    *,
    fmt: str = "all",
    include_closed: bool = True,
    actor: str = "user",
) -> dict[str, Any]:
    """Create a report snapshot, write PDF/MD/JSON, and return download bytes."""
    if fmt not in FORMAT_INFO:
        raise ValueError(f"Unsupported format: {fmt}")
    previous = repository.latest_report()
    report = build_report(include_closed=include_closed, previous_report=previous)
    report_code = _new_report_code()
    report["meta"]["report_code"] = report_code
    report["meta"]["generated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    from .reporting import _display_datetime  # local import keeps public surface small

    report["meta"]["generated_at_display"] = _display_datetime(report["meta"]["generated_at"])
    report["meta"]["date"] = report["meta"]["generated_at"][:10]

    requested_formats = ["pdf", "md", "json"] if fmt == "all" else [fmt]
    date_label = _safe_filename_date(report["meta"]["generated_at"])
    download_names = {
        "pdf": f"RiskLens_RiskReport_{date_label}.pdf",
        "md": f"RiskLens_RiskReport_{date_label}.md",
        "json": f"RiskLens_RiskReport_{date_label}.json",
    }
    report_dir = config.EXPORT_DIR / report_code
    report_dir.mkdir(parents=True, exist_ok=True)
    try:
        payloads: dict[str, bytes] = {}
        for item in requested_formats:
            if item == "pdf":
                payloads[item] = render_pdf(report)
            elif item == "md":
                payloads[item] = render_markdown(report).encode("utf-8")
            else:
                payloads[item] = report_json_bytes(report)
            (report_dir / download_names[item]).write_bytes(payloads[item])

        zip_payload: bytes | None = None
        if fmt == "all":
            zip_payload = _zip_bytes(payloads, download_names)
        file_paths = {
            item: f"{report_code}/{download_names[item]}" for item in requested_formats
        }
        if zip_payload is not None:
            archive_name = f"RiskLens_RiskReport_{date_label}.zip"
            (report_dir / archive_name).write_bytes(zip_payload)
            file_paths["zip"] = f"{report_code}/{archive_name}"

        stored = repository.save_report(
            report,
            formats=",".join(requested_formats),
            filters={"include_closed": include_closed},
            file_paths=file_paths,
            actor=actor,
            generated_at=report["meta"]["generated_at"],
            report_code=report_code,
        )
    except Exception:
        shutil.rmtree(report_dir, ignore_errors=True)
        raise

    if fmt == "all":
        download_bytes = zip_payload or b""
        mime, extension = FORMAT_INFO["all"]
        download_name = f"RiskLens_RiskReport_{date_label}.zip"
    else:
        download_bytes = payloads[fmt]
        mime, extension = FORMAT_INFO[fmt]
        download_name = download_names[fmt]
    return {
        "bytes": download_bytes,
        "mime": mime,
        "download_name": download_name,
        "extension": extension,
        "report": stored,
        "report_data": report,
        "file_paths": file_paths,
    }


def resolve_report_file(report: dict[str, Any], fmt: str) -> tuple[Path, str, str]:
    if fmt not in FORMAT_INFO:
        raise ValueError("Unsupported format.")
    file_paths = report.get("file_paths") or {}
    lookup = "zip" if fmt in ("zip", "all") else fmt
    relative = file_paths.get(lookup)
    if not relative:
        raise FileNotFoundError("This report does not contain the requested format.")
    candidate = (config.EXPORT_DIR / relative).resolve()
    export_root = config.EXPORT_DIR.resolve()
    if export_root not in candidate.parents and candidate != export_root:
        raise PermissionError("Invalid export path.")
    if not candidate.is_file():
        raise FileNotFoundError("The exported file is no longer on disk.")
    mime, extension = FORMAT_INFO[fmt]
    suffix = "zip" if fmt in ("all", "zip") else fmt
    download_name = f"RiskLens_{report['report_code']}.{suffix}"
    return candidate, mime, download_name