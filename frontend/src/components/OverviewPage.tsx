import { useMemo, useState } from "react";
import type { AiStatus, LastReport, Priority, Risk, RiskStatus, RiskSummary, View } from "../types";
import {
  CATEGORY_LABELS,
  cn,
  formatDate,
  formatPercent,
  relativeTime,
  STATUS_LABELS,
  priorityClass,
} from "../utils";
import { Avatar, EmptyState, ImpactMeter, PriorityBadge, StatusPill } from "./Ui";
import { Icon } from "./Icons";

type StatusFilter = "all" | RiskStatus;
type PriorityFilter = "all" | Priority;
type SortMode = "impact" | "updated";

interface OverviewPageProps {
  risks: Risk[];
  summary: RiskSummary;
  projectNameZh: string;
  projectNameEn: string;
  ai: AiStatus | null;
  lastReport: LastReport | null;
  onOpenRisk: (risk: Risk) => void;
  onNewRisk: () => void;
  onImport: () => void;
  onGoTo: (view: View) => void;
}

const statusTabs: Array<{ value: StatusFilter; zh: string; en: string }> = [
  { value: "all", zh: "全部", en: "All" },
  { value: "open", zh: "开放", en: "Open" },
  { value: "in_progress", zh: "处理中", en: "In progress" },
  { value: "closed", zh: "已关闭", en: "Closed" },
];

function MetricCard({
  index,
  label,
  labelEn,
  value,
  note,
  icon,
  tone,
}: {
  index: string;
  label: string;
  labelEn: string;
  value: number;
  note: string;
  icon: "layers" | "alert" | "shield" | "check-circle";
  tone: "default" | "alert" | "amber" | "muted";
}) {
  return (
    <article className={cn("metric-card", `metric-${tone}`)}>
      <div className="metric-top">
        <span className="metric-label">
          {label}
          <span>{labelEn}</span>
        </span>
        <span className="metric-icon"><Icon name={icon} size={18} /></span>
      </div>
      <div className="metric-value-row">
        <span className="metric-value">{value}</span>
        <span className="metric-index">{index}</span>
      </div>
      <p className="metric-note">{note}</p>
    </article>
  );
}

function FocusCard({
  risks,
  onOpenRisk,
}: {
  risks: Risk[];
  onOpenRisk: (risk: Risk) => void;
}) {
  return (
    <section className="focus-card">
      <div className="focus-card-head">
        <div>
          <span className="aside-eyebrow">FOCUS / 本期焦点</span>
          <h2>需要管理层看见的风险</h2>
        </div>
        <span className="focus-count">TOP {risks.length}</span>
      </div>
      <div className="focus-list">
        {risks.length === 0 && (
          <p className="focus-empty">当前没有未关闭的高影响风险。</p>
        )}
        {risks.map((risk, index) => (
          <button
            key={risk.id}
            type="button"
            className="focus-item"
            onClick={() => onOpenRisk(risk)}
          >
            <span className="focus-rank">{String(index + 1).padStart(2, "0")}</span>
            <span className="focus-main">
              <span className="focus-title">{risk.title_zh}</span>
              <span className="focus-title-en">{risk.title_en || CATEGORY_LABELS[risk.category].en}</span>
              <span className="focus-meta">
                <span className={cn("priority-badge", priorityClass(risk.priority), "priority-badge-dark")}>{risk.priority}</span>
                <span>{risk.category_label.zh}</span>
                <span className="focus-dot">·</span>
                <span>影响 {risk.impact}/5</span>
                <span className="focus-dot">·</span>
                <span>{risk.owner || "待指定"}</span>
              </span>
            </span>
            <span className="focus-score">
              <strong>{risk.score}</strong>
              <span>score</span>
            </span>
            <Icon name="chevron-right" size={16} className="focus-arrow" />
          </button>
        ))}
      </div>
      <button type="button" className="focus-footer-link" onClick={() => onOpenRisk(risks[0])} disabled={!risks.length}>
        查看首要风险详情
        <Icon name="arrow-up-right" size={14} />
      </button>
    </section>
  );
}

