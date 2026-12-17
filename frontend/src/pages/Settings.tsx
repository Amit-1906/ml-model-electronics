import { useEffect, useState } from "react";
import { RefreshCw, ShieldCheck } from "lucide-react";
import PageHeader from "../components/PageHeader";
import { endpoints } from "../services/api";
import type { SystemHealth } from "../types";

export default function Settings() {
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => {
    setBusy(true);
    endpoints
      .health()
      .then((r) => setHealth(r.data))
      .catch(() => setHealth(null))
      .finally(() => setBusy(false));
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div>
      <PageHeader
        title="System Settings"
        subtitle="Runtime environment diagnostics, storage persistence, MQTT status, and ML configuration"
        actions={
          <button onClick={load} disabled={busy} className="btn-ghost text-xs">
            <RefreshCw size={14} className={busy ? "animate-spin" : ""} /> Check Health
          </button>
        }
      />

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card-pad space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-charcoal-900">
            <ShieldCheck size={16} className="text-forest-700" />
            Live Backend Diagnostics
          </div>
          {health ? (
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg bg-ivory-100 p-3">
                <dt className="text-charcoal-400">API Status</dt>
                <dd className="mt-1 font-semibold text-charcoal-900">{health.status}</dd>
              </div>
              <div className="rounded-lg bg-ivory-100 p-3">
                <dt className="text-charcoal-400">Database Engine</dt>
                <dd className="mt-1 font-mono font-semibold text-charcoal-900">{health.database}</dd>
              </div>
              <div className="rounded-lg bg-ivory-100 p-3">
                <dt className="text-charcoal-400">Persistence Mode</dt>
                <dd className="mt-1 font-semibold">
                  {health.database_persistent ? (
                    <span className="text-emerald-700">Persistent PostgreSQL</span>
                  ) : (
                    <span className="text-amber-700">SQLite Ephemeral Fallback</span>
                  )}
                </dd>
              </div>
              <div className="rounded-lg bg-ivory-100 p-3">
                <dt className="text-charcoal-400">Model Registry</dt>
                <dd className="mt-1 font-mono font-semibold text-charcoal-900">{health.model_registry}</dd>
              </div>
              <div className="rounded-lg bg-ivory-100 p-3">
                <dt className="text-charcoal-400">MQTT Broker</dt>
                <dd className="mt-1 font-mono text-charcoal-900">{health.mqtt}</dd>
              </div>
              <div className="rounded-lg bg-ivory-100 p-3">
                <dt className="text-charcoal-400">Max CSV Upload</dt>
                <dd className="mt-1 font-mono text-charcoal-900">{health.max_upload_mb ?? 25} MB</dd>
              </div>
            </dl>
          ) : (
            <div className="text-xs text-red-600">Unable to reach backend /api/v1/system/health.</div>
          )}
        </div>

        <div className="card-pad space-y-3">
          <h3 className="text-sm font-semibold text-charcoal-900">Architecture & Safety Notice</h3>
          <ul className="space-y-2 text-xs text-charcoal-600">
            <li>
              <strong>API Base URL:</strong>{" "}
              <code className="rounded bg-ivory-100 px-1.5 py-0.5 font-mono">
                {import.meta.env.VITE_API_BASE_URL || "/api/v1"}
              </code>
            </li>
            <li>
              <strong>Feature Pipeline:</strong> 123 standardized time, frequency (FFT), wavelet (db4), and irradiance-normalized electrical features.
            </li>
            <li>
              <strong>Safety Boundary:</strong> Alerts and fault classifications are strictly advisory and never automatically actuate relays or shut down PV equipment.
            </li>
            <li>
              <strong>Production Persistence:</strong> Set <code className="font-mono">DATABASE_URL</code> on the backend host to external PostgreSQL (Neon, Supabase, or Railway).
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
}
