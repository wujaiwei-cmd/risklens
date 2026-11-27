import { useEffect, type ReactNode } from "react";
import type { Priority, RiskStatus } from "../types";
import { STATUS_LABELS, cn, ownerInitials, priorityClass, statusClass } from "../utils";
import { Icon } from "./Icons";

export function Spinner({ size = 18, className = "" }: { size?: number; className?: string }) {
  return <span className={cn("spinner", className)} style={{ width: size, height: size }} aria-label="加载中" />;
}

export function StatusPill({
  status,
  compact = false,
  showEnglish = false,
}: {
  status: RiskStatus;
  compact?: boolean;
  showEnglish?: boolean;
}) {
  const label = STATUS_LABELS[status];
  return (
    <span className={cn("status-pill", statusClass(status), compact && "status-pill-compact")}>
      <span className="status-dot" />
      <span>{label.zh}</span>
      {showEnglish && <span className="status-pill-en">{label.en}</span>}
    </span>
  );
}

export function PriorityBadge({ priority, large = false }: { priority: Priority; large?: boolean }) {
  return (
    <span className={cn("priority-badge", priorityClass(priority), large && "priority-badge-large")}>
      {priority}
    </span>
  );
}

export function ImpactMeter({ value }: { value: number }) {
  return (
    <span className={cn("impact-meter", value >= 4 && "impact-meter-high")} title={`影响程度 ${value}/5`}>
      {[1, 2, 3, 4, 5].map((step) => (
        <span key={step} className={cn("impact-segment", step <= value && "filled")} />
      ))}
    </span>
  );
}

export function Avatar({ owner, size = "md" }: { owner?: string; size?: "sm" | "md" | "lg" }) {
  return (
    <span className={cn("avatar", `avatar-${size}`)} aria-hidden="true">
      {ownerInitials(owner)}
    </span>
  );
}

export function EmptyState({
  icon = "layers",
  title,
  description,
  action,
}: {
  icon?: "layers" | "search" | "report" | "history";
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <span className="empty-state-icon"><Icon name={icon} size={22} /></span>
      <p className="empty-state-title">{title}</p>
      {description && <p className="empty-state-description">{description}</p>}
      {action}
    </div>
  );
}

export type ToastKind = "success" | "error" | "info";

export interface ToastMessage {
  id: number;
  kind: ToastKind;
  message: string;
}

export function Toast({ toast, onClose }: { toast: ToastMessage; onClose: () => void }) {
  useEffect(() => {
    const timer = window.setTimeout(onClose, toast.kind === "error" ? 6500 : 4200);
    return () => window.clearTimeout(timer);
  }, [toast.id, toast.kind, onClose]);

  return (
    <div className={cn("toast", `toast-${toast.kind}`)} role="status">
      <span className="toast-icon">
        <Icon name={toast.kind === "success" ? "check" : toast.kind === "error" ? "alert" : "clock"} size={16} />
      </span>
      <span>{toast.message}</span>
      <button type="button" className="toast-close" onClick={onClose} aria-label="关闭提示">
        <Icon name="close" size={14} />
      </button>
    </div>
  );
}

export function useBodyLock(locked: boolean) {
  useEffect(() => {
    if (!locked) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [locked]);
}

export function useEscape(onEscape: () => void, enabled = true) {
  useEffect(() => {
    if (!enabled) return;
    const handler = (event: KeyboardEvent) => {
      if (event.key === "Escape") onEscape();
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onEscape, enabled]);
}

export function SectionLabel({ children, english }: { children: ReactNode; english?: string }) {
  return (
    <div className="section-label">
      <span>{children}</span>
      {english && <span className="section-label-en">{english}</span>}
    </div>
  );
}

export function ConfidenceBar({ value }: { value: number }) {
  const percent = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className="confidence">
      <div className="confidence-track"><span style={{ width: `${percent}%` }} /></div>
      <span>{percent}%</span>
    </div>
  );
}