function RecentActivity({
  risks,
  onOpenRisk,
  onViewAll,
}: {
  risks: Risk[];
  onOpenRisk: (risk: Risk) => void;
  onViewAll: () => void;
}) {
  return (
    <section className="aside-card recent-card">
      <div className="aside-card-head">
        <div>
          <span className="aside-eyebrow">RECENT / 最近变化</span>
          <h2>风险动态</h2>
        </div>
        <button type="button" className="text-button" onClick={onViewAll}>
          全部记录 <Icon name="arrow-right" size={13} />
        </button>
      </div>
      <div className="recent-list">
        {risks.map((risk) => (
          <button key={risk.id} className="recent-item" type="button" onClick={() => onOpenRisk(risk)}>
            <span className={cn("recent-dot", `recent-dot-${risk.status.replace("_", "-")}`)} />
            <span className="recent-body">
              <span className="recent-title">{risk.title_zh}</span>
              <span className="recent-meta">
                {risk.status_label.zh} · 更新于 {relativeTime(risk.updated_at)}
              </span>
            </span>
            <Icon name="chevron-right" size={14} />
          </button>
        ))}
        {!risks.length && <p className="focus-empty recent-empty">暂无风险更新。</p>}
      </div>
    </section>
  );
}

export function OverviewPage({
  risks,
  summary,
  projectNameZh,
  projectNameEn,
  ai,
  lastReport,
  onOpenRisk,
  onNewRisk,
  onImport,
  onGoTo,
}: OverviewPageProps) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [priorityFilter, setPriorityFilter] = useState<PriorityFilter>("all");
  const [sortMode, setSortMode] = useState<SortMode>("impact");

  const activeHigh = useMemo(
    () =>
      risks
        .filter((risk) => risk.high_impact)
        .sort((a, b) => b.impact - a.impact || b.score - a.score || b.updated_at.localeCompare(a.updated_at))
        .slice(0, 3),
    [risks],
  );

  const recent = useMemo(
    () => [...risks].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 3),
    [risks],
  );

  const filtered = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    const result = risks.filter((risk) => {
      if (statusFilter !== "all" && risk.status !== statusFilter) return false;
      if (priorityFilter !== "all" && risk.priority !== priorityFilter) return false;
      if (!normalizedQuery) return true;
      const haystack = [
        risk.risk_code,
        risk.title_zh,
        risk.title_en,
        risk.description_zh,
        risk.description_en,
        risk.owner,
        risk.category_label.zh,
        risk.category_label.en,
        ...(risk.tags || []),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(normalizedQuery);
    });
    return result.sort((a, b) => {
      if (sortMode === "updated") {
        return b.updated_at.localeCompare(a.updated_at);
      }
      const statusRank = (risk: Risk) => (risk.status === "closed" ? 1 : 0);
      return (
        statusRank(a) - statusRank(b) ||
        b.impact - a.impact ||
        b.score - a.score ||
        b.updated_at.localeCompare(a.updated_at)
      );
    });
  }, [risks, query, statusFilter, priorityFilter, sortMode]);

  const hasFilters = Boolean(query) || statusFilter !== "all" || priorityFilter !== "all";
  const statusCounts: Record<StatusFilter, number> = {
    all: summary.total,
    open: summary.open,
    in_progress: summary.in_progress,
    closed: summary.closed,
  };

  const clearFilters = () => {
    setQuery("");
    setStatusFilter("all");
    setPriorityFilter("all");
  };

  return (
    <div className="page page-overview">
      <section className="page-intro">
        <div className="page-intro-copy">
          <div className="eyebrow-row">
            <span className="live-dot" />
            <span className="eyebrow">RISK OPERATIONS</span>
            <span className="eyebrow-divider">/</span>
            <span className="eyebrow-muted">风险运营</span>
            <span className="project-chip">{projectNameZh || projectNameEn}</span>
          </div>
          <h1>项目风险控制台</h1>
          <p className="page-subtitle">
            把散落的判断，整理成可汇报的行动。持续跟踪风险变化，让每一次周会都从同一份事实出发。
          </p>
        </div>
        <div className="page-intro-side">
          {lastReport && (
            <button type="button" className="last-report-chip" onClick={() => onGoTo("report")}>
              <span className="last-report-icon"><Icon name="report" size={16} /></span>
              <span>
                <span className="last-report-label">上次报告 / Last report</span>
                <strong>
                  {lastReport.is_baseline
                    ? "演示基线 · 待生成首份报告"
                    : `${formatDate(lastReport.generated_at)} · ${lastReport.risk_count} 项风险`}
                </strong>
              </span>
              <Icon name="chevron-right" size={14} />
            </button>
          )}
          <div className="intro-actions">
            <button type="button" className="button button-secondary" onClick={onImport}>
              <Icon name="upload" size={16} /> 批量导入
            </button>
            <button type="button" className="button button-primary" onClick={onNewRisk}>
              <Icon name="plus" size={17} /> 新建风险
            </button>
          </div>
        </div>
      </section>

      <section className="metric-grid" aria-label="风险概览">
        <MetricCard
          index="01"
          label="活跃风险"
          labelEn="Active"
          value={summary.active}
          note={`开放 ${summary.open} 项 · 处理中 ${summary.in_progress} 项`}
          icon="layers"
          tone="default"
        />
        <MetricCard
          index="02"
          label="高影响风险"
          labelEn="High impact"
          value={summary.high_impact}
          note="影响程度 ≥ 4，尚未关闭"
          icon="alert"
          tone="alert"
        />
        <MetricCard
          index="03"
          label="P1 关键风险"
          labelEn="Priority one"
          value={summary.p1_active}
          note="建议进入本周管理层议程"
          icon="shield"
          tone="amber"
        />
        <MetricCard
          index="04"
          label="已关闭"
          labelEn="Closed"
          value={summary.closed}
          note={`关闭率 ${formatPercent(summary.closed, summary.total)} · 保留历史可追溯`}
          icon="check-circle"
          tone="muted"
        />
      </section>

      <section className="workspace-grid">
        <div className="risk-panel">
          <div className="risk-panel-head">
            <div>
              <div className="panel-title-row">
                <h2>风险清单</h2>
                <span className="panel-count">{summary.total}</span>
              </div>
              <p className="panel-subtitle">RISK REGISTER · 按影响与评分排序</p>
            </div>
            <div className="risk-panel-actions">
              <div className="search-box">
                <Icon name="search" size={16} />
                <input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="搜索风险、负责人或标签"
                  aria-label="搜索风险"
                />
                {query && (
                  <button type="button" className="search-clear" onClick={() => setQuery("")} aria-label="清除搜索">
                    <Icon name="close" size={13} />
                  </button>
                )}
              </div>
            </div>
          </div>

          <div className="filter-bar">
            <div className="status-tabs" role="tablist" aria-label="按状态筛选">
              {statusTabs.map((tab) => (
                <button
                  key={tab.value}
                  type="button"
                  role="tab"
                  aria-selected={statusFilter === tab.value}
                  className={cn("status-tab", statusFilter === tab.value && "active")}
                  onClick={() => setStatusFilter(tab.value)}
                >
                  {tab.zh}
                  <span>{statusCounts[tab.value]}</span>
                </button>
              ))}
            </div>
            <div className="filter-selects">
              <label className="select-wrap select-wrap-compact">
                <Icon name="filter" size={14} />
                <select
                  value={priorityFilter}
                  onChange={(event) => setPriorityFilter(event.target.value as PriorityFilter)}
                  aria-label="按优先级筛选"
                >
                  <option value="all">全部优先级</option>
                  <option value="P1">P1</option>
                  <option value="P2">P2</option>
                  <option value="P3">P3</option>
                  <option value="P4">P4</option>
                </select>
                <Icon name="chevron-down" size={13} />
              </label>
              <label className="select-wrap select-wrap-compact sort-select">
                <select
                  value={sortMode}
                  onChange={(event) => setSortMode(event.target.value as SortMode)}
                  aria-label="排序方式"
                >
                  <option value="impact">影响优先</option>
                  <option value="updated">最近更新</option>
                </select>
                <Icon name="chevron-down" size={13} />
              </label>
            </div>
          </div>

          {filtered.length > 0 ? (
            <div className="risk-table-wrap">
              <table className="risk-table">
                <thead>
                  <tr>
                    <th className="th-risk">风险 / Risk</th>
                    <th className="th-category">分类</th>
                    <th className="th-impact">影响</th>
                    <th className="th-priority">优先级</th>
                    <th className="th-status">状态</th>
                    <th className="th-owner">负责人</th>
                    <th className="th-updated">更新</th>
                    <th className="th-open"><span className="sr-only">操作</span></th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((risk) => (
                    <tr
                      key={risk.id}
                      className={cn("risk-row", risk.high_impact && "risk-row-high", risk.status === "closed" && "risk-row-closed")}
                      onClick={() => onOpenRisk(risk)}
                      tabIndex={0}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          onOpenRisk(risk);
                        }
                      }}
                      aria-label={`打开风险 ${risk.title_zh}`}
                    >
                      <td className="td-risk">
                        <div className="risk-identity">
                          <div className="risk-code-row">
                            <span className="risk-code">{risk.risk_code}</span>
                            {risk.high_impact && <span className="high-flag"><span />高影响</span>}
                            {risk.status === "closed" && <span className="closed-flag">已关闭</span>}
                          </div>
                          <span className="risk-title">{risk.title_zh}</span>
                          <span className="risk-title-en">{risk.title_en || "English title pending"}</span>
                        </div>
                      </td>
                      <td className="td-category">
                        <span className={cn("category-chip", `category-${risk.category}`)}>
                          {risk.category_label.zh}
                        </span>
                      </td>
                      <td className="td-impact">
                        <div className="impact-cell">
                          <span className={cn("impact-number", risk.impact >= 4 && "impact-number-high")}>
                            {risk.impact}<span>/5</span>
                          </span>
                          <ImpactMeter value={risk.impact} />
                        </div>
                      </td>
                      <td className="td-priority">
                        <div className="priority-cell">
                          <PriorityBadge priority={risk.priority} />
                          <span className="score-small">{risk.score}</span>
                        </div>
                      </td>
                      <td className="td-status"><StatusPill status={risk.status} /></td>
                      <td className="td-owner">
                        <div className="owner-cell">
                          <Avatar owner={risk.owner} size="sm" />
                          <span>{risk.owner || "待指定"}</span>
                        </div>
                      </td>
                      <td className="td-updated" title={risk.updated_at}>
                        <span>{relativeTime(risk.updated_at)}</span>
                        <span className="updated-date">{formatDate(risk.updated_at)}</span>
                      </td>
                      <td className="td-open">
                        <span className="row-arrow"><Icon name="chevron-right" size={15} /></span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="table-footer">
                <span>显示 {filtered.length} / {summary.total} 项</span>
                <span className="table-footer-note">
                  <span className="legend-dot" /> 高影响行以暖色标记 · 点击任意行查看详情与历史
                </span>
              </div>
            </div>
          ) : (
            <EmptyState
              icon="search"
              title={hasFilters ? "没有匹配的风险" : "还没有风险记录"}
              description={hasFilters ? "试着调整筛选条件，或清空搜索词。" : "从新建一条风险开始，建立你的项目跟踪基线。"}
              action={
                hasFilters ? (
                  <button type="button" className="button button-secondary button-small" onClick={clearFilters}>
                    清空筛选
                  </button>
                ) : (
                  <button type="button" className="button button-primary button-small" onClick={onNewRisk}>
                    <Icon name="plus" size={15} /> 新建风险
                  </button>
                )
              }
            />
          )}
        </div>

        <aside className="overview-aside">
          <FocusCard risks={activeHigh} onOpenRisk={onOpenRisk} />
          <RecentActivity risks={recent} onOpenRisk={onOpenRisk} onViewAll={() => onGoTo("activity")} />
          <section className="report-cta">
            <div className="report-cta-top">
              <span className="report-cta-icon"><Icon name="report" size={18} /></span>
              <span className="aside-eyebrow">WEEKLY READY</span>
            </div>
            <h2>让报告替你<br />把变化讲清楚。</h2>
            <p>
              自动汇总风险清单、本期变化与中英双语处理建议，一键生成 PDF、Markdown 与 JSON。
            </p>
            <button type="button" className="button button-light" onClick={() => onGoTo("report")}>
              打开报告中心 <Icon name="arrow-right" size={15} />
            </button>
            <div className="report-cta-foot">
              <span className={cn("ai-status-dot", ai?.configured ? "online" : "local")} />
              {ai?.configured ? `Claude ${ai.model}` : "本地规则模式 · 可接入 Claude"}
            </div>
          </section>
        </aside>
      </section>
    </div>
  );
}