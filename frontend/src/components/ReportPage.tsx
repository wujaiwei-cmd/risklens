import { useEffect, useRef, useState } from "react";
import { api, ApiError, copyText, downloadBlob } from "../api";
import type { ExportFormat, ReportHistoryItem, ReportPreview } from "../types";
import { cn, formatDateTime, relativeTime } from "../utils";
import { ReportDocument } from "./ReportDocument";
import { EmptyState, Spinner } from "./Ui";
import { Icon } from "./Icons";
import type { ToastKind } from "./Ui";

interface ReportPageProps {
  onToast: (message: string, kind?: ToastKind) => void;
  onExported: () => void;
}

const formatLabels: Record<string, string> = {
  all: "三件套 ZIP",
  pdf: "PDF 文件",
  md: "Markdown",
  json: "JSON 数据",
  zip: "ZIP 打包",
  baseline: "基线快照",
};

const menuFormats: Array<{ format: ExportFormat; label: string; en: string; icon: "report" | "file" | "database" }> = [
  { format: "pdf", label: "只导出 PDF", en: "Presentation-ready", icon: "report" },
  { format: "md", label: "只导出 Markdown", en: "Weekly-report ready", icon: "file" },
  { format: "json", label: "只导出 JSON", en: "Structured archive", icon: "database" },
];

function ExportMenu({
  disabled,
  exporting,
  onExport,
}: {
  disabled: boolean;
  exporting: ExportFormat | null;
  onExport: (format: ExportFormat) => void;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handler = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    };
    window.addEventListener("mousedown", handler);
    return () => window.removeEventListener("mousedown", handler);
  }, [open]);

  return (
    <div className="export-group" ref={rootRef}>
      <button type="button" className="button button-primary export-main" onClick={() => onExport("all")} disabled={disabled}>
        {exporting === "all" ? <><Spinner size={15} /> 正在生成…</> : <><Icon name="download" size={16} /> 一键导出三件套</>}
      </button>
      <button
        type="button"
        className="button button-primary export-toggle"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label="选择导出格式"
        onClick={() => setOpen((current) => !current)}
        disabled={disabled}
      >
        <Icon name="chevron-down" size={15} />
      </button>
      {open && (
        <div className="export-menu" role="menu">
          <span className="export-menu-head">导出格式 / FORMAT</span>
          {menuFormats.map((item) => (
            <button key={item.format} type="button" role="menuitem" onClick={() => { setOpen(false); onExport(item.format); }} disabled={Boolean(exporting)}>
              <span className="export-menu-icon"><Icon name={item.icon} size={16} /></span>
              <span><strong>{item.label}</strong><em>{item.en}</em></span>
              {exporting === item.format ? <Spinner size={14} /> : <Icon name="download" size={14} />}
            </button>
          ))}
          <div className="export-menu-note">三件套 ZIP 包含 PDF、Markdown 与 JSON。</div>
        </div>
      )}
    </div>
  );
}

function ArchiveRow({ report }: { report: ReportHistoryItem }) {
  const formats = Object.keys(report.file_paths || {}).filter((format) => format !== "all");
  return (
    <div className="archive-row">
      <span className={cn("archive-icon", report.is_baseline && "baseline")}>
        <Icon name={report.is_baseline ? "archive" : "report"} size={18} />
      </span>
      <div className="archive-main">
        <div className="archive-title-line">
          <strong>{report.is_baseline ? "演示基线 / Demo baseline" : report.report_code}</strong>
          {report.is_baseline && <span className="archive-badge">BASELINE</span>}
          {!report.is_baseline && <span className="archive-badge archive-badge-live">ARCHIVED</span>}
        </div>
        <div className="archive-meta">
          <span>{formatDateTime(report.generated_at)}</span>
          <span>{report.risk_count} 项风险</span>
          <span>{report.high_impact_count} 项高影响</span>
          <span>{report.active_count} 项活跃</span>
        </div>
      </div>
      <div className="archive-formats">
        {report.is_baseline ? (
          <span className="archive-none">仅用于变化对比</span>
        ) : formats.length ? (
          formats.map((format) => (
            <a
              key={format}
              className="format-chip"
              href={`/api/reports/${report.id}/download?format=${format}`}
              title={`下载 ${formatLabels[format] || format}`}
            >
              {formatLabels[format] || format.toUpperCase()}
              <Icon name="download" size={11} />
            </a>
          ))
        ) : (
          <span className="archive-none">文件不可用</span>
        )}
      </div>
    </div>
  );
}

