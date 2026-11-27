import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { HistoryItem, Risk, RiskStatus, SimilarMatch } from "../types";
import {
  STATUS_LABELS,
  STATUS_OPTIONS,
  cn,
  formatDate,
  formatDateTime,
  relativeTime,
  shortModelName,
} from "../utils";
import { Avatar, PriorityBadge, Spinner, useBodyLock, useEscape } from "./Ui";
import { Icon } from "./Icons";
import type { ToastKind } from "./Ui";
import { RiskEditor } from "./RiskEditor";

type DrawerMode = "view" | "edit" | "new";

interface RiskDrawerProps {
  initialMode: DrawerMode;
  risk: Risk | null;
  aiConfigured: boolean;
  onClose: () => void;
  onSaved: (risk: Risk) => void;
  onOpenRiskById: (riskId: number) => void;
  onToast: (message: string, kind?: ToastKind) => void;
}

function SimilarRiskNotice({ match, onClick }: { match: SimilarMatch; onClick: () => void }) {
  return (
    <button type="button" className="similar-notice similar-notice-button" onClick={onClick}>
      <Icon name="link" size={14} />
      <span>
        可能关联已有风险 <strong>{match.risk_code}</strong> · {match.title_zh}
        <em>{Math.round(match.confidence * 100)}% 相似</em>
      </span>
      <Icon name="chevron-right" size={14} />
    </button>
  );
}

