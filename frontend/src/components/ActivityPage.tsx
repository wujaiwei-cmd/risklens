import { useEffect, useMemo, useState } from "react";
import { api, ApiError } from "../api";
import type { HistoryItem } from "../types";
import { cn, formatDate, formatDateTime } from "../utils";
import { EmptyState, Spinner } from "./Ui";
import { Icon } from "./Icons";
import type { ToastKind } from "./Ui";

type EntityFilter = "all" | "risk" | "report" | "import" | "settings";

interface ActivityPageProps {
  onToast: (message: string, kind?: ToastKind) => void;
}

const entityOptions: Array<{ value: EntityFilter; label: string; en: string }> = [
  { value: "all", label: "全部", en: "All" },
  { value: "risk", label: "风险", en: "Risks" },
  { value: "report", label: "报告", en: "Reports" },
  { value: "import", label: "导入", en: "Imports" },
  { value: "settings", label: "设置", en: "Settings" },
];

function actionLabel(item: HistoryItem): string {
  const labels: Record<string, string> = {
    created: "创建",
    updated: "更新",
    imported: "导入",
    exported: "归档",
    baseline_created: "基线",
  };
  return labels[item.action] || item.action;
}

function entityIcon(item: HistoryItem): "alert" | "report" | "upload" | "settings" | "history" {
  if (item.entity_type === "risk") return "alert";
  if (item.entity_type === "report") return "report";
  if (item.entity_type === "import") return "upload";
  if (item.entity_type === "settings") return "settings";
  return "history";
}

function metadataTags(item: HistoryItem): string[] {
  const tags: string[] = [];
  const metadata = item.metadata || {};
  if (Array.isArray(metadata.changed_fields)) {
    const labels: Record<string, string> = {
      title_zh: "标题", title_en: "英文标题", description_zh: "描述", description_en: "英文描述",
      category: "分类", owner: "负责人", status: "状态", likelihood: "可能性", impact: "影响",
      score: "评分", priority: "优先级", mitigation_zh: "处理建议", mitigation_en: "英文建议",
      due_date: "截止日期", tags: "标签",
    };
    tags.push(...(metadata.changed_fields as string[]).map((field) => labels[field] || field).slice(0, 6));
  }
  if (typeof metadata.formats === "string" && metadata.formats) {
    tags.push(...metadata.formats.split(",").map((format) => format.trim().toUpperCase()));
  }
  if (metadata.summary && typeof metadata.summary === "object") {
    const summary = metadata.summary as Record<string, unknown>;
    if (summary.auto_analyzed) tags.push("AI 补齐");
  }
  if (metadata.source === "import") tags.push("批量导入");
  return tags.filter(Boolean);
}

