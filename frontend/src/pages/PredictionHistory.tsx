import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { History, RefreshCw } from "lucide-react";
import PageHeader from "../components/PageHeader";
import { EmptyState, Skeleton } from "../components/ui/EmptyState";
import { endpoints, extractApiError } from "../services/api";
import type { PredictionHistoryItem } from "../types";

export default function PredictionHistory() {
  const [rows, setRows] = useState<PredictionHistoryItem[]>([]);
  const [filterClass, setFilterClass] = useState("all");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const load = async () => {
    setLoading(true);
    setErr("");
    try {
      const r = await endpoints.predictionHistory(200);
      setRows(r.data || []);
    } catch (e) {
      setErr(extractApiError(e, "Failed to load prediction history."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const classes = Array.from(new Set(rows.map((r) => r.predicted_name)));
  const visible = filterClass === "all" ? rows : rows.filter((r) => r.predicted_name === filterClass);

  return (
    <div>
      <PageHeader
        title="Prediction History"
        subtitle="Audit trail of every persisted fault classification and confidence score"
        actions={
          <>
            <select
              value={filterClass}
              onChange={(e) => setFilterClass(e.target.value)}
              className="input w-auto text-xs"
            >
              <option value="all">All Classes ({rows.length})</option>
              {classes.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <button onClick={load} className="btn-ghost text-xs" disabled={loading}>
              <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
            </button>
          </>
        }
      />

      {err && <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">{err}</div>}

      <div className="card-pad">
        {loading ? (
          <Skeleton className="h-48 w-full" />
        ) : visible.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-ivory-300 text-[11px] uppercase text-charcoal-400">
                <tr>
                  <th className="py-2">Timestamp</th>
                  <th>Model</th>
                  <th>Predicted Class</th>
                  <th>Confidence</th>
                  <th>Source</th>
                  <th>Latency</th>
                  <th>State</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((r) => (
                  <tr key={r.id} className="border-b border-ivory-200 last:border-0">
                    <td className="py-2.5 text-charcoal-500">
                      {new Date(r.timestamp).toLocaleString()}
                    </td>
                    <td className="font-mono text-charcoal-700">
                      {r.model_name}@{r.model_version}
                    </td>
                    <td className="font-semibold text-charcoal-900">{r.predicted_name}</td>
                    <td className="font-mono">{(r.confidence * 100).toFixed(1)}%</td>
                    <td>
                      <span className="badge-info">{r.source || "—"}</span>
                    </td>
                    <td className="font-mono text-charcoal-500">
                      {r.inference_latency_ms != null ? `${r.inference_latency_ms.toFixed(2)} ms` : "—"}
                    </td>
                    <td>
                      <span className={r.is_unknown ? "badge-warn" : r.predicted_class === 0 ? "badge-good" : "badge-crit"}>
                        {r.is_unknown ? "UNKNOWN" : r.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={History}
            title="No predictions logged yet"
            description="Run Fault Detection on an uploaded CSV dataset or live telemetry window to record predictions."
            action={
              <Link to="/faults" className="btn text-xs">
                Run Fault Detection
              </Link>
            }
          />
        )}
      </div>
    </div>
  );
}