function RiskDetail({
  risk,
  onEdit,
  onStatusChange,
  onOpenRiskById,
}: {
  risk: Risk;
  onEdit: () => void;
  onStatusChange: (status: RiskStatus) => Promise<void>;
  onOpenRiskById: (riskId: number) => void;
}) {
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [showAllHistory, setShowAllHistory] = useState(false);
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [similar, setSimilar] = useState<SimilarMatch | null>(null);

  useEffect(() => {
    let active = true;
    setHistoryLoading(true);
    setHistoryError(null);
    api.getRiskHistory(risk.id)
      .then((response) => { if (active) setHistory(response.items); })
      .catch((caught) => { if (active) setHistoryError(caught instanceof ApiError ? caught.message : "历史记录加载失败"); })
      .finally(() => { if (active) setHistoryLoading(false); });
    return () => { active = false; };
  }, [risk.id, risk.revision]);

  useEffect(() => {
    let active = true;
    api.findSimilar(risk.title_zh, risk.title_en, risk.id)
      .then((response) => { if (active) setSimilar(response.match); })
      .catch(() => { if (active) setSimilar(null); });
    return () => { active = false; };
  }, [risk.id, risk.title_zh, risk.title_en]);

  const changeStatus = async (status: RiskStatus) => {
    if (status === risk.status || updatingStatus) return;
    setUpdatingStatus(true);
    try {
      await onStatusChange(status);
    } finally {
      setUpdatingStatus(false);
    }
  };

  const visibleHistory = showAllHistory ? history : history.slice(0, 5);
  const createdEvent = history.find((item) => item.action === "created");

  return (
    <div className="drawer-detail">
      <div className="drawer-body">
        <div className="detail-heading">
          <div className="detail-code-line">
            <span className="detail-code">{risk.risk_code}</span>
            <span className={cn("category-chip", `category-${risk.category}`)}>{risk.category_label.zh}</span>
            {risk.high_impact && <span className="high-flag"><span />高影响 / High impact</span>}
          </div>
          <h2>{risk.title_zh}</h2>
          <p className="detail-title-en">{risk.title_en || "English title not provided"}</p>
          <div className="detail-meta-line">
            <span><Avatar owner={risk.owner} size="sm" /> {risk.owner || "待指定"}</span>
            {risk.due_date && <span><Icon name="calendar" size={13} /> 目标 {formatDate(risk.due_date)}</span>}
            <span><Icon name="clock" size={13} /> 更新于 {relativeTime(risk.updated_at)}</span>
            <span className="detail-meta-revision">v{risk.revision}</span>
          </div>
          {risk.tags.length > 0 && <div className="tag-list">{risk.tags.map((tag) => <span key={tag} className="tag">{tag}</span>)}</div>}
        </div>

        {similar && <SimilarRiskNotice match={similar} onClick={() => onOpenRiskById(similar.id)} />}

        <section className="detail-section">
          <div className="detail-section-head">
            <h3>跟踪状态 <span>Status</span></h3>
            <span className="detail-updated">最近更新 {formatDateTime(risk.updated_at)}</span>
          </div>
          <div className="status-control" role="group" aria-label="更新风险状态">
            {STATUS_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                className={cn("status-control-button", `status-control-${option.value.replace("_", "-")}`, risk.status === option.value && "active")}
                onClick={() => changeStatus(option.value)}
                disabled={updatingStatus}
              >
                <span className="status-dot" />
                {option.label}
                <span className="status-control-en">{STATUS_LABELS[option.value].en}</span>
              </button>
            ))}
          </div>
        </section>

        <section className="detail-section">
          <div className="detail-section-head"><h3>风险描述 <span>Context</span></h3></div>
          <div className="bilingual-copy">
            <p>{risk.description_zh || "尚未补充中文描述。"}</p>
            <p className="copy-en">{risk.description_en || "English description not provided."}</p>
          </div>
        </section>

        <section className="detail-section assessment-section">
          <div className="detail-section-head">
            <h3>评估 <span>Assessment</span></h3>
            <span className="detail-assessment-note">影响 × 可能性</span>
          </div>
          <div className="assessment-grid">
            <div className="assessment-cell">
              <span>影响程度 / Impact</span>
              <strong>{risk.impact}<em>/5</em></strong>
              <div className="impact-bars-large">{[1, 2, 3, 4, 5].map((step) => <span key={step} className={cn("impact-bar", step <= risk.impact && "filled")} />)}</div>
            </div>
            <div className="assessment-cell">
              <span>可能性 / Likelihood</span>
              <strong>{risk.likelihood}<em>/5</em></strong>
              <div className="impact-bars-large green">{[1, 2, 3, 4, 5].map((step) => <span key={step} className={cn("impact-bar", step <= risk.likelihood && "filled")} />)}</div>
            </div>
            <div className="assessment-cell score-cell">
              <span>综合评分 / Score</span>
              <strong>{risk.score}</strong>
              <span className="score-hint">影响 × 可能性</span>
            </div>
            <div className="assessment-cell priority-cell-detail">
              <span>优先级 / Priority</span>
              <PriorityBadge priority={risk.priority} large />
              <span className="score-hint">{risk.priority === "P1" ? "需进入管理层议程" : risk.priority === "P2" ? "本周需明确动作" : "按节奏跟踪"}</span>
            </div>
          </div>
        </section>

        <section className="detail-section response-section">
          <div className="detail-section-head">
            <h3>处理建议 <span>Response plan</span></h3>
            <span className="response-mark"><Icon name="shield" size={14} /> ACTION</span>
          </div>
          {risk.mitigation_zh || risk.mitigation_en ? (
            <div className="bilingual-copy">
              <p>{risk.mitigation_zh || "尚未补充中文处理建议。"}</p>
              <p className="copy-en">{risk.mitigation_en || "English response not provided."}</p>
            </div>
          ) : (
            <div className="response-empty"><p>还没有处置计划。编辑风险，或让 Claude 起草一份建议。</p></div>
          )}
          {risk.has_ai && (
            <div className="ai-provenance">
              <Icon name="sparkles" size={13} /> 曾由 {shortModelName(risk.ai_model)} 辅助研判{risk.ai_analyzed_at ? ` · ${relativeTime(risk.ai_analyzed_at)}` : ""}
            </div>
          )}
        </section>

        <section className="detail-section history-section">
          <div className="detail-section-head">
            <h3>变更历史 <span>Change log</span></h3>
            <span className="history-count">{history.length} 条记录</span>
          </div>
          {historyLoading ? (
            <div className="history-loading"><Spinner size={16} /> 正在读取变更记录…</div>
          ) : historyError ? (
            <p className="history-error">{historyError}</p>
          ) : (
            <>
              <div className="timeline">
                {visibleHistory.map((item) => (
                  <div key={item.id} className="timeline-item">
                    <span className={cn("timeline-dot", item.action === "created" && "created")} />
                    <div className="timeline-body">
                      <div className="timeline-head">
                        <strong>{item.action === "created" ? "创建风险" : "更新风险"}</strong>
                        <span>{relativeTime(item.timestamp)}</span>
                      </div>
                      <p>{item.summary_zh}</p>
                      <span className="timeline-meta">{item.actor} · {formatDateTime(item.timestamp)}</span>
                    </div>
                  </div>
                ))}
                {!history.length && <p className="history-empty">暂无记录。</p>}
              </div>
              {history.length > 5 && (
                <button type="button" className="history-toggle" onClick={() => setShowAllHistory((current) => !current)}>
                  {showAllHistory ? "收起历史" : `展开全部 ${history.length} 条记录`}
                  <Icon name={showAllHistory ? "chevron-down" : "chevron-right"} size={14} />
                </button>
              )}
              {createdEvent && <p className="created-note">首次记录于 {formatDateTime(createdEvent.timestamp)} · 数据保存在本地 SQLite</p>}
            </>
          )}
        </section>
      </div>
      <div className="drawer-footer">
        <span className="footer-note"><Icon name="history" size={14} /> 所有状态与评分变更均被记录</span>
        <div className="footer-actions">
          <button type="button" className="button button-primary" onClick={onEdit}>
            <Icon name="edit" size={15} /> 编辑风险
          </button>
        </div>
      </div>
    </div>
  );
}

