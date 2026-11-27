import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api";
import type { AiAnalysis, Risk, RiskCategory, RiskPayload, RiskStatus, SimilarMatch } from "../types";
import {
  CATEGORY_LABELS,
  CATEGORY_OPTIONS,
  IMPACT_WORDS,
  STATUS_OPTIONS,
  cn,
  computePriority,
  priorityClass,
} from "../utils";
import { ConfidenceBar, PriorityBadge, Spinner } from "./Ui";
import { Icon } from "./Icons";
import type { ToastKind } from "./Ui";

export interface RiskEditorProps {
  risk: Risk | null;
  isNew: boolean;
  aiConfigured: boolean;
  onCancel: () => void;
  onSaved: (risk: Risk) => void;
  onToast: (message: string, kind?: ToastKind) => void;
}

interface FormState {
  title_zh: string;
  title_en: string;
  description_zh: string;
  description_en: string;
  category: RiskCategory;
  owner: string;
  status: RiskStatus;
  likelihood: number;
  impact: number;
  mitigation_zh: string;
  mitigation_en: string;
  due_date: string;
  tagsInput: string;
}

function formFromRisk(risk: Risk | null): FormState {
  return {
    title_zh: risk?.title_zh || "",
    title_en: risk?.title_en || "",
    description_zh: risk?.description_zh || "",
    description_en: risk?.description_en || "",
    category: risk?.category || "technical",
    owner: risk?.owner || "",
    status: risk?.status || "open",
    likelihood: risk?.likelihood || 3,
    impact: risk?.impact || 3,
    mitigation_zh: risk?.mitigation_zh || "",
    mitigation_en: risk?.mitigation_en || "",
    due_date: risk?.due_date || "",
    tagsInput: (risk?.tags || []).join(", "),
  };
}

function payloadFromForm(form: FormState): RiskPayload {
  return {
    title_zh: form.title_zh.trim(),
    title_en: form.title_en.trim(),
    description_zh: form.description_zh.trim(),
    description_en: form.description_en.trim(),
    category: form.category,
    owner: form.owner.trim(),
    status: form.status,
    likelihood: form.likelihood,
    impact: form.impact,
    mitigation_zh: form.mitigation_zh.trim(),
    mitigation_en: form.mitigation_en.trim(),
    due_date: form.due_date || null,
    tags: form.tagsInput.split(/[,，;；]/).map((item) => item.trim()).filter(Boolean).slice(0, 10),
  };
}

function ScorePanel({ impact, likelihood }: { impact: number; likelihood: number }) {
  const score = impact * likelihood;
  const priority = computePriority(score);
  return (
    <div className="score-panel">
      <div className="score-formula">
        <div><span>影响 Impact</span><strong>{impact}</strong></div>
        <span className="score-times">×</span>
        <div><span>可能性 Likelihood</span><strong>{likelihood}</strong></div>
        <span className="score-equals">=</span>
        <div className="score-result"><span>风险分 Score</span><strong>{score}</strong></div>
      </div>
      <div className={cn("score-priority", priorityClass(priority))}>
        <span>自动优先级</span><strong>{priority}</strong>
      </div>
    </div>
  );
}

function ScaleSelector({
  label,
  labelEn,
  value,
  onChange,
  tone = "green",
}: {
  label: string;
  labelEn: string;
  value: number;
  onChange: (value: number) => void;
  tone?: "green" | "amber";
}) {
  return (
    <div className="scale-field">
      <div className="scale-head">
        <span>{label} <em>{labelEn}</em></span>
        <span className={cn("scale-current", tone === "amber" && "amber")}>{value} · {IMPACT_WORDS[value]}</span>
      </div>
      <div className="scale-buttons" role="group" aria-label={label}>
        {[1, 2, 3, 4, 5].map((step) => (
          <button
            key={step}
            type="button"
            className={cn("scale-button", value === step && "active", tone === "amber" && "amber")}
            onClick={() => onChange(step)}
            aria-pressed={value === step}
          >
            <span className={cn("scale-bar", `scale-bar-${step}`)} />
            <span>{step}</span>
          </button>
        ))}
      </div>
      <div className="scale-captions"><span>极低 / Very low</span><span>极高 / Critical</span></div>
    </div>
  );
}