export function ActivityPage({ onToast }: ActivityPageProps) {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [entityFilter, setEntityFilter] = useState<EntityFilter>("all");
  const [hasMore, setHasMore] = useState(false);
  const [nextBeforeId, setNextBeforeId] = useState<number | null>(null);

  const load = async (beforeId?: number | null, append = false) => {
    if (append) setLoadingMore(true);
    else setLoading(true);
    setError(null);
    try {
      const response = await api.getActivity(120, beforeId);
      setItems((current) => (append ? [...current, ...response.items] : response.items));
      setHasMore(response.has_more);
      setNextBeforeId(response.next_before_id);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "变更记录加载失败。");
      if (!append) onToast(caught instanceof ApiError ? caught.message : "变更记录加载失败。", "error");
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  };

  useEffect(() => { void load(); }, []);

  const filtered = useMemo(
    () => (entityFilter === "all" ? items : items.filter((item) => item.entity_type === entityFilter)),
    [items, entityFilter],
  );

  const grouped = useMemo(() => {
    const groups = new Map<string, HistoryItem[]>();
    filtered.forEach((item) => {
      const key = formatDate(item.timestamp);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key)!.push(item);
    });
    return Array.from(groups.entries());
  }, [filtered]);

  const counts = useMemo(() => {
    const result: Record<EntityFilter, number> = { all: items.length, risk: 0, report: 0, import: 0, settings: 0 };
    items.forEach((item) => {
      if (item.entity_type in result) result[item.entity_type as EntityFilter] += 1;
    });
    return result;
  }, [items]);

  return (
    <div className="page page-activity">
      <section className="page-intro activity-intro">
        <div className="page-intro-copy">
          <div className="eyebrow-row">
            <span className="live-dot" />
            <span className="eyebrow">AUDIT TRAIL</span>
            <span className="eyebrow-divider">/</span>
            <span className="eyebrow-muted">变更记录</span>
          </div>
          <h1>一条风险的完整来路。</h1>
          <p className="page-subtitle">
            每次创建、评估调整、状态流转、导入与导出，都会写入本地变更日志。不是覆盖历史，而是让判断过程可以被回看。
          </p>
        </div>
        <div className="activity-stats">
          <div><strong>{items.length}</strong><span>已加载记录</span></div>
          <div><strong>{counts.risk}</strong><span>风险变更</span></div>
          <div><strong>{counts.report}</strong><span>报告归档</span></div>
        </div>
      </section>

      <div className="activity-layout">
        <aside className="activity-aside">
          <span className="activity-filter-label">按来源筛选 / FILTER</span>
          <div className="activity-filters">
            {entityOptions.map((option) => (
              <button
                key={option.value}
                type="button"
                className={cn("activity-filter", entityFilter === option.value && "active")}
                onClick={() => setEntityFilter(option.value)}
              >
                <span>{option.label}</span>
                <em>{option.en}</em>
                <strong>{counts[option.value]}</strong>
              </button>
            ))}
          </div>
          <div className="audit-storage-card">
            <span className="audit-storage-icon"><Icon name="database" size={17} /></span>
            <div>
              <strong>LOCAL SQLITE</strong>
              <p>全量审计日志保存在 data/risklens.db，可随时备份或迁移。</p>
            </div>
          </div>
          <button type="button" className="button button-secondary button-small refresh-button" onClick={() => void load()} disabled={loading}>
            <Icon name="refresh" size={14} /> 刷新记录
          </button>
        </aside>

        <section className="activity-feed">
          {loading ? (
            <div className="activity-loading"><Spinner size={18} /> 正在读取变更日志…</div>
          ) : error ? (
            <div className="activity-error"><Icon name="alert" size={18} /> {error}</div>
          ) : grouped.length === 0 ? (
            <EmptyState
              icon="history"
              title={entityFilter === "all" ? "还没有变更记录" : "该来源下暂无记录"}
              description="新建一条风险或导出一次报告，变更会立即出现在这里。"
            />
          ) : (
            <>
              {grouped.map(([date, entries]) => (
                <div className="activity-day" key={date}>
                  <div className="activity-day-head">
                    <span>{date}</span>
                    {date === formatDate(new Date().toISOString()) && <em>今天 / TODAY</em>}
                    <span className="activity-day-line" />
                    <span className="activity-day-count">{entries.length} 条</span>
                  </div>
                  <div className="activity-events">
                    {entries.map((item) => {
                      const tags = metadataTags(item);
                      return (
                        <article className="activity-event" key={item.id}>
                          <span className={cn("event-icon", `event-icon-${item.entity_type}`)}>
                            <Icon name={entityIcon(item)} size={16} />
                          </span>
                          <div className="event-main">
                            <div className="event-head">
                              <div className="event-heading">
                                <span className="event-action">{actionLabel(item)}</span>
                                <span className="event-entity">
                                  {item.entity_type === "risk" ? "风险变更" : item.entity_type === "report" ? "报告归档" : item.entity_type === "import" ? "批量导入" : item.entity_type === "settings" ? "设置更新" : item.entity_type}
                                  {item.entity_id && <code>{item.entity_id}</code>}
                                </span>
                              </div>
                              <time title={formatDateTime(item.timestamp)}>{formatDateTime(item.timestamp)}</time>
                            </div>
                            <p className="event-summary">{item.summary_zh}</p>
                            {item.summary_en && item.summary_zh !== item.summary_en && <p className="event-summary-en">{item.summary_en}</p>}
                            {(tags.length > 0 || item.actor) && (
                              <div className="event-meta-row">
                                <span className="event-actor"><Icon name="user" size={12} /> {item.actor || "system"}</span>
                                {tags.map((tag) => <span key={tag} className="event-tag">{tag}</span>)}
                              </div>
                            )}
                          </div>
                        </article>
                      );
                    })}
                  </div>
                </div>
              ))}
              {hasMore && (
                <button type="button" className="load-more" onClick={() => void load(nextBeforeId, true)} disabled={loadingMore}>
                  {loadingMore ? <><Spinner size={15} /> 读取中…</> : <>加载更早记录 <Icon name="chevron-down" size={14} /></>}
                </button>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
}