import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "./api";
import type { Risk, RiskListResponse, SystemStatus, View, WorkspaceSettings } from "./types";
import { cn, shortModelName } from "./utils";
import { OverviewPage } from "./components/OverviewPage";
import { ReportPage } from "./components/ReportPage";
import { ActivityPage } from "./components/ActivityPage";
import { RiskDrawer } from "./components/RiskDrawer";
import { ImportDialog } from "./components/ImportDialog";
import { SettingsDialog } from "./components/SettingsDialog";
import { Icon, LogoMark } from "./components/Icons";
import { Spinner, Toast, type ToastKind, type ToastMessage } from "./components/Ui";

type DrawerState = {
  mode: "view" | "edit" | "new";
  risk: Risk | null;
} | null;

const navItems: Array<{ view: View; label: string; en: string; icon: "dashboard" | "report" | "history" }> = [
  { view: "overview", label: "风险总览", en: "Overview", icon: "dashboard" },
  { view: "report", label: "报告中心", en: "Reports", icon: "report" },
  { view: "activity", label: "变更记录", en: "Audit log", icon: "history" },
];

function viewFromHash(): View {
  const hash = window.location.hash.replace("#", "");
  if (hash === "report" || hash === "activity") return hash;
  return "overview";
}

function LoadingScreen() {
  return (
    <div className="app-loading">
      <div className="loading-brand"><LogoMark size={42} /><span>RiskLens</span></div>
      <div className="loading-copy">
        <Spinner size={20} />
        <span>正在读取本地风险台账…</span>
      </div>
      <div className="loading-skeleton">
        <span /><span /><span /><span />
      </div>
      <p>LOCAL SQLITE · CLAUDE-ASSISTED · BILINGUAL REPORTING</p>
    </div>
  );
}

function ErrorScreen({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="app-error">
      <span className="error-icon"><Icon name="alert" size={24} /></span>
      <h1>本地服务暂时不可用</h1>
      <p>{message}</p>
      <div className="error-commands">
        <code>source .venv/bin/activate</code>
        <code>uvicorn backend.main:app --reload</code>
      </div>
      <button type="button" className="button button-primary" onClick={onRetry}>
        <Icon name="refresh" size={16} /> 重新连接
      </button>
    </div>
  );
}

