import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Lock,
  Play,
  ShieldAlert,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import PageHeader from "../components/PageHeader";
import { EmptyState } from "../components/ui/EmptyState";
import { useToast } from "../components/ui/Toast";
import { useAuth } from "../context/AuthContext";
import { CHART_AXIS, CHART_COLORS, CHART_GRID, TOOLTIP_STYLE } from "../components/charts/ChartTooltip";
import { endpoints, extractApiError } from "../services/api";
import type {
  DatasetAnalyzeResult,
  DatasetInfo,
  Device,
  FaultEvent,
  ModelInfo,
  Prediction,
  Telemetry,
} from "../types";

export default function FaultDetection() {
  const [searchParams] = useSearchParams();
  const initialDs = searchParams.get("dataset") || "";

  const [datasets, setDatasets] = useState<DatasetInfo[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [faults, setFaults] = useState<FaultEvent[]>([]);

  const [mode, setMode] = useState<"dataset" | "telemetry">(initialDs ? "dataset" : "dataset");
  const [datasetId, setDatasetId] = useState(initialDs);
  const [deviceId, setDeviceId] = useState("esp32-001");
  const [selectedModel, setSelectedModel] = useState("");

  const [pred, setPred] = useState<Prediction | null>(null);
  const [dsResult, setDsResult] = useState<DatasetAnalyzeResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const toast = useToast();
  const { isAuthenticated: token } = useAuth();

  const loadMeta = async () => {
    try {
      const [dsRes, devRes, modRes, faultRes] = await Promise.all([
        endpoints.datasets(),
        endpoints.devices(),
        endpoints.models(),
        endpoints.faults(),
      ]);
      setDatasets(dsRes.data || []);
      setDevices(devRes.data || []);
      setModels(modRes.data || []);
      setFaults(faultRes.data || []);
      if (!datasetId && dsRes.data?.length) setDatasetId(dsRes.data[0].dataset_id);
      if (devRes.data?.length) setDeviceId(devRes.data[0].device_id);
      if (modRes.data?.length && !selectedModel) {
        setSelectedModel(`${modRes.data[0].model_name}::${modRes.data[0].version}`);
      }
    } catch {
      // ignore initial errors
    }
  };

  useEffect(() => {
    loadMeta();
  }, []);

  const runInference = async () => {
    setBusy(true);
    setErr("");
    try {
      const [model_name, model_version] = selectedModel ? selectedModel.split("::") : [undefined, undefined];
      if (mode === "dataset") {
        if (!datasetId) {
          setErr("Select an uploaded CSV dataset first.");
          setBusy(false);
          return;
        }
        const r = await endpoints.analyzeDataset(datasetId, {
          model_name,
          model_version,
          window_samples: 60,
          step_samples: 30,
          max_windows: 25,
        });
        setDsResult(r.data);
        setPred(r.data.latest_window);
        toast.success(
          "Dataset inference complete",
          `${r.data.n_windows_analyzed} windows evaluated with ${r.data.model_name}`
        );
      } else {
        const hist = await endpoints.telemetryHistory(deviceId, 1440, 120);
        const win: Telemetry[] = hist.data.length ? hist.data.slice(-60) : [];
        if (win.length < 10) {
          setErr("At least 10 live telemetry samples are required. Ingest more measurements or analyze an uploaded CSV.");
          setBusy(false);
          return;
        }
        const res = await endpoints.analyze({
          device_id: deviceId,
          site_id: win[0].site_id,
          model_name,
          model_version,
          window: win.map((t) => ({
            timestamp: t.timestamp,
            device_id: t.device_id,
            site_id: t.site_id,
            voltage: t.voltage,
            current: t.current,
            power: t.power,
            temperature: t.temperature,
            irradiance: t.irradiance,
            source: t.source,
          })),
        });
        setDsResult(null);
        setPred(res.data);
        toast.success("Prediction logged", `${res.data.predicted_name} (${(res.data.confidence * 100).toFixed(1)}%)`);
      }
      const f = await endpoints.faults();
      setFaults(f.data);
    } catch (e) {
      const msg = extractApiError(e, "Inference failed.");
      setErr(msg);
      toast.error("Inference failed", msg);
    } finally {
      setBusy(false);
    }
  };

  const ackFault = async (id: number) => {
    try {
      await endpoints.acknowledgeFault(id);
      toast.success("Fault acknowledged");
      const f = await endpoints.faults();
      setFaults(f.data);
    } catch (e) {
      toast.error("Action failed", extractApiError(e));
    }
  };

  const resolveFault = async (id: number) => {
    try {
      await endpoints.resolveFault(id, "Inspected and cleared by engineer");
      toast.success("Fault marked resolved");
      const f = await endpoints.faults();
      setFaults(f.data);
    } catch (e) {
      toast.error("Action failed", extractApiError(e));
    }
  };

  const probData = pred
    ? Object.entries(pred.probabilities)
        .map(([name, value]) => ({ name, value: +value.toFixed(4) }))
        .sort((a, b) => b.value - a.value)
    : [];

  const contribData = pred?.feature_contributions
    ? Object.entries(pred.feature_contributions).map(([feature, impact]) => ({
        feature,
        impact: +Math.abs(impact).toFixed(4),
      }))
    : [];

  return (
    <div>
      <PageHeader
        title="Fault Detection & Classification"
        subtitle="Execute trained ML models on uploaded PV CSV datasets or live device telemetry windows"
      />

      {!token && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <Lock size={15} className="text-amber-700" />
            <span>Sign in to run inference and persist prediction/fault records.</span>
          </div>
          <Link to="/login" className="btn !py-1.5 text-xs">Sign In</Link>
        </div>
      )}

      {/* Inference Launcher */}
      <div className="card-pad mb-5">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="label">Input Source</label>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as "dataset" | "telemetry")}
              className="input text-xs"
            >
              <option value="dataset">Uploaded CSV Dataset</option>
              <option value="telemetry">Live Device Telemetry</option>
            </select>
          </div>

          <div>
            <label className="label">{mode === "dataset" ? "Dataset" : "Device ID"}</label>
            {mode === "dataset" ? (
              <select
                value={datasetId}
                onChange={(e) => setDatasetId(e.target.value)}
                className="input text-xs"
              >
                {datasets.length ? (
                  datasets.map((d) => (
                    <option key={d.dataset_id} value={d.dataset_id}>
                      {d.name} ({d.n_records} rows)
                    </option>
                  ))
                ) : (
                  <option value="">No uploaded datasets</option>
                )}
              </select>
            ) : (
              <input
                value={deviceId}
                onChange={(e) => setDeviceId(e.target.value)}
                className="input font-mono text-xs"
                list="fault-devices"
              />
            )}
            <datalist id="fault-devices">
              {devices.map((d) => (
                <option key={d.device_id} value={d.device_id} />
              ))}
            </datalist>
          </div>

          <div>
            <label className="label">Trained Model</label>
            <select
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="input text-xs"
            >
              {models.length ? (
                models.map((m) => (
                  <option key={`${m.model_name}-${m.version}`} value={`${m.model_name}::${m.version}`}>
                    {m.model_name} ({m.version})
                  </option>
                ))
              ) : (
                <option value="">No trained models in registry</option>
              )}
            </select>
          </div>

          <div className="flex items-end">
            <button
              onClick={runInference}
              disabled={busy || !models.length}
              className="btn w-full justify-center"
            >
              <Play size={14} /> {busy ? "Running Inference…" : "Run Fault Detection"}
            </button>
          </div>
        </div>
        {err && <div className="mt-3 text-xs text-red-600">{err}</div>}
        {!models.length && (
          <div className="mt-3 flex items-center justify-between rounded-lg border border-ivory-300 bg-ivory-50 p-3 text-xs text-charcoal-600">
            <span>No validated model artifacts exist in the registry yet. Train a model first.</span>
            <Link to="/models" className="font-semibold text-forest-700 hover:underline">
              Go to Model Training →
            </Link>
          </div>
        )}
      </div>

      {/* Prediction Result Grid */}
      {pred ? (
        <div className="mb-6 grid gap-5 lg:grid-cols-3">
          <div className="card-pad space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wider text-charcoal-400">
                  Predicted Fault State
                </div>
                <div
                  className={`mt-1 text-xl font-bold ${
                    pred.is_unknown
                      ? "text-purple-700"
                      : pred.predicted_class === 0
                      ? "text-emerald-700"
                      : "text-amber-700"
                  }`}
                >
                  {pred.predicted_name}
                </div>
              </div>
              <span
                className={
                  pred.severity === "critical"
                    ? "badge-crit"
                    : pred.severity === "normal"
                    ? "badge-good"
                    : "badge-warn"
                }
              >
                {pred.severity || "evaluated"}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg bg-ivory-100 p-2.5">
                <div className="text-charcoal-400">Confidence</div>
                <div className="font-mono text-base font-bold text-charcoal-900">
                  {(pred.confidence * 100).toFixed(1)}%
                </div>
              </div>
              <div className="rounded-lg bg-ivory-100 p-2.5">
                <div className="text-charcoal-400">Latency</div>
                <div className="font-mono text-base font-bold text-charcoal-900">
                  {pred.inference_latency_ms.toFixed(2)} ms
                </div>
              </div>
            </div>

            <div className="text-xs text-charcoal-600">{pred.notes}</div>

            {pred.electrical_summary && Object.keys(pred.electrical_summary).length > 0 && (
              <div>
                <div className="mb-1.5 text-[11px] font-semibold uppercase text-charcoal-400">
                  Window Electrical Measurements
                </div>
                <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
                  {pred.electrical_summary.mean_voltage != null && (
                    <div className="rounded bg-ivory-100 px-2.5 py-1.5">
                      V: <strong>{pred.electrical_summary.mean_voltage} V</strong>
                    </div>
                  )}
                  {pred.electrical_summary.mean_current != null && (
                    <div className="rounded bg-ivory-100 px-2.5 py-1.5">
                      I: <strong>{pred.electrical_summary.mean_current} A</strong>
                    </div>
                  )}
                  {pred.electrical_summary.mean_power != null && (
                    <div className="rounded bg-ivory-100 px-2.5 py-1.5">
                      P: <strong>{pred.electrical_summary.mean_power} W</strong>
                    </div>
                  )}
                  {pred.electrical_summary.mean_irradiance != null && (
                    <div className="rounded bg-ivory-100 px-2.5 py-1.5">
                      G: <strong>{pred.electrical_summary.mean_irradiance} W/m²</strong>
                    </div>
                  )}
                </div>
              </div>
            )}

            {pred.anomaly_indicators && pred.anomaly_indicators.length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <div className="mb-1 flex items-center gap-1.5 font-semibold">
                  <ShieldAlert size={14} /> Anomaly Indicators
                </div>
                <ul className="list-disc space-y-1 pl-4">
                  {pred.anomaly_indicators.map((ind, idx) => (
                    <li key={idx}>{ind}</li>
                  ))}
                </ul>
              </div>
            )}

            {pred.recommended_actions && pred.recommended_actions.length > 0 && (
              <div className="rounded-lg border border-forest-100 bg-forest-50 p-3 text-xs text-forest-800">
                <div className="mb-1 font-semibold">Suggested Inspection Actions (Advisory Only)</div>
                <ul className="list-disc space-y-1 pl-4">
                  {pred.recommended_actions.map((act, idx) => (
                    <li key={idx}>{act}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <div className="card-pad space-y-5 lg:col-span-2">
            <div>
              <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                Class Probability Distribution
              </h3>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={probData} layout="vertical" margin={{ left: 95 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                  <XAxis type="number" domain={[0, 1]} stroke={CHART_AXIS} fontSize={11} />
                  <YAxis type="category" dataKey="name" stroke={CHART_AXIS} fontSize={10} width={130} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                    {probData.map((entry) => (
                      <Cell
                        key={entry.name}
                        fill={
                          entry.name === "NORMAL"
                            ? CHART_COLORS.emerald
                            : entry.name === "UNKNOWN_ANOMALY"
                            ? CHART_COLORS.violet
                            : CHART_COLORS.forest
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            {contribData.length > 0 && (
              <div>
                <h3 className="mb-2 text-sm font-semibold text-charcoal-900">
                  Top Statistical Feature Drivers (Relevance, Not Causation)
                </h3>
                <ResponsiveContainer width="100%" height={180}>
                  <BarChart data={contribData} layout="vertical" margin={{ left: 110 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                    <XAxis type="number" stroke={CHART_AXIS} fontSize={11} />
                    <YAxis type="category" dataKey="feature" stroke={CHART_AXIS} fontSize={10} width={145} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="impact" fill={CHART_COLORS.teal} radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}

            {dsResult && (
              <div>
                <h4 className="mb-2 text-xs font-semibold uppercase text-charcoal-500">
                  Dataset Window Summary ({dsResult.n_windows_analyzed} windows)
                </h4>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(dsResult.fault_distribution).map(([k, v]) => (
                    <span key={k} className="badge-info font-mono">
                      {k}: {v}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="card-pad mb-6">
          <EmptyState
            icon={AlertTriangle}
            title="No active fault prediction"
            description="Choose an uploaded CSV dataset or live telemetry device and click Run Fault Detection to evaluate electrical windows with your validated ML model."
          />
        </div>
      )}

      {/* Fault Event Log */}
      <div className="card-pad">
        <h3 className="mb-3 text-sm font-semibold text-charcoal-900">Recorded Fault Events</h3>
        {faults.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-ivory-300 text-[11px] uppercase text-charcoal-400">
                <tr>
                  <th className="py-2">Timestamp</th>
                  <th>Device / Site</th>
                  <th>Fault Class</th>
                  <th>Confidence</th>
                  <th>Status</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {faults.map((f) => (
                  <tr key={f.id} className="border-b border-ivory-200 last:border-0">
                    <td className="py-2.5 text-charcoal-500">
                      {new Date(f.timestamp).toLocaleString()}
                    </td>
                    <td className="font-mono text-charcoal-700">
                      {f.device_id} · {f.site_id}
                    </td>
                    <td className="font-semibold text-charcoal-900">{f.fault_name}</td>
                    <td className="font-mono">
                      {f.confidence != null ? `${(f.confidence * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td>
                      <span className={f.resolved ? "badge-good" : f.acknowledged ? "badge-info" : "badge-warn"}>
                        {f.resolved ? "resolved" : f.acknowledged ? "acknowledged" : "open"}
                      </span>
                    </td>
                    <td className="text-right">
                      {!f.resolved && (
                        <div className="inline-flex gap-1.5">
                          {!f.acknowledged && (
                            <button onClick={() => ackFault(f.id)} className="btn-ghost !px-2 !py-1 text-[11px]">
                              Acknowledge
                            </button>
                          )}
                          <button onClick={() => resolveFault(f.id)} className="btn-ghost !px-2 !py-1 text-[11px] text-emerald-700">
                            <CheckCircle2 size={12} /> Resolve
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-xs text-charcoal-400">No fault events recorded yet.</div>
        )}
      </div>
    </div>
  );
}
