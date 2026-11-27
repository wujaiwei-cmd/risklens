import type { ReportChangeItem, ReportPreview } from "../types";
import { cn } from "../utils";
import { PriorityBadge, StatusPill } from "./Ui";
import { Icon } from "./Icons";

function ChangeList({
  title,
  titleEn,
  items,
  kind,
}: {
  title: string;
  titleEn: string;
  items: ReportChangeItem[];
  kind: "new" | "updated" | "resolved";
}) {
  if (!items.length) return null;
  return (
    <div className={cn("change-list", `change-list-${kind}`)}>
      <div className="change-list-head">
        <span className="change-list-icon">
          <Icon name={kind === "new" ? "plus" : kind === "resolved" ? "check" : "refresh"} size={14} />
        </span>
        <span>{title} <em>{titleEn}</em></span>
        <strong>{items.length}</strong>
      </div>
      <div className="change-list-items">
        {items.slice(0, 6).map((item) => (
          <div key={item.id} className="change-item">
            <span className="change-code">{item.risk_code}</span>
            <span className="change-title">{item.title_zh}</span>
            {item.previous_status && item.previous_status !== item.status ? (
              <span className="change-transition">
                {item.previous_status_zh} → {item.status_zh}
              </span>
            ) : (
              <span className="change-revision">v{item.previous_revision} → v{item.revision}</span>
            )}
          </div>
        ))}
        {items.length > 6 && <span className="change-more">另有 {items.length - 6} 项</span>}
      </div>
    </div>
  );
}

