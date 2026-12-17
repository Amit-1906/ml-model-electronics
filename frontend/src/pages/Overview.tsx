import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Cpu,
  Database,
  RefreshCw,
  Sun,
  UploadCloud,
  Zap,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import PageHeader from "../components/PageHeader";
import StatCard from "../components/StatCard";
import { EmptyState, Skeleton } from "../components/ui/EmptyState";
import { CHART_AXIS, CHART_COLORS, CHART_GRID, TOOLTIP_STYLE } from "../components/charts/ChartTooltip";
import { endpoints, extractApiError } from "../services/api";
import type {
  AnalyticsOverview,
  DatasetInfo,
  FaultEvent,
  ModelPerf,
  PredictionHistoryItem,
  Telemetry,
} from "../types";

export default function Overview() {
  const [ov, setOv] = useState<AnalyticsOverview | null>(null);
  const [telemetry, setTelemetry] = useState<Telemetry[]>([]);
  const [datasets, setDatasets] = useState<DatasetInfo[]>([]);
  const [predictions, setPredictions] = useState<PredictionHistoryItem[]>([]);
  const [faults, setFaults] = useState<FaultEvent[]>([]);
  const [modelPerf, setModelPerf] = useState<ModelPerf[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAll = async () => {
    setLoading(true);
    setError("");
    try {
      const [ovRes, dsRes, predRes, faultRes, perfRes] = await Promise.all([
        endpoints.analytics(),
        endpoints.datasets(),
        endpoints.predictionHistory(50),
        endpoints.faults(20),
        endpoints.modelPerformance(),
      ]);
      setOv(ovRes.data);
      setDatasets(dsRes.data);
      setPredictions(predRes.data);
      setFaults(faultRes.data);
      setModelPerf(perfRes.data);

      try {
        const devRes = await endpoints.devices();
        const firstDev = devRes.data?.[0]?.device_id || "esp32-001";
        const telRes = await endpoints.telemetryHistory(firstDev, 1440, 200);
        setTelemetry(telRes.data || []);
      } catch {
        setTelemetry([]);
      }
    } catch (e) {
      setError(extractApiError(e, "Failed to load dashboard overview."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const telemetryChart = telemetry.map((t, idx) => ({
    idx,
    time: new Date(t.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    voltage: t.voltage,
    current: t.current,
    power: t.power,
    irradiance: t.irradiance,
  }));

  const faultDist = Object.entries(
    predictions.reduce<Record<string, number>>((acc, p) => {
      acc[p.predicted_name] = (acc[p.predicted_name] || 0) + 1;
      return acc;
    }, {})
  ).map(([name, count]) => ({ name, count }));

  return (
    <div>
      <PageHeader
        title="Platform Overview"
        subtitle="Real-time photovoltaic electrical telemetry, dataset pipeline, and ML diagnostic health"
        badge={
          ov && (
            <span className={ov.system_status === "operational" ? "badge-good" : "badge-info"}>
              {ov.system_status === "operational" ? "Live Telemetry Active" : "Awaiting Live Stream"}
            </span>
          )
        }
        actions={
          <>
            <button onClick={loadAll} className="btn-ghost" disabled={loading}>
              <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
            </button>
            <Link to="/upload" className="btn">
              <UploadCloud size={15} /> Upload CSV
            </Link>
          </>
        }
      />

      {error && (
        <div className="mb-5 flex items-center justify-between rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <span>{error}</span>
          <button onClick={loadAll} className="btn-ghost !py-1 text-xs">
            Retry
          </button>
        </div>
      )}

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="Current Array Power"
          value={ov?.current_power != null ? ov.current_power.toFixed(1) : "—"}
          unit="W"
          accent="text-forest-700"
          icon={Zap}
          loading={loading}
          sub={ov?.current_power != null ? "Latest backend reading" : "No live readings ingested"}
        />
        <StatCard
          label="DC Voltage / Current"
          value={
            ov?.current_voltage != null
              ? `${ov.current_voltage.toFixed(1)}V / ${(ov.current_current ?? 0).toFixed(2)}A`
              : "—"
          }
          accent="text-teal-700"
          icon={Activity}
          loading={loading}
          sub={
            ov?.current_irradiance != null
              ? `Irradiance ${ov.current_irradiance.toFixed(0)} W/m²`
              : "Awaiting electrical stream"
          }
        />
        <StatCard
          label="Active Fault Events"
          value={ov?.active_fault_events ?? 0}
          accent={ov && ov.active_fault_events > 0 ? "text-amber-600" : "text-emerald-700"}
          icon={AlertTriangle}
          loading={loading}
          sub={`${predictions.length} total predictions logged`}
        />
        <StatCard
          label="Datasets & Trained Models"
          value={`${datasets.length} / ${ov?.trained_models ?? modelPerf.length}`}
          accent="text-slateb-600"
          icon={Database}
          loading={loading}
          sub={`${ov?.connected_devices ?? 0} online ESP32 nodes`}
        />
      </div>

      {/* Telemetry & Fault Distribution Charts */}
      <div className="mt-6 grid gap-5 lg:grid-cols-3">
        <div className="card-pad lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-charcoal-900">
                Electrical Power & Irradiance Time Series
              </h3>
              <p className="text-xs text-charcoal-500">
                Rendered strictly from recorded backend sensor telemetry
              </p>
            </div>
            <Link to="/hardware" className="text-xs font-medium text-forest-700 hover:underline">
              Open Hardware Monitor →
            </Link>
          </div>
          {loading ? (
            <Skeleton className="h-56 w-full" />
          ) : telemetryChart.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={telemetryChart}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                <XAxis dataKey="time" stroke={CHART_AXIS} fontSize={11} />
                <YAxis stroke={CHART_AXIS} fontSize={11} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Line type="monotone" dataKey="power" name="Power (W)" stroke={CHART_COLORS.forest} strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="irradiance" name="Irradiance (W/m²)" stroke={CHART_COLORS.teal} strokeWidth={1.8} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <EmptyState
              icon={Cpu}
              title="No live device telemetry recorded yet"
              description="Connect an ESP32 node or upload a PV CSV dataset to inspect electrical waveforms and run fault diagnostics."
              action={
                <>
                  <Link to="/upload" className="btn text-xs">
                    Upload CSV Dataset
                  </Link>
                  <Link to="/hardware" className="btn-ghost text-xs">
                    Configure ESP32 Device
                  </Link>
                </>
              }
            />
          )}
        </div>

        <div className="card-pad">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-charcoal-900">Predicted Fault Distribution</h3>
              <p className="text-xs text-charcoal-500">From persisted model inference runs</p>
            </div>
          </div>
          {loading ? (
            <Skeleton className="h-56 w-full" />
          ) : faultDist.length > 0 ? (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={faultDist} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                <XAxis type="number" stroke={CHART_AXIS} fontSize={11} allowDecimals={false} />
                <YAxis type="category" dataKey="name" stroke={CHART_AXIS} fontSize={10} width={115} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                  {faultDist.map((entry, idx) => (
                    <Cell
                      key={entry.name}
                      fill={
                        entry.name === "NORMAL"
                          ? CHART_COLORS.emerald
                          : entry.name === "UNKNOWN_ANOMALY"
                          ? CHART_COLORS.violet
                          : idx % 2 === 0
                          ? CHART_COLORS.amber
                          : CHART_COLORS.crimson
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <EmptyState
              icon={BarChart3}
              title="No predictions logged yet"
              description="Train or load a validated model and run Fault Detection on a dataset or telemetry window."
              action={
                <Link to="/faults" className="btn-ghost text-xs">
                  Go to Fault Detection
                </Link>
              }
            />
          )}
        </div>
      </div>

      {/* Bottom Row: Registered Datasets & Model Benchmarks */}
      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        <div className="card-pad">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-charcoal-900">Recent Uploaded Datasets</h3>
            <Link to="/datasets" className="text-xs font-medium text-forest-700 hover:underline">
              Manage all →
            </Link>
          </div>
          {loading ? (
            <Skeleton className="h-32 w-full" />
          ) : datasets.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-ivory-300 text-[11px] uppercase text-charcoal-400">
                  <tr>
                    <th className="py-2">Dataset</th>
                    <th>Rows</th>
                    <th>Quality</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {datasets.slice(0, 5).map((d) => {
                    const q = d.quality_report?.quality_status || (d.quality_report?.schema_match ? "good" : "warn");
                    return (
                      <tr key={d.dataset_id} className="border-b border-ivory-200 last:border-0">
                        <td className="py-2.5 font-medium text-charcoal-900">{d.name}</td>
                        <td className="font-mono tabular-nums">{d.n_records.toLocaleString()}</td>
                        <td>
                          <span className={q === "good" ? "badge-good" : q === "bad" ? "badge-crit" : "badge-warn"}>
                            {q}
                          </span>
                        </td>
                        <td className="text-charcoal-500">{d.quality_report?.processing_status || "stored"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="text-xs text-charcoal-500">No CSV datasets uploaded yet.</div>
          )}
        </div>

        <div className="card-pad">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-charcoal-900">Validated Model Registry</h3>
            <Link to="/evaluation" className="text-xs font-medium text-forest-700 hover:underline">
              Model Evaluation →
            </Link>
          </div>
          {loading ? (
            <Skeleton className="h-32 w-full" />
          ) : modelPerf.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-ivory-300 text-[11px] uppercase text-charcoal-400">
                  <tr>
                    <th className="py-2">Model</th>
                    <th>Accuracy</th>
                    <th>Macro F1</th>
                    <th>Latency</th>
                  </tr>
                </thead>
                <tbody>
                  {modelPerf.slice(0, 5).map((m) => (
                    <tr key={`${m.model_name}-${m.version}`} className="border-b border-ivory-200 last:border-0">
                      <td className="py-2.5 font-medium text-charcoal-900">
                        {m.model_name} <span className="font-mono text-[10px] text-charcoal-400">{m.version}</span>
                      </td>
                      <td className="font-mono tabular-nums">{(m.accuracy * 100).toFixed(1)}%</td>
                      <td className="font-mono tabular-nums text-emerald-700">{(m.f1_macro * 100).toFixed(1)}%</td>
                      <td className="font-mono tabular-nums">{m.inference_latency_ms.toFixed(2)} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="flex items-center justify-between rounded-lg border border-ivory-300 bg-ivory-50 p-3 text-xs text-charcoal-500">
              <span>No validated model artifacts found in registry.</span>
              <Link to="/models" className="font-semibold text-forest-700 hover:underline">
                Train Models →
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Recent Fault Alerts */}
      {faults.length > 0 && (
        <div className="card-pad mt-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-charcoal-900">Recent Fault Alerts (Informational Only)</h3>
            <Link to="/faults" className="text-xs font-medium text-forest-700 hover:underline">
              Inspect Faults →
            </Link>
          </div>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {faults.slice(0, 3).map((f) => (
              <div key={f.id} className="rounded-lg border border-ivory-300 bg-ivory-50 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-charcoal-900">{f.fault_name}</span>
                  <span className={f.resolved ? "badge-good" : "badge-warn"}>
                    {f.resolved ? "resolved" : f.acknowledged ? "acknowledged" : "open"}
                  </span>
                </div>
                <div className="mt-1 text-charcoal-500">
                  {f.device_id} · {new Date(f.timestamp).toLocaleString()}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
