import type { LabelPair, Priority, RiskCategory, RiskStatus } from "./types";

export function cn(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(" ");
}

export function formatDate(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 10);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function formatDateTime(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 16);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${year}-${month}-${day} ${hours}:${minutes}`;
}

export function relativeTime(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return formatDate(value);
  const seconds = Math.round((Date.now() - date.getTime()) / 1000);
  if (seconds < 60) return "刚刚";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} 分钟前`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} 小时前`;
  if (seconds < 86400 * 7) return `${Math.floor(seconds / 86400)} 天前`;
  return formatDate(value);
}

export const STATUS_LABELS: Record<RiskStatus, LabelPair> = {
  open: { zh: "开放", en: "Open" },
  in_progress: { zh: "处理中", en: "In Progress" },
  closed: { zh: "已关闭", en: "Closed" },
};

export const CATEGORY_LABELS: Record<RiskCategory, LabelPair> = {
  schedule: { zh: "进度", en: "Schedule" },
  cost: { zh: "成本", en: "Cost" },
  quality: { zh: "质量", en: "Quality" },
  resource: { zh: "资源", en: "Resource" },
  technical: { zh: "技术", en: "Technical" },
  external: { zh: "外部 / 供应商", en: "External / Vendor" },
  compliance: { zh: "合规", en: "Compliance" },
  scope: { zh: "范围", en: "Scope" },
  other: { zh: "其他", en: "Other" },
};

export const STATUS_OPTIONS: Array<{ value: RiskStatus; label: string }> = [
  { value: "open", label: "开放" },
  { value: "in_progress", label: "处理中" },
  { value: "closed", label: "已关闭" },
];

export const CATEGORY_OPTIONS = Object.entries(CATEGORY_LABELS).map(([value, label]) => ({
  value: value as RiskCategory,
  label: label.zh,
  en: label.en,
}));

export const PRIORITY_OPTIONS: Priority[] = ["P1", "P2", "P3", "P4"];

export const IMPACT_WORDS = ["", "极低", "低", "中", "高", "极高"];
export const LIKELIHOOD_WORDS = ["", "极低", "低", "中", "高", "极高"];

export function priorityClass(priority: Priority): string {
  return `priority-${priority.toLowerCase()}`;
}

export function statusClass(status: RiskStatus): string {
  return `status-${status.replace("_", "-")}`;
}

export function computePriority(score: number): Priority {
  if (score >= 16) return "P1";
  if (score >= 10) return "P2";
  if (score >= 5) return "P3";
  return "P4";
}

export function ownerInitials(owner?: string): string {
  const value = (owner || "").trim();
  if (!value) return "—";
  const firstSegment = value.split(/[\/·]/)[0].trim();
  if (/^[A-Za-z]/.test(firstSegment)) {
    const words = firstSegment.split(/\s+/);
    return words.length > 1 ? `${words[0][0]}${words[1][0]}`.toUpperCase() : firstSegment.slice(0, 2).toUpperCase();
  }
  return firstSegment.slice(0, 2);
}

export function shortModelName(model?: string | null): string {
  if (!model) return "本地规则";
  return model.replace(/^claude-/, "").replace(/-\d{8}$/, "");
}

export function countLabel(count: number, zh: string, en: string): string {
  return `${count} ${zh} / ${en}`;
}

export function truncate(value: string, length: number): string {
  return value.length > length ? `${value.slice(0, length)}…` : value;
}

export function formatPercent(value: number, total: number): string {
  if (!total) return "0%";
  return `${Math.round((value / total) * 100)}%`;
}