function AiDraft({ analysis, onApply, onDiscard }: { analysis: AiAnalysis; onApply: () => void; onDiscard: () => void }) {
  const isClaude = analysis.engine === "claude";
  return (
    <section className="ai-draft">
      <div className="ai-draft-head">
        <div className="ai-draft-title">
          <span className="ai-spark"><Icon name="sparkles" size={16} /></span>
          <div>
            <strong>{isClaude ? "Claude 分析草稿" : "本地规则草稿"}</strong>
            <span>{isClaude ? `模型 ${analysis.model || "Claude"}` : "未配置 Claude API，使用可解释的本地规则"}</span>
          </div>
        </div>
        <span className={cn("engine-badge", isClaude ? "engine-claude" : "engine-local")}>
          <span /> {isClaude ? "CLAUDE" : "LOCAL"}
        </span>
      </div>
      {analysis.fallback_reason && <p className="ai-fallback"><Icon name="alert" size={13} /> {analysis.fallback_reason}</p>}
      <div className="ai-draft-metrics">
        <div><span>建议分类 / Category</span><strong>{CATEGORY_LABELS[analysis.category]?.zh || analysis.category}</strong></div>
        <div><span>建议评估 / Impact × Likelihood</span><strong>{analysis.suggested_impact} × {analysis.suggested_likelihood} = {analysis.score}</strong></div>
        <div><span>建议优先级 / Priority</span><PriorityBadge priority={analysis.priority} /></div>
        <div><span>置信度 / Confidence</span><ConfidenceBar value={analysis.confidence} /></div>
      </div>
      <div className="ai-draft-copy">
        <div>
          <span className="draft-label">摘要 / Summary</span>
          <p>{analysis.summary_zh}</p>
          <p className="copy-en">{analysis.summary_en}</p>
        </div>
        <div>
          <span className="draft-label">处理建议 / Suggested response</span>
          <p>{analysis.suggestion_zh}</p>
          <p className="copy-en">{analysis.suggestion_en}</p>
        </div>
        <details className="ai-rationale">
          <summary>查看判断依据 / Rationale</summary>
          <p>{analysis.rationale_zh}</p>
          <p className="copy-en">{analysis.rationale_en}</p>
        </details>
      </div>
      <div className="ai-draft-actions">
        <span className="ai-draft-note">采用后仍可手动修改，保存时才会写入台账。</span>
        <button type="button" className="button button-quiet button-small" onClick={onDiscard}>忽略</button>
        <button type="button" className="button button-secondary button-small" onClick={onApply}>
          <Icon name="check" size={14} /> 采用评估与建议
        </button>
      </div>
    </section>
  );
}