export function ReportDocument({ report }: { report: ReportPreview }) {
  const { meta, summary, changes } = report;
  return (
    <article className="report-sheet">
      <header className="report-doc-head">
        <div className="report-doc-topline">
          <span className="report-brand"><span className="report-brand-mark" /> RISKLENS · PROJECT RISK REPORT</span>
          <span className="live-preview-pill"><span /> LIVE PREVIEW</span>
        </div>
        <div className="report-title-row">
          <div>
            <span className="report-overline">WEEKLY RISK & RESPONSE / 项目风险周报</span>
            <h1>{meta.report_title_zh}</h1>
            <p className="report-title-en">{meta.report_title_en}</p>
          </div>
          <div className="report-meta-block">
            <div><span>项目 / Project</span><strong>{meta.project_name_zh}</strong><em>{meta.project_name_en}</em></div>
            <div><span>生成 / Generated</span><strong>{meta.generated_at_display}</strong></div>
            <div><span>报告编号 / Report ID</span><strong>{meta.report_code || "DRAFT · 尚未归档"}</strong></div>
          </div>
        </div>
        <div className="report-meta-strip">
          <span><Icon name="layers" size={13} /> {meta.scope_zh} / {meta.scope_en}</span>
          <span><Icon name="user" size={13} /> {meta.prepared_by}</span>
          <span><Icon name="database" size={13} /> LOCAL SQLITE · CHANGE-TRACKED</span>
        </div>
      </header>

      <section className="report-stats">
        <div><strong>{summary.total}</strong><span>跟踪风险 / Tracked</span></div>
        <div><strong>{summary.active}</strong><span>活跃风险 / Active</span></div>
        <div className="report-stat-alert"><strong>{summary.high_impact}</strong><span>高影响 / High impact</span></div>
        <div className={summary.p1_active ? "report-stat-amber" : ""}><strong>{summary.p1_active}</strong><span>P1 风险 / Priority 1</span></div>
        <div><strong>{summary.closed}</strong><span>已关闭 / Closed</span></div>
      </section>

      <section className="report-section">
        <div className="report-section-heading">
          <span className="report-section-index">01</span>
          <h2>执行摘要 <span>Executive Summary</span></h2>
        </div>
        <p className="report-summary-zh">{report.executive_summary.zh}</p>
        <p className="report-summary-en">{report.executive_summary.en}</p>
      </section>

      <section className="report-section">
        <div className="report-section-heading">
          <span className="report-section-index">02</span>
          <h2>本期变化 <span>Changes Since Last Report</span></h2>
          {changes.previous && (
            <span className="report-section-baseline">VS {changes.previous.report_code}</span>
          )}
        </div>
        {changes.has_previous ? (
          <>
            <div className="change-summary-cards">
              <div className="change-summary-card new"><strong>{changes.counts.new}</strong><span>新增 / New</span></div>
              <div className="change-summary-card updated"><strong>{changes.counts.updated}</strong><span>更新 / Updated</span></div>
              <div className="change-summary-card resolved"><strong>{changes.counts.resolved}</strong><span>关闭 / Resolved</span></div>
            </div>
            {changes.counts.total === 0 ? (
              <div className="no-changes">
                <Icon name="check-circle" size={18} />
                与上次报告相比，风险清单没有变化。 / No changes since the last report.
              </div>
            ) : (
              <div className="change-columns">
                <ChangeList title="新增风险" titleEn="New" items={changes.new} kind="new" />
                <ChangeList title="状态或内容更新" titleEn="Updated" items={changes.updated} kind="updated" />
                <ChangeList title="本期关闭" titleEn="Resolved" items={changes.resolved} kind="resolved" />
              </div>
            )}
          </>
        ) : (
          <div className="baseline-note">
            <span className="baseline-icon"><Icon name="archive" size={18} /></span>
            <div>
              <strong>本次建立首个风险跟踪基线</strong>
              <p>报告归档后，下一次生成会自动标记新增、更新与已关闭风险。 / This is the initial tracking baseline.</p>
            </div>
          </div>
        )}
      </section>

      {report.highlights.length > 0 && (
        <section className="report-section">
          <div className="report-section-heading">
            <span className="report-section-index">03</span>
            <h2>重点关注 <span>Focus Risks</span></h2>
          </div>
          <div className="report-focus-grid">
            {report.highlights.map((risk, index) => (
              <div className="report-focus-card" key={risk.id}>
                <div className="report-focus-top">
                  <span className="report-focus-rank">{String(index + 1).padStart(2, "0")}</span>
                  <PriorityBadge priority={risk.priority} />
                  <span className="report-focus-score">影响 {risk.impact}/5</span>
                </div>
                <strong>{risk.title_zh}</strong>
                <p>{risk.title_en}</p>
                <span className="report-focus-owner">{risk.owner || "待指定"} · {risk.status_zh}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="report-section report-register-section">
        <div className="report-section-heading">
          <span className="report-section-index">{report.highlights.length > 0 ? "04" : "03"}</span>
          <h2>风险清单 <span>Risk Register</span></h2>
          <span className="report-section-baseline">{report.risks.length} ITEMS</span>
        </div>
        <div className="report-table-wrap">
          <table className="report-table">
            <thead>
              <tr>
                <th className="report-th-id">编号 / ID</th>
                <th>风险 / Risk</th>
                <th className="report-th-impact">影响 / Impact</th>
                <th className="report-th-priority">优先级 / Priority</th>
                <th className="report-th-status">状态 / Status</th>
                <th>处理建议 / Response</th>
                <th className="report-th-owner">负责人 / Owner</th>
                <th className="report-th-date">更新 / Updated</th>
              </tr>
            </thead>
            <tbody>
              {report.risks.map((risk) => (
                <tr key={risk.id} className={cn(risk.high_impact && "report-row-high", risk.status === "closed" && "report-row-closed")}>
                  <td className="report-td-code">
                    {risk.risk_code}
                    {risk.high_impact && <span className="report-high-mark">高影响</span>}
                  </td>
                  <td>
                    <div className="report-risk-cell">
                      <strong>{risk.title_zh}</strong>
                      <span className="report-risk-en">{risk.title_en || "—"}</span>
                      <span className={cn("report-category", `category-${risk.category}`)}>{risk.category_zh} / {risk.category_en}</span>
                    </div>
                  </td>
                  <td>
                    <div className="report-impact-cell">
                      <strong className={risk.impact >= 4 ? "high" : ""}>{risk.impact_zh} {risk.impact}/5</strong>
                      <span>{risk.impact_en}</span>
                      <em>可能性 {risk.likelihood}/5</em>
                    </div>
                  </td>
                  <td><div className="report-priority-cell"><PriorityBadge priority={risk.priority} /><span>{risk.score}</span></div></td>
                  <td><StatusPill status={risk.status} showEnglish /><span className="report-status-en">{risk.status_en}</span></td>
                  <td>
                    <div className="report-response">
                      <p>{risk.mitigation_zh || "待补充 / To be confirmed"}</p>
                      {risk.mitigation_en && <p className="report-response-en">{risk.mitigation_en}</p>}
                    </div>
                  </td>
                  <td className="report-owner-cell">{risk.owner || "—"}</td>
                  <td className="report-date-cell">{risk.updated_at_display}</td>
                </tr>
              ))}
              {!report.risks.length && (
                <tr><td colSpan={8} className="report-empty-row">当前筛选范围内没有风险。</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="report-table-footnote">
          <span className="report-legend-mark" /> 红色底色代表影响程度 ≥ 4 且未关闭的高影响风险。按影响与评分排序。
        </p>
      </section>

      <footer className="report-doc-footer">
        <div>
          <span className="report-footer-brand">RISKLENS</span>
          <p>{report.definitions.score}</p>
          <p>优先级 / Priority：{report.definitions.priority}</p>
        </div>
        <div className="report-footer-sign">
          <span>生成工具 / Generated by</span>
          <strong>RiskLens · Claude-assisted PMO</strong>
          <span>Claude 建议为草稿，发布前请由项目负责人确认。</span>
        </div>
      </footer>
    </article>
  );
}