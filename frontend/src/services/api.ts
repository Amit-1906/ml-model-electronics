import axios from "axios";
import type { UserProfile } from "../types";

const BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const api = axios.create({ baseURL: BASE, timeout: 30000 });

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem("pv-token");
  if (!raw || raw === "undefined" || raw === "null") return null;
  return raw;
}

export function getStoredUser(): UserProfile | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem("pv-user");
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserProfile;
  } catch {
    return null;
  }
}

function notifyAuthChanged() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("pv-auth-changed"));
  }
}

api.interceptors.request.use((cfg) => {
  const token = getStoredToken();
  if (token) {
    if (cfg.headers && typeof cfg.headers.set === "function") {
      cfg.headers.set("Authorization", `Bearer ${token}`);
    } else {
      cfg.headers = cfg.headers || {};
      (cfg.headers as Record<string, string>).Authorization = `Bearer ${token}`;
    }
  }
  return cfg;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    const reqUrl = String(err?.config?.url || "");
    const isAuthAttempt = reqUrl.includes("/auth/login") || reqUrl.includes("/auth/register");
    if (err?.response?.status === 401 && !isAuthAttempt && getStoredToken()) {
      localStorage.removeItem("pv-token");
      localStorage.removeItem("pv-user");
      notifyAuthChanged();
    }
    return Promise.reject(err);
  }
);

export function extractApiError(e: unknown, fallback = "Request failed."): string {
  const resp = (e as { response?: { status?: number; data?: { detail?: unknown } } }).response;
  const detail = resp?.data?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    return (
      detail
        .map((d: { msg?: string }) => d?.msg || "")
        .filter(Boolean)
        .join("; ") || "Invalid request parameters."
    );
  }
  const status = resp?.status;
  if (status === 401) return "Authentication required. Sign in with your engineer credentials.";
  if (status === 403) return "You do not have permission for this action.";
  if (status === 404) return "Requested resource was not found.";
  if (status === 409) return "Resource already exists.";
  if (status === 413) return "File exceeds maximum upload size limit.";
  if (status === 503) return "Service unavailable (check model registry or backend readiness).";
  if (status && status >= 500) return `Server error (${status}).`;
  if (!resp) return "Cannot reach backend API server.";
  return fallback;
}

export async function login(username: string, password: string) {
  const form = new URLSearchParams();
  form.append("username", username);
  form.append("password", password);
  const r = await api.post("/auth/login", form, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  const token = r.data?.access_token;
  if (!token) {
    throw new Error("Server did not return an access token.");
  }
  localStorage.setItem("pv-token", token);
  try {
    const me = await api.get("/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    });
    localStorage.setItem("pv-user", JSON.stringify(me.data));
  } catch (e) {
    localStorage.removeItem("pv-token");
    localStorage.removeItem("pv-user");
    notifyAuthChanged();
    throw e;
  }
  notifyAuthChanged();
  return r.data;
}

export function logout() {
  localStorage.removeItem("pv-token");
  localStorage.removeItem("pv-user");
  notifyAuthChanged();
}

export async function register(username: string, email: string, password: string) {
  return api.post("/auth/register", { username, email, password, role: "engineer" });
}

export const endpoints = {
  me: () => api.get("/auth/me"),
  devices: () => api.get("/devices"),
  registerDevice: (d: { device_id: string; site_id: string; firmware_version?: string }) =>
    api.post("/devices/register", d),
  telemetryLatest: (device_id: string) => api.get("/telemetry/latest", { params: { device_id } }),
  telemetryHistory: (device_id: string, minutes = 60, limit = 1000) =>
    api.get("/telemetry/history", { params: { device_id, minutes, limit } }),
  ingestTelemetry: (t: Record<string, unknown>) => api.post("/telemetry/ingest", t),
  analyze: (payload: {
    device_id?: string;
    site_id?: string;
    window: Record<string, unknown>[];
    model_name?: string;
    model_version?: string;
  }) => api.post("/predictions/analyze", payload),
  predictionHistory: (limit = 100) => api.get("/predictions/history", { params: { limit } }),
  signalAnalysisTelemetry: (payload: Record<string, unknown>) =>
    api.post("/predictions/signal-analysis", payload),
  faults: (limit = 100) => api.get("/faults", { params: { limit } }),
  acknowledgeFault: (id: number) => api.post(`/faults/${id}/acknowledge`),
  resolveFault: (id: number, resolution_notes: string) =>
    api.post(`/faults/${id}/resolve`, { resolution_notes }),
  analytics: () => api.get("/analytics/overview"),
  models: () => api.get("/models"),
  modelPerformance: () => api.get("/models/performance"),
  modelDetails: (model_name: string, version?: string) =>
    api.get(`/models/${encodeURIComponent(model_name)}/details`, { params: version ? { version } : {} }),
  datasets: () => api.get("/datasets"),
  datasetDetail: (dataset_id: string) => api.get(`/datasets/${encodeURIComponent(dataset_id)}`),
  previewDataset: (dataset_id: string, limit = 50, offset = 0) =>
    api.get(`/datasets/${encodeURIComponent(dataset_id)}/preview`, { params: { limit, offset } }),
  downloadDatasetUrl: (dataset_id: string) =>
    `${BASE}/datasets/${encodeURIComponent(dataset_id)}/download`,
  uploadDataset: (file: File, dataset_id: string, onProgress?: (pct: number) => void) => {
    const fd = new FormData();
    fd.append("file", file);
    const token = getStoredToken();
    const headers: Record<string, string> = {};
    if (token) headers.Authorization = `Bearer ${token}`;
    // Do NOT set Content-Type manually so browser appends the multipart boundary
    return api.post(`/datasets/upload?dataset_id=${encodeURIComponent(dataset_id)}`, fd, {
      headers,
      onUploadProgress: (ev) => {
        if (onProgress && ev.total) onProgress(Math.round((ev.loaded / ev.total) * 100));
      },
    });
  },
  updateDatasetMapping: (dataset_id: string, mapping: Record<string, string | null>) =>
    api.post(`/datasets/${encodeURIComponent(dataset_id)}/mapping`, { mapping }),
  preprocessDataset: (dataset_id: string, payload: Record<string, unknown>) =>
    api.post(`/datasets/${encodeURIComponent(dataset_id)}/preprocess`, payload),
  signalAnalysisDataset: (dataset_id: string, payload: Record<string, unknown>) =>
    api.post(`/datasets/${encodeURIComponent(dataset_id)}/signal-analysis`, payload),
  analyzeDataset: (dataset_id: string, payload: Record<string, unknown>) =>
    api.post(`/datasets/${encodeURIComponent(dataset_id)}/analyze`, payload),
  deleteDataset: (dataset_id: string) =>
    api.delete(`/datasets/${encodeURIComponent(dataset_id)}`),
  startTraining: (p: Record<string, unknown>) => api.post("/training/start", p),
  trainingStatus: (run_id: string) => api.get("/training/status", { params: { run_id } }),
  trainingRuns: () => api.get("/training/runs"),
  health: () => api.get("/system/health"),
};
