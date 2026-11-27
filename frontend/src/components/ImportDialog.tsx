import { useRef, useState, type DragEvent } from "react";
import { api, ApiError } from "../api";
import type { ImportResult } from "../types";
import { cn } from "../utils";
import { Spinner, useBodyLock, useEscape } from "./Ui";
import { Icon } from "./Icons";
import type { ToastKind } from "./Ui";

interface ImportDialogProps {
  aiConfigured: boolean;
  onClose: () => void;
  onImported: () => void;
  onToast: (message: string, kind?: ToastKind) => void;
}

const MAX_SIZE = 8 * 1024 * 1024;

export function ImportDialog({ aiConfigured, onClose, onImported, onToast }: ImportDialogProps) {
  const [file, setFile] = useState<File | null>(null);
  const [mode, setMode] = useState<"merge" | "skip">("merge");
  const [autoAnalyze, setAutoAnalyze] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ImportResult | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  useBodyLock(true);
  useEscape(() => { if (!loading) onClose(); }, !loading);

  const selectFile = (next: File | null) => {
    setError(null);
    setResult(null);
    if (!next) return;
    const suffix = next.name.toLowerCase().split(".").pop();
    if (!suffix || !["csv", "xlsx", "xlsm"].includes(suffix)) {
      setError("请选择 .csv 或 .xlsx 文件。旧版 .xls 请先另存为 .xlsx。");
      return;
    }
    if (next.size > MAX_SIZE) {
      setError("文件超过 8 MB，请拆分后再导入。");
      return;
    }
    setFile(next);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    selectFile(event.dataTransfer.files?.[0] || null);
  };

  const handleImport = async () => {
    if (!file) { setError("请先选择一个 CSV 或 Excel 文件。"); return; }
    setLoading(true);
    setError(null);
    try {
      const response = await api.importRisks(file, mode, autoAnalyze);
      setResult(response);
      onImported();
      const { created, updated, skipped, failed } = response.summary;
      onToast(`导入完成：新建 ${created} 项，更新 ${updated} 项，跳过 ${skipped} 项，失败 ${failed} 项。`, failed ? "info" : "success");
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "导入失败，请检查文件格式后重试。");
    } finally {
      setLoading(false);
    }
  };

  const reset = () => {
    setFile(null);
    setResult(null);
    setError(null);
    setAutoAnalyze(false);
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <div className="modal-layer" role="dialog" aria-modal="true" aria-labelledby="import-title">
      <button type="button" className="modal-backdrop" onClick={() => { if (!loading) onClose(); }} aria-label="关闭" />
      <div className="modal import-modal">
        <header className="modal-head">
          <div>
            <span className="aside-eyebrow">BULK INTAKE / 批量导入</span>
            <h2 id="import-title">{result ? "导入结果" : "把风险带进来"}</h2>
          </div>
          <button type="button" className="icon-button" onClick={onClose} disabled={loading} aria-label="关闭">
            <Icon name="close" size={19} />
          </button>
        </header>

        {!result ? (
          <div className="modal-body">
            <p className="modal-description">
              支持 CSV 与 Excel（.xlsx）。系统会先按风险编号，再按标题相似度识别已有风险，避免重复台账。
            </p>
            <div
              className={cn("drop-zone", dragging && "dragging", file && "has-file")}
              onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              onClick={() => inputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") inputRef.current?.click(); }}
            >
              <input
                ref={inputRef}
                type="file"
                accept=".csv,.xlsx,.xlsm"
                hidden
                onChange={(event) => selectFile(event.target.files?.[0] || null)}
              />
              {file ? (
                <>
                  <span className="drop-icon file-ready"><Icon name="file" size={22} /></span>
                  <div className="drop-copy">
                    <strong>{file.name}</strong>
                    <span>{(file.size / 1024).toFixed(1)} KB · 点击更换文件</span>
                  </div>
                  <button
                    type="button"
                    className="icon-button"
                    aria-label="移除文件"
                    onClick={(event) => { event.stopPropagation(); selectFile(null); }}
                  >
                    <Icon name="close" size={16} />
                  </button>
                </>
              ) : (
                <>
                  <span className="drop-icon"><Icon name="upload" size={22} /></span>
                  <div className="drop-copy">
                    <strong>拖放文件到这里，或点击选择</strong>
                    <span>CSV / XLSX · 单次最多 500 行 · 最大 8 MB</span>
                  </div>
                </>
              )}
            </div>
            <div className="template-row">
              <span>第一次导入？</span>
              <a href="/api/import/template" download className="text-link">
                <Icon name="download" size={14} /> 下载导入模板
              </a>
              <span className="template-hint">含填写说明和两行示例</span>
            </div>

            <div className="import-options">
              <span className="field-label">识别到重复风险时</span>
              <div className="choice-grid">
                <label className={cn("choice-card", mode === "merge" && "selected")}>
                  <input type="radio" name="mode" value="merge" checked={mode === "merge"} onChange={() => setMode("merge")} />
                  <span className="choice-radio" />
                  <span><strong>合并更新</strong><em>更新已有风险并保留历史版本（推荐）</em></span>
                </label>
                <label className={cn("choice-card", mode === "skip" && "selected")}>
                  <input type="radio" name="mode" value="skip" checked={mode === "skip"} onChange={() => setMode("skip")} />
                  <span className="choice-radio" />
                  <span><strong>跳过重复</strong><em>只创建新风险，不改动已有记录</em></span>
                </label>
              </div>
            </div>

            <label className="switch-row">
              <span className={cn("switch", autoAnalyze && "on")}>
                <input type="checkbox" checked={autoAnalyze} onChange={(event) => setAutoAnalyze(event.target.checked)} />
                <span className="switch-thumb" />
              </span>
              <span className="switch-copy">
                <strong>导入后自动生成处置建议</strong>
                <em>{aiConfigured ? "由 Claude 分类、评分并补齐双语建议；会逐条调用 API。" : "未配置 API Key，将使用本地规则补齐建议。"}</em>
              </span>
            </label>

            {error && <div className="form-error" role="alert"><Icon name="alert" size={16} /> {error}</div>}
          </div>
        ) : (
          <div className="modal-body import-result">
            <div className={cn("result-hero", result.summary.failed > 0 && "with-errors")}>
              <span className="result-icon"><Icon name={result.summary.failed > 0 ? "alert" : "check"} size={22} /></span>
              <div>
                <h3>{result.summary.failed > 0 ? "导入完成，部分行需要处理" : "导入完成"}</h3>
                <p>{result.summary.file_name} · 共读取 {result.summary.total_rows} 行</p>
              </div>
            </div>
            <div className="result-stats">
              <div><strong>{result.summary.created}</strong><span>新建 / Created</span></div>
              <div><strong>{result.summary.updated}</strong><span>更新 / Updated</span></div>
              <div><strong>{result.summary.skipped}</strong><span>跳过 / Skipped</span></div>
              <div className={result.summary.failed ? "stat-error" : ""}><strong>{result.summary.failed}</strong><span>失败 / Failed</span></div>
            </div>
            {result.summary.unknown_headers.length > 0 && (
              <p className="result-note"><Icon name="alert" size={14} /> 未识别的列：{result.summary.unknown_headers.join("、")}。这些列未导入。</p>
            )}
            <div className="result-list">
              <div className="result-list-head"><span>数据行处理结果</span><span>共 {result.outcomes.length} 条</span></div>
              {result.outcomes.slice(0, 12).map((item) => (
                <div className="result-row" key={`${item.row_number}-${item.risk_code}`}>
                  <span className={cn("row-action", `row-action-${item.action}`)}>
                    {item.action === "created" ? "新建" : item.action === "updated" ? "更新" : "跳过"}
                  </span>
                  <span className="result-row-title">{item.title}</span>
                  <span className="result-row-code">{item.risk_code}</span>
                  <span className="result-row-note">
                    {item.matched_code && item.action === "updated" ? `匹配 ${item.matched_code}` : `第 ${item.row_number} 行`}
                  </span>
                </div>
              ))}
              {result.outcomes.length > 12 && <p className="result-more">另有 {result.outcomes.length - 12} 条记录已处理。</p>}
              {result.errors.length > 0 && (
                <div className="result-errors">
                  <span className="result-errors-title"><Icon name="alert" size={14} /> 需要修正的行</span>
                  {result.errors.map((row) => (
                    <p key={`${row.row_number}-${row.error}`}>第 {row.row_number} 行：{row.error}</p>
                  ))}
                </div>
              )}
            </div>
            {result.summary.auto_analyzed > 0 && (
              <p className="result-note"><Icon name="sparkles" size={14} /> 已为 {result.summary.auto_analyzed} 条记录生成建议草稿。</p>
            )}
          </div>
        )}

        <footer className="modal-footer">
          {!result ? (
            <>
              <span className="footer-note">重复识别基于风险编号与标题相似度，阈值 74%</span>
              <div className="footer-actions">
                <button type="button" className="button button-quiet" onClick={onClose} disabled={loading}>取消</button>
                <button type="button" className="button button-primary" onClick={handleImport} disabled={loading || !file}>
                  {loading ? <><Spinner size={15} /> 导入中…</> : <><Icon name="upload" size={15} /> 开始导入</>}
                </button>
              </div>
            </>
          ) : (
            <>
              <span className="footer-note">所有变更均写入本地 SQLite 变更日志</span>
              <div className="footer-actions">
                <button type="button" className="button button-quiet" onClick={reset}>再导入一个</button>
                <button type="button" className="button button-primary" onClick={onClose}>完成</button>
              </div>
            </>
          )}
        </footer>
      </div>
    </div>
  );
}