export function RiskDrawer({
  initialMode,
  risk,
  aiConfigured,
  onClose,
  onSaved,
  onOpenRiskById,
  onToast,
}: RiskDrawerProps) {
  const [mode, setMode] = useState<DrawerMode>(initialMode === "new" ? "new" : initialMode);
  const [currentRisk, setCurrentRisk] = useState<Risk | null>(risk);
  useBodyLock(true);
  useEscape(() => {
    if (mode !== "view" && currentRisk) setMode("view");
    else onClose();
  });

  useEffect(() => {
    setCurrentRisk(risk);
    setMode(initialMode);
  }, [risk?.id, initialMode]);

  const handleSaved = (saved: Risk) => {
    setCurrentRisk(saved);
    setMode("view");
    onSaved(saved);
  };

  const handleStatusChange = async (status: RiskStatus) => {
    if (!currentRisk) return;
    try {
      const updated = await api.updateRiskStatus(currentRisk.id, status);
      setCurrentRisk(updated);
      onSaved(updated);
      onToast(`状态已更新为「${STATUS_LABELS[status].zh}」。`, "success");
    } catch (caught) {
      onToast(caught instanceof ApiError ? caught.message : "状态更新失败，请重试。", "error");
    }
  };

  const handleOpenRiskById = (riskId: number) => {
    onOpenRiskById(riskId);
  };

  const isEditor = mode === "new" || mode === "edit";
  const headerTitle = isEditor ? "风险录入" : "风险详情";
  const headerEn = isEditor ? "RISK FORM" : "RISK DETAIL";

  return (
    <div className="drawer-layer" role="dialog" aria-modal="true" aria-label={headerTitle}>
      <button type="button" className="drawer-backdrop" onClick={onClose} aria-label="关闭面板" />
      <aside className="drawer">
        <header className="drawer-head">
          <div>
            <span className="aside-eyebrow">{headerEn}</span>
            <h2>{headerTitle}</h2>
          </div>
          <button type="button" className="icon-button drawer-close" onClick={onClose} aria-label="关闭">
            <Icon name="close" size={19} />
          </button>
        </header>
        {mode === "view" && currentRisk ? (
          <RiskDetail
            risk={currentRisk}
            onEdit={() => setMode("edit")}
            onStatusChange={handleStatusChange}
            onOpenRiskById={handleOpenRiskById}
          />
        ) : (
          <RiskEditor
            risk={mode === "edit" ? currentRisk : null}
            isNew={mode === "new"}
            aiConfigured={aiConfigured}
            onCancel={() => { if (currentRisk) setMode("view"); else onClose(); }}
            onSaved={handleSaved}
            onToast={onToast}
          />
        )}
      </aside>
    </div>
  );
}