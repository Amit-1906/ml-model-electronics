import axios from "axios";

const BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const api = axios.create({ baseURL: BASE });

// Attach JWT from localStorage if present
api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem("pv-token");
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

// On 401 (stale/invalid token) clear the token but do NOT redirect. Public
// pages remain accessible (read APIs are public) and protected write-action
// errors surface inline in the page. Admins/operators can re-sign-in at /login.
api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err?.response?.status === 401 && localStorage.getItem("pv-token")) {
      localStorage.removeItem("pv-token");
    }
    return Promise.reject(err);
  }
);

export async function login(username: string, password: string) {
  const form = new URLSearchParams();
  form.append("username", username);
  form.append("password", password);
  const r = await api.post("/auth/login", form, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  localStorage.setItem("pv-token", r.data.access_token);
  return r.data;
}

export async function register(username: string, email: string, password: string) {
  return api.post("/auth/register", { username, email, password, role: "engineer" });
}

export const endpoints = {
  devices: () => api.get("/devices"),
  registerDevice: (d: { device_id: string; site_id: string }) => api.post("/devices/register", d),
  telemetryLatest: (device_id: string) => api.get(`/telemetry/latest`, { params: { device_id } }),
  telemetryHistory: (device_id: string, minutes = 60) =>
    api.get(`/telemetry/history`, { params: { device_id, minutes } }),
  ingestTelemetry: (t: Record<string, unknown>) => api.post("/telemetry/ingest", t),
  analyze: (window: Record<string, unknown>[]) =>
    api.post("/predictions/analyze", { window }),
  predictionHistory: () => api.get("/predictions/history"),
  faults: () => api.get("/faults"),
  acknowledgeFault: (id: number) => api.post(`/faults/${id}/acknowledge`),
  analytics: () => api.get("/analytics/overview"),
  models: () => api.get("/models"),
  modelPerformance: () => api.get("/models/performance"),
  datasets: () => api.get("/datasets"),
  uploadDataset: (file: File, dataset_id: string, onProgress?: (pct: number) => void) => {
    const fd = new FormData();
    fd.append("file", file);
    // Do NOT set Content-Type manually — the browser must set
    // multipart/form-data; boundary=... itself, otherwise the backend cannot
    // parse the multipart body and the upload fails.
    return api.post(`/datasets/upload?dataset_id=${dataset_id}`, fd, {
      onUploadProgress: (ev) => {
        if (onProgress && ev.total) onProgress(Math.round((ev.loaded / ev.total) * 100));
      },
    });
  },
  startTraining: (p: Record<string, unknown>) => api.post("/training/start", p),
  trainingStatus: (run_id: string) => api.get("/training/status", { params: { run_id } }),
  health: () => api.get("/system/health"),
};
