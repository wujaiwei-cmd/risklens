import type {
  ActivityResponse,
  AiAnalysis,
  ExportFormat,
  HistoryItem,
  ImportResult,
  ReportHistoryResponse,
  ReportPreview,
  Risk,
  RiskListResponse,
  RiskPayload,
  SimilarMatch,
  SystemStatus,
  WorkspaceSettings,
} from "./types";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function parseError(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail)) {
      return data.detail
        .map((item: { msg?: string; loc?: unknown[] }) => item.msg || JSON.stringify(item))
        .join("；");
    }
    return JSON.stringify(data);
  } catch {
    return `请求失败 (HTTP ${response.status})`;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...options,
      headers: {
        Accept: "application/json",
        ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
        ...(options.headers || {}),
      },
    });
  } catch (error) {
    throw new ApiError("无法连接本地服务，请确认后端已启动。", 0);
  }
  if (!response.ok) {
    throw new ApiError(await parseError(response), response.status);
  }
  return (await response.json()) as T;
}

export const api = {
  getRisks: () => request<RiskListResponse>("/api/risks"),
  getSystemStatus: () => request<SystemStatus>("/api/system/status"),
  getSettings: () => request<WorkspaceSettings>("/api/settings"),
  saveSettings: (payload: Partial<WorkspaceSettings>) =>
    request<WorkspaceSettings>("/api/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  createRisk: (payload: RiskPayload) =>
    request<Risk>("/api/risks", { method: "POST", body: JSON.stringify(payload) }),
  updateRisk: (id: number, payload: Partial<RiskPayload>) =>
    request<Risk>(`/api/risks/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  updateRiskStatus: (id: number, status: Risk["status"]) =>
    request<Risk>(`/api/risks/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  getRiskHistory: (id: number) =>
    request<{ items: HistoryItem[] }>(`/api/risks/${id}/history`),
  findSimilar: (title: string, titleEn = "", excludeId?: number) => {
    const params = new URLSearchParams({ title, title_en: titleEn });
    if (excludeId) params.set("exclude_id", String(excludeId));
    return request<{ match: SimilarMatch | null }>(`/api/risks/similar?${params.toString()}`);
  },
  analyzeRisk: (payload: Record<string, unknown>) =>
    request<AiAnalysis>("/api/ai/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  previewReport: (includeClosed: boolean) =>
    request<ReportPreview>(`/api/reports/preview?include_closed=${includeClosed}`),
  getReportHistory: () => request<ReportHistoryResponse>("/api/reports/history"),
  getActivity: (limit = 120, beforeId?: number | null) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (beforeId) params.set("before_id", String(beforeId));
    return request<ActivityResponse>(`/api/activity?${params.toString()}`);
  },
  importRisks: async (file: File, mode: "merge" | "skip", autoAnalyze: boolean) => {
    const form = new FormData();
    form.append("file", file);
    form.append("mode", mode);
    form.append("auto_analyze", String(autoAnalyze));
    return request<ImportResult>("/api/risks/import", { method: "POST", body: form });
  },
  exportReport: async (format: ExportFormat, includeClosed: boolean) => {
    let response: Response;
    try {
      response = await fetch(`/api/reports/export?format=${format}&include_closed=${includeClosed}`, {
        method: "POST",
      });
    } catch {
      throw new ApiError("导出请求失败，请确认后端正在运行。");
    }
    if (!response.ok) {
      throw new ApiError(await parseError(response), response.status);
    }
    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition") || "";
    const filenameMatch = disposition.match(/filename="?([^";]+)"?/i);
    return {
      blob,
      filename: filenameMatch?.[1] || `RiskLens_Report.${format === "all" ? "zip" : format}`,
      reportCode: response.headers.get("X-Report-Code") || "",
    };
  },
};

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 3000);
}

export async function copyText(text: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  document.execCommand("copy");
  textarea.remove();
}