export default function App() {
  const [view, setView] = useState<View>(() => viewFromHash());
  const [data, setData] = useState<RiskListResponse | null>(null);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [settings, setSettings] = useState<WorkspaceSettings | null>(null);
  const [initialLoading, setInitialLoading] = useState(true);
  const [initialError, setInitialError] = useState<string | null>(null);
  const [drawer, setDrawer] = useState<DrawerState>(null);
  const [drawerKey, setDrawerKey] = useState(0);
  const [importOpen, setImportOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  const showToast = useCallback((message: string, kind: ToastKind = "success") => {
    setToast({ id: Date.now() + Math.random(), kind, message });
  }, []);
  const closeToast = useCallback(() => setToast(null), []);

  const loadData = useCallback(async (silent = false) => {
    if (!silent) setInitialLoading(true);
    try {
      const [riskResponse, statusResponse, settingsResponse] = await Promise.all([
        api.getRisks(),
        api.getSystemStatus(),
        api.getSettings(),
      ]);
      setData(riskResponse);
      setSystemStatus(statusResponse);
      setSettings(settingsResponse);
      setInitialError(null);
    } catch (caught) {
      const message = caught instanceof ApiError ? caught.message : "无法载入数据，请检查后端服务。";
      if (!silent) setInitialError(message);
      else showToast(message, "error");
    } finally {
      if (!silent) setInitialLoading(false);
    }
  }, [showToast]);

  useEffect(() => { void loadData(); }, [loadData]);

  useEffect(() => {
    const onHashChange = () => setView(viewFromHash());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const navigate = (next: View) => {
    setView(next);
    window.history.replaceState(null, "", next === "overview" ? window.location.pathname : `#${next}`);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const openRisk = (risk: Risk) => {
    setDrawer({ mode: "view", risk });
    setDrawerKey((key) => key + 1);
  };

  const openRiskById = (riskId: number) => {
    const risk = data?.items.find((item) => item.id === riskId);
    if (risk) {
      setDrawer({ mode: "view", risk });
      setDrawerKey((key) => key + 1);
    } else {
      showToast("未找到该风险，可能已被删除或更新。", "error");
    }
  };

  const openNewRisk = () => {
    setImportOpen(false);
    setSettingsOpen(false);
    setDrawer({ mode: "new", risk: null });
    setDrawerKey((key) => key + 1);
  };

  const handleRiskSaved = async (saved: Risk) => {
    setDrawer((current) => (current ? { mode: "view", risk: saved } : current));
    await loadData(true);
  };

  const openImport = () => {
    setDrawer(null);
    setSettingsOpen(false);
    setImportOpen(true);
  };

  const openSettings = () => {
    setDrawer(null);
    setImportOpen(false);
    setSettingsOpen(true);
  };

  const handleImported = async () => {
    await loadData(true);
  };

  const handleExported = async () => {
    try {
      const [statusResponse] = await Promise.all([api.getSystemStatus()]);
      setSystemStatus(statusResponse);
    } catch {
      // Export already succeeded; stale header metadata is harmless.
    }
  };

  if (initialLoading && !data) return <LoadingScreen />;
  if (initialError && !data) return <ErrorScreen message={initialError} onRetry={() => void loadData()} />;

  const risks = data?.items || [];
  const summary = data?.summary;
  const ai = systemStatus?.ai || null;
  const configured = Boolean(ai?.configured);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">跳到主要内容</a>
      <header className="app-header">
        <div className="header-inner">
          <button type="button" className="brand" onClick={() => navigate("overview")} aria-label="返回风险总览">
            <LogoMark size={36} />
            <span className="brand-copy">
              <strong>RiskLens</strong>
              <span>PROJECT RISK CONTROL</span>
            </span>
          </button>

          <nav className="main-nav" aria-label="主导航">
            {navItems.map((item) => (
              <button
                key={item.view}
                type="button"
                className={cn("nav-item", view === item.view && "active")}
                onClick={() => navigate(item.view)}
                aria-current={view === item.view ? "page" : undefined}
              >
                <Icon name={item.icon} size={16} />
                <span>{item.label}</span>
                <em>{item.en}</em>
              </button>
            ))}
          </nav>

          <div className="header-actions">
            <button
              type="button"
              className={cn("ai-chip", configured ? "configured" : "local")}
              onClick={openSettings}
              title={configured ? `Claude API · ${ai?.model}` : "点击查看 Claude 配置说明"}
            >
              <span className="ai-chip-dot" />
              <span className="ai-chip-copy">
                <strong>{configured ? "CLAUDE" : "LOCAL"}</strong>
                <span>{configured ? shortModelName(ai?.model) : "规则模式"}</span>
              </span>
              <Icon name={configured ? "sparkles" : "command"} size={14} />
            </button>
            <button type="button" className="icon-button header-settings" onClick={openSettings} aria-label="工作区设置">
              <Icon name="settings" size={18} />
            </button>
          </div>
        </div>
      </header>

      <main id="main-content" className="main-content">
        {view === "overview" && summary && (
          <OverviewPage
            risks={risks}
            summary={summary}
            projectNameZh={settings?.project_name_zh || ""}
            projectNameEn={settings?.project_name_en || ""}
            ai={ai}
            lastReport={systemStatus?.last_report || null}
            onOpenRisk={openRisk}
            onNewRisk={openNewRisk}
            onImport={openImport}
            onGoTo={navigate}
          />
        )}
        {view === "report" && (
          <ReportPage onToast={showToast} onExported={() => { void handleExported(); }} />
        )}
        {view === "activity" && <ActivityPage onToast={showToast} />}
      </main>

      <footer className="app-footer">
        <span>RiskLens v{systemStatus?.app.version || "1.0.0"}</span>
        <span className="footer-dot">·</span>
        <span>本地优先 / Local-first</span>
        <span className="footer-dot">·</span>
        <span>Claude-assisted risk reporting</span>
        <span className="footer-spacer" />
        <a href="/docs" target="_blank" rel="noreferrer">API Docs <Icon name="arrow-up-right" size={12} /></a>
      </footer>

      {drawer && (
        <RiskDrawer
          key={drawerKey}
          initialMode={drawer.mode}
          risk={drawer.risk}
          aiConfigured={configured}
          onClose={() => setDrawer(null)}
          onSaved={(saved) => { void handleRiskSaved(saved); }}
          onOpenRiskById={openRiskById}
          onToast={showToast}
        />
      )}
      {importOpen && (
        <ImportDialog
          aiConfigured={configured}
          onClose={() => setImportOpen(false)}
          onImported={() => { void handleImported(); }}
          onToast={showToast}
        />
      )}
      {settingsOpen && settings && (
        <SettingsDialog
          settings={settings}
          systemStatus={systemStatus}
          onClose={() => setSettingsOpen(false)}
          onSaved={(saved) => { setSettings(saved); void loadData(true); }}
          onToast={showToast}
        />
      )}
      {toast && <Toast toast={toast} onClose={closeToast} />}
    </div>
  );
}