export function RiskEditor({ risk, isNew, aiConfigured, onCancel, onSaved, onToast }: RiskEditorProps) {
  const [form, setForm] = useState<FormState>(() => formFromRisk(risk));
  const [saving, setSaving] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysis, setAnalysis] = useState<AiAnalysis | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [similar, setSimilar] = useState<SimilarMatch | null>(null);
  const titleRef = useRef<HTMLInputElement>(null);

  useEffect(() => { titleRef.current?.focus(); }, []);

  useEffect(() => {
    const title = form.title_zh.trim();
    if (title.length < 3) { setSimilar(null); return; }
    let active = true;
    const timer = window.setTimeout(async () => {
      try {
        const response = await api.findSimilar(title, form.title_en, risk?.id);
        if (active) setSimilar(response.match);
      } catch {
        if (active) setSimilar(null);
      }
    }, 600);
    return () => { active = false; window.clearTimeout(timer); };
  }, [form.title_zh, form.title_en, risk?.id]);

  const update = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    setForm((current) => ({ ...current, [key]: value }));
  };

  const handleSave = async () => {
    if (!form.title_zh.trim()) {
      setError("请填写中文风险标题。");
      titleRef.current?.focus();
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const payload = payloadFromForm(form);
      const saved = isNew ? await api.createRisk(payload) : await api.updateRisk(risk!.id, payload);
      onToast(isNew ? "风险已创建，并写入变更日志。" : "风险已更新，历史版本已保留。", "success");
      onSaved(saved);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "保存失败，请稍后重试。");
    } finally {
      setSaving(false);
    }
  };

  const handleAnalyze = async () => {
    if (!form.title_zh.trim()) {
      setError("先填写风险标题，Claude 才能开始研判。");
      titleRef.current?.focus();
      return;
    }
    setAnalyzing(true);
    setError(null);
    try {
      const result = await api.analyzeRisk({
        risk_id: risk?.id,
        title_zh: form.title_zh,
        title_en: form.title_en,
        description_zh: form.description_zh,
        description_en: form.description_en,
        category: form.category,
        owner: form.owner,
        status: form.status,
        likelihood: form.likelihood,
        impact: form.impact,
        mitigation_zh: form.mitigation_zh,
        mitigation_en: form.mitigation_en,
        due_date: form.due_date || null,
      });
      setAnalysis(result);
      if (result.engine === "local") onToast(result.fallback_reason || "已生成本地规则草稿。", "info");
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "AI 分析失败，请稍后重试。");
    } finally {
      setAnalyzing(false);
    }
  };

  const applyAnalysis = () => {
    if (!analysis) return;
    setForm((current) => ({
      ...current,
      category: analysis.category,
      impact: analysis.suggested_impact,
      likelihood: analysis.suggested_likelihood,
      mitigation_zh: analysis.suggestion_zh || current.mitigation_zh,
      mitigation_en: analysis.suggestion_en || current.mitigation_en,
      title_en: current.title_en || analysis.title_en,
      description_en: current.description_en || analysis.description_en,
    }));
    setAnalysis(null);
    onToast("已采用 AI 建议，保存后生效。", "success");
  };

  return (
    <div className="drawer-editor">
      <div className="drawer-body">
        <div className="editor-intro">
          <div>
            <span className="aside-eyebrow">{isNew ? "NEW RISK / 新建" : `EDIT ${risk?.risk_code}`}</span>
            <h2>{isNew ? "记录一条风险" : "编辑风险"}</h2>
            <p>结构化的信息会让后续研判、跟踪和报告更可靠。</p>
          </div>
          <span className="editor-revision">{isNew ? "DRAFT" : `v${risk?.revision} → v${(risk?.revision || 0) + 1}`}</span>
        </div>

        <section className="form-section">
          <div className="form-section-head">
            <span className="form-index">01</span>
            <div><h3>风险是什么</h3><p>WHAT · 清晰、具体、可验证</p></div>
          </div>
          <div className="form-grid">
            <label className="field field-full">
              <span className="field-label">中文标题 <em>必填</em></span>
              <input
                ref={titleRef}
                value={form.title_zh}
                onChange={(event) => update("title_zh", event.target.value)}
                placeholder="例如：核心接口联调延后，可能压缩 UAT 窗口"
                maxLength={160}
              />
            </label>
            {similar && (
              <div className="field-full similar-notice">
                <Icon name="link" size={14} />
                <span>
                  可能关联已有风险 <strong>{similar.risk_code}</strong> · {similar.title_zh}
                  <em>{Math.round(similar.confidence * 100)}% 相似</em>
                </span>
              </div>
            )}
            <label className="field field-full">
              <span className="field-label">英文标题 <em>用于双语报告</em></span>
              <input
                value={form.title_en}
                onChange={(event) => update("title_en", event.target.value)}
                placeholder="e.g. Core API integration delayed"
                maxLength={220}
              />
              <span className="field-hint">可以手动填写，也可以让 Claude 在分析时一并翻译。</span>
            </label>
            <label className="field">
              <span className="field-label">分类</span>
              <span className="select-wrap">
                <select value={form.category} onChange={(event) => update("category", event.target.value as RiskCategory)}>
                  {CATEGORY_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>{option.label} / {option.en}</option>
                  ))}
                </select>
                <Icon name="chevron-down" size={14} />
              </span>
            </label>
            <label className="field">
              <span className="field-label">负责人</span>
              <input value={form.owner} onChange={(event) => update("owner", event.target.value)} placeholder="姓名 / 团队" maxLength={100} />
            </label>
            <label className="field">
              <span className="field-label">目标关闭日期 <em>optional</em></span>
              <input type="date" value={form.due_date || ""} onChange={(event) => update("due_date", event.target.value)} />
            </label>
            <div className="field">
              <span className="field-label">跟踪状态</span>
              <div className="status-segmented">
                {STATUS_OPTIONS.map((option) => (
                  <button key={option.value} type="button" className={cn(form.status === option.value && "active")} onClick={() => update("status", option.value)}>
                    {option.label}
                  </button>
                ))}
              </div>
            </div>
            <label className="field field-full">
              <span className="field-label">标签 <em>用逗号分隔</em></span>
              <input value={form.tagsInput} onChange={(event) => update("tagsInput", event.target.value)} placeholder="接口, 关键路径, 上线" maxLength={200} />
            </label>
          </div>
        </section>

        <section className="form-section">
          <div className="form-section-head">
            <span className="form-index">02</span>
            <div><h3>发生了什么</h3><p>CONTEXT · 描述触发条件与潜在后果</p></div>
          </div>
          <div className="form-grid">
            <label className="field field-full">
              <span className="field-label">中文描述</span>
              <textarea rows={4} value={form.description_zh} onChange={(event) => update("description_zh", event.target.value)} placeholder="说明事实、触发条件、影响对象和时间窗口，避免只写结论。" maxLength={8000} />
            </label>
            <label className="field field-full">
              <span className="field-label">英文描述 <em>用于双语报告</em></span>
              <textarea rows={3} value={form.description_en} onChange={(event) => update("description_en", event.target.value)} placeholder="English description for reporting." maxLength={8000} />
            </label>
          </div>
        </section>

        <section className="form-section">
          <div className="form-section-head">
            <span className="form-index">03</span>
            <div><h3>有多重要，准备怎么做</h3><p>ASSESSMENT & RESPONSE · 影响 × 可能性</p></div>
          </div>
          <div className="ai-assist-bar">
            <div className="ai-assist-copy">
              <span className="ai-spark"><Icon name="sparkles" size={16} /></span>
              <div>
                <strong>让 Claude 先读一遍</strong>
                <span>{aiConfigured ? "语义归类、评估优先级，并起草中英双语处理建议。" : "尚未配置 API Key，将使用可解释的本地规则生成草稿。"}</span>
              </div>
            </div>
            <button type="button" className="button button-secondary button-small" onClick={handleAnalyze} disabled={analyzing}>
              {analyzing ? <><Spinner size={14} /> 分析中…</> : <><Icon name="sparkles" size={14} /> 分析并起草</>}
            </button>
          </div>
          {analysis && <AiDraft analysis={analysis} onApply={applyAnalysis} onDiscard={() => setAnalysis(null)} />}
          <div className="assessment-editor">
            <div className="scales">
              <ScaleSelector label="影响程度" labelEn="Impact" value={form.impact} onChange={(value) => update("impact", value)} tone="amber" />
              <ScaleSelector label="发生可能性" labelEn="Likelihood" value={form.likelihood} onChange={(value) => update("likelihood", value)} />
            </div>
            <ScorePanel impact={form.impact} likelihood={form.likelihood} />
          </div>
          <div className="form-grid treatment-grid">
            <label className="field field-full">
              <span className="field-label">处理建议 / 缓解动作</span>
              <textarea rows={4} value={form.mitigation_zh} onChange={(event) => update("mitigation_zh", event.target.value)} placeholder="写清负责人、下一步动作、检查节点和止损条件。" maxLength={5000} />
            </label>
            <label className="field field-full">
              <span className="field-label">English response <em>used in bilingual report</em></span>
              <textarea rows={3} value={form.mitigation_en} onChange={(event) => update("mitigation_en", event.target.value)} placeholder="Owner-aware mitigation in English." maxLength={5000} />
            </label>
          </div>
        </section>
        {error && <div className="form-error" role="alert"><Icon name="alert" size={16} /> {error}</div>}
      </div>
      <div className="drawer-footer">
        <span className="footer-note"><Icon name="history" size={14} /> 每次保存都会留下可追溯的变更记录</span>
        <div className="footer-actions">
          <button type="button" className="button button-quiet" onClick={onCancel} disabled={saving}>取消</button>
          <button type="button" className="button button-primary" onClick={handleSave} disabled={saving}>
            {saving ? <><Spinner size={15} /> 保存中…</> : <><Icon name="check" size={16} /> {isNew ? "创建风险" : "保存变更"}</>}
          </button>
        </div>
      </div>
    </div>
  );
}