import axios from "axios";

const BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const api = axios.create({ baseURL: BASE });

// Attach JWT from localStorage if present
api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem("pv-token");
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

// On 401 (token missing/invalid/expired) clear the stale token and send the
// user back to /login — but never while already on the login page, so a wrong
// password during sign-in just shows an inline error instead of redirecting.
api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err?.response?.status === 401) {
      const onLoginPage = typeof window !== "undefined" && window.location.pathname.startsWith("/login");
      if (!onLoginPage) {
        localStorage.removeItem("pv-token");
        window.location.href = "/login";
      }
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
  uploadDataset: (file: File, dataset_id: string) => {
    const fd = new FormData();
    fd.append("file", file);
    return api.post(`/datasets/upload?dataset_id=${dataset_id}`, fd, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
  startTraining: (p: Record<string, unknown>) => api.post("/training/start", p),
  trainingStatus: (run_id: string) => api.get("/training/status", { params: { run_id } }),
  health: () => api.get("/system/health"),
};