export function ReportPage({ onToast, onExported }: ReportPageProps) {
  const [includeClosed, setIncludeClosed] = useState(true);
  const [report, setReport] = useState<ReportPreview | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<ExportFormat | null>(null);
  const [history, setHistory] = useState<ReportHistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [reloadTick, setReloadTick] = useState(0);

  const loadHistory = async () => {
    try {
      const response = await api.getReportHistory();
      setHistory(response.items);
    } catch {
      // Archive errors do not block the live report.
    } finally {
      setHistoryLoading(false);
    }
  };

  useEffect(() => { void loadHistory(); }, []);

  useEffect(() => {
    let active = true;
    if (report) setRefreshing(true);
    else setLoading(true);
    setError(null);
    api.previewReport(includeClosed)
      .then((response) => { if (active) setReport(response); })
      .catch((caught) => { if (active) setError(caught instanceof ApiError ? caught.message : "报告预览加载失败。"); })
      .finally(() => {
        if (!active) return;
        setLoading(false);
        setRefreshing(false);
      });
    return () => { active = false; };
  }, [includeClosed, reloadTick]);

  const handleExport = async (format: ExportFormat) => {
    if (exporting) return;
    setExporting(format);
    try {
      const result = await api.exportReport(format, includeClosed);
      downloadBlob(result.blob, result.filename);
      onToast(
        format === "all"
          ? `三件套已打包下载${result.reportCode ? ` · ${result.reportCode}` : ""}`
          : `${formatLabels[format]} 已下载${result.reportCode ? ` · ${result.reportCode}` : ""}`,
        "success",
      );
      onExported();
      await loadHistory();
    } catch (caught) {
      onToast(caught instanceof ApiError ? caught.message : "导出失败，请稍后重试。", "error");
    } finally {
      setExporting(null);
    }
  };

  const handleCopy = async () => {
    if (!report) return;
    try {
      await copyText(report.markdown);
      onToast("Markdown 已复制，可直接粘贴到周报或 PPT 备注。", "success");
    } catch {
      onToast("复制失败，请检查浏览器剪贴板权限。", "error");
    }
  };

  return (
    <div className="page page-report">
      <section className="page-intro report-page-intro">
        <div className="page-intro-copy">
          <div className="eyebrow-row">
            <span className="live-dot" />
            <span className="eyebrow">REPORT STUDIO</span>
            <span className="eyebrow-divider">/</span>
            <span className="eyebrow-muted">报告中心</span>
          </div>
          <h1>把风险，写成决策。</h1>
          <p className="page-subtitle">
            自动汇总风险清单、影响、负责人与处理建议，生成可直接进入周报或 PPT 的中英双语报告。每次导出都会留档。
          </p>
        </div>
        <div className="report-page-meta">
          {report?.changes.previous ? (
            <>
              <span className="report-page-meta-label">对比基线 / BASELINE</span>
              <strong>{report.changes.previous.report_code}</strong>
              <span>{formatDateTime(report.changes.previous.generated_at)}</span>
            </>
          ) : (
            <>
              <span className="report-page-meta-label">REPORT MODE</span>
              <strong>建立新基线</strong>
              <span>首次生成后将自动跟踪差异</span>
            </>
          )}
        </div>
      </section>

      <div className="report-toolbar">
        <div className="report-toolbar-left">
          <label className="switch-row switch-row-inline">
            <span className={cn("switch", includeClosed && "on")}>
              <input type="checkbox" checked={includeClosed} onChange={(event) => setIncludeClosed(event.target.checked)} />
              <span className="switch-thumb" />
            </span>
            <span className="switch-copy">
              <strong>包含已关闭风险</strong>
              <em>保留完整上下文；关闭项不参与高影响统计</em>
            </span>
          </label>
          {refreshing && <span className="toolbar-refresh"><Spinner size={14} /> 更新预览</span>}
        </div>
        <div className="report-toolbar-actions">
          <button type="button" className="button button-secondary" onClick={handleCopy} disabled={!report || refreshing}>
            <Icon name="copy" size={15} /> 复制 Markdown
          </button>
          <ExportMenu disabled={Boolean(exporting) || !report} exporting={exporting} onExport={handleExport} />
        </div>
      </div>

      {error && (
        <div className="report-error">
          <Icon name="alert" size={18} />
          <div><strong>无法载入报告预览</strong><p>{error}</p></div>
          <button type="button" className="button button-secondary button-small" onClick={() => setReloadTick((current) => current + 1)}>重试</button>
        </div>
      )}

      {loading && !report ? (
        <div className="report-skeleton">
          <div className="skeleton-line short" />
          <div className="skeleton-line title" />
          <div className="skeleton-stats"><span /><span /><span /><span /></div>
          <div className="skeleton-line" />
          <div className="skeleton-line" />
          <div className="skeleton-table" />
        </div>
      ) : report ? (
        <>
          <ReportDocument report={report} />
          <section className="archive-section">
            <div className="archive-head">
              <div>
                <span className="aside-eyebrow">EXPORT ARCHIVE / 导出档案</span>
                <h2>每一次生成，都有迹可循。</h2>
                <p>报告快照与文件保存在本地，可随时重新下载或对比历史版本。</p>
              </div>
              <span className="archive-count">{history.length} 份记录</span>
            </div>
            <div className="archive-card">
              {historyLoading ? (
                <div className="archive-loading"><Spinner size={16} /> 正在读取导出档案…</div>
              ) : history.length ? (
                history.map((item) => <ArchiveRow key={item.id} report={item} />)
              ) : (
                <EmptyState icon="report" title="还没有导出记录" description="点击「一键导出三件套」，建立第一份可归档的报告。" />
              )}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}