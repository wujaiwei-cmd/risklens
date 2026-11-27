import { useState } from "react";
import { api, ApiError, copyText } from "../api";
import type { SystemStatus, WorkspaceSettings } from "../types";
import { cn, shortModelName } from "../utils";
import { Spinner, useBodyLock, useEscape } from "./Ui";
import { Icon } from "./Icons";
import type { ToastKind } from "./Ui";

interface SettingsDialogProps {
  settings: WorkspaceSettings;
  systemStatus: SystemStatus | null;
  onClose: () => void;
  onSaved: (settings: WorkspaceSettings) => void;
  onToast: (message: string, kind?: ToastKind) => void;
}

export function SettingsDialog({ settings, systemStatus, onClose, onSaved, onToast }: SettingsDialogProps) {
  const [form, setForm] = useState<WorkspaceSettings>(settings);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const aiConfigured = Boolean(systemStatus?.ai.configured);
  const model = systemStatus?.ai.model || "claude-sonnet-4-5";
  useBodyLock(true);
  useEscape(onClose, !saving);

  const update = (key: keyof WorkspaceSettings, value: string) => {
    setForm((current) => ({ ...current, [key]: value }));
  };

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      const saved = await api.saveSettings(form);
      onSaved(saved);
      onToast("项目与报告设置已保存。", "success");
      onClose();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "保存设置失败。");
    } finally {
      setSaving(false);
    }
  };

  const copyEnvTemplate = async () => {
    try {
      await copyText(`ANTHROPIC_API_KEY=sk-ant-your-key\nCLAUDE_MODEL=${model}`);
      onToast("配置模板已复制。写入项目根目录的 .env 后重启服务。", "success");
    } catch {
      onToast("复制失败，请手动编辑 .env。", "error");
    }
  };

  return (
    <div className="modal-layer" role="dialog" aria-modal="true" aria-labelledby="settings-title">
      <button type="button" className="modal-backdrop" onClick={() => { if (!saving) onClose(); }} aria-label="关闭" />
      <div className="modal settings-modal">
        <header className="modal-head">
          <div>
            <span className="aside-eyebrow">WORKSPACE / 工作区设置</span>
            <h2 id="settings-title">项目与报告</h2>
          </div>
          <button type="button" className="icon-button" onClick={onClose} disabled={saving} aria-label="关闭">
            <Icon name="close" size={19} />
          </button>
        </header>
        <div className="modal-body">
          <section className="settings-section">
            <div className="settings-section-head">
              <span className="settings-index">01</span>
              <div><h3>项目信息</h3><p>这些字段会出现在每一份报告抬头。</p></div>
            </div>
            <div className="form-grid">
              <label className="field">
                <span className="field-label">项目名称（中文）</span>
                <input value={form.project_name_zh} onChange={(event) => update("project_name_zh", event.target.value)} maxLength={120} />
              </label>
              <label className="field">
                <span className="field-label">Project name (English)</span>
                <input value={form.project_name_en} onChange={(event) => update("project_name_en", event.target.value)} maxLength={160} />
              </label>
              <label className="field">
                <span className="field-label">报告标题（中文）</span>
                <input value={form.report_title_zh} onChange={(event) => update("report_title_zh", event.target.value)} maxLength={120} />
              </label>
              <label className="field">
                <span className="field-label">Report title (English)</span>
                <input value={form.report_title_en} onChange={(event) => update("report_title_en", event.target.value)} maxLength={160} />
              </label>
              <label className="field field-full">
                <span className="field-label">编制人 / 团队</span>
                <input value={form.prepared_by} onChange={(event) => update("prepared_by", event.target.value)} maxLength={120} />
              </label>
            </div>
          </section>

          <section className="settings-section">
            <div className="settings-section-head">
              <span className="settings-index">02</span>
              <div><h3>Claude 集成</h3><p>用于语义归类、优先级评估和双语处置草稿。</p></div>
              <span className={cn("connection-badge", aiConfigured ? "connected" : "local")}>
                <span /> {aiConfigured ? "已配置" : "未配置 · 本地模式"}
              </span>
            </div>
            <div className="ai-config-card">
              <div className="ai-config-top">
                <span className="ai-config-icon"><Icon name="sparkles" size={19} /></span>
                <div>
                  <strong>{aiConfigured ? `Claude ${shortModelName(model)}` : "本地规则模式"}</strong>
                  <span>{aiConfigured ? "API Key 已从 .env 读取，可进行真实语义分析。" : "没有 API Key 时，系统仍可分类、评分和生成建议草稿。"}</span>
                </div>
              </div>
              <div className="env-block">
                <code>ANTHROPIC_API_KEY=sk-ant-…</code>
                <code>CLAUDE_MODEL={model}</code>
                <button type="button" className="icon-button" onClick={copyEnvTemplate} aria-label="复制环境变量模板">
                  <Icon name="copy" size={15} />
                </button>
              </div>
              <p className="settings-note">
                在项目根目录创建 <code>.env</code>，填入 Key 后重启 <code>uvicorn</code>。Key 只保存在本地，不会写入数据库或前端。
              </p>
            </div>
          </section>

          <section className="settings-section">
            <div className="settings-section-head">
              <span className="settings-index">03</span>
              <div><h3>本地数据</h3><p>风险、变更日志与报告文件都在本机。</p></div>
            </div>
            <div className="storage-grid">
              <div className="storage-card">
                <span><Icon name="database" size={16} /> SQLite 数据库</span>
                <strong>{systemStatus?.storage.db_file || "risklens.db"}</strong>
                <em>data / 可整体备份</em>
              </div>
              <div className="storage-card">
                <span><Icon name="archive" size={16} /> 导出文件</span>
                <strong>{systemStatus?.storage.export_dir || "data/exports"}</strong>
                <em>PDF · Markdown · JSON</em>
              </div>
            </div>
            <p className="settings-note">
              如需重置演示数据，请运行 <code>python -m backend.seed --force</code>。完整变更日志永远不会被前端覆盖删除。
            </p>
          </section>
          {error && <div className="form-error" role="alert"><Icon name="alert" size={16} /> {error}</div>}
        </div>
        <footer className="modal-footer">
          <span className="footer-note">RiskLens v{systemStatus?.app.version || "1.0.0"} · 本地优先，数据不出机</span>
          <div className="footer-actions">
            <button type="button" className="button button-quiet" onClick={onClose} disabled={saving}>取消</button>
            <button type="button" className="button button-primary" onClick={save} disabled={saving}>
              {saving ? <><Spinner size={15} /> 保存中…</> : <><Icon name="check" size={15} /> 保存设置</>}
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}