import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Cpu, Lock, Play, RefreshCw } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import PageHeader from "../components/PageHeader";
import { useToast } from "../components/ui/Toast";
import { useAuth } from "../context/AuthContext";
import { CHART_AXIS, CHART_COLORS, CHART_GRID, TOOLTIP_STYLE } from "../components/charts/ChartTooltip";
import { endpoints, extractApiError } from "../services/api";
import type { DatasetInfo, ModelInfo, TrainingStatus } from "../types";

const ALL_MODELS = [
  "random_forest",
  "xgboost",
  "svm",
  "gradient_boosting",
  "isolation_forest",
  "autoencoder",
  "cnn1d",
  "lstm",
  "cnn_lstm",
];

export default function ModelLab() {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [uploadedDatasets, setUploadedDatasets] = useState<DatasetInfo[]>([]);
  const [runs, setRuns] = useState<TrainingStatus[]>([]);
  const [sel, setSel] = useState<string[]>(["random_forest", "xgboost", "gradient_boosting"]);
  const [dataset, setDataset] = useState("synthetic-pv-dev");
  const [windowSamples, setWindowSamples] = useState(60);
  const [stepSamples, setStepSamples] = useState(30);
  const [samplingPeriod, setSamplingPeriod] = useState(60);
  const [status, setStatus] = useState<TrainingStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const toast = useToast();
  const { isAuthenticated: token } = useAuth();

  const load = async () => {
    try {
      const [mRes, dRes, rRes] = await Promise.all([
        endpoints.models(),
        endpoints.datasets(),
        endpoints.trainingRuns(),
      ]);
      setModels(mRes.data || []);
      setUploadedDatasets(dRes.data || []);
      setRuns(rRes.data || []);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    load();
  }, []);

  const toggle = (m: string) =>
    setSel((s) => (s.includes(m) ? s.filter((x) => x !== m) : [...s, m]));

  const poll = (runId: string) => {
    const id = setInterval(async () => {
      try {
        const r = await endpoints.trainingStatus(runId);
        setStatus(r.data);
        if (r.data.status === "completed" || r.data.status === "failed") {
          clearInterval(id);
          setBusy(false);
          load();
          if (r.data.status === "completed") toast.success("Training completed", runId);
          else toast.error("Training failed", r.data.error || runId);
        }
      } catch {
        clearInterval(id);
        setBusy(false);
      }
    }, 2000);
  };

  const start = async () => {
    setBusy(true);
    setErr("");
    try {
      const r = await endpoints.startTraining({
        dataset_id: dataset,
        models: sel,
        window_samples: windowSamples,
        step_samples: stepSamples,
        sampling_period_s: samplingPeriod,
      });
      setStatus(r.data);
      toast.info("Training job submitted", r.data.run_id);
      if (r.data.status === "completed" || r.data.status === "failed") {
        setBusy(false);
        load();
      } else {
        poll(r.data.run_id);
      }
    } catch (e) {
      const msg = extractApiError(e, "Failed to start training.");
      setErr(msg);
      setBusy(false);
    }
  };

  // Extract deep-learning loss history if any registered model has training_history
  const deepHistModel = models.find(
    (m) => m.validation_performance && (m.validation_performance as Record<string, unknown>).training_history
  );
  const lossCurve = (() => {
    const hist = (deepHistModel?.validation_performance as Record<string, Record<string, number[]>> | null)?.training_history;
    if (!hist?.loss) return [];
    return hist.loss.map((l, idx) => ({
      epoch: idx + 1,
      loss: +l.toFixed(4),
      val_loss: hist.val_loss?.[idx] != null ? +hist.val_loss[idx].toFixed(4) : undefined,
    }));
  })();

  return (
    <div>
      <PageHeader
        title="Model Training"
        subtitle="Leakage-safe training across traditional ML, anomaly detection, and deep-learning architectures"
        actions={
          <button onClick={load} className="btn-ghost text-xs">
            <RefreshCw size={14} /> Refresh Registry
          </button>
        }
      />

      {!token && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <Lock size={15} className="text-amber-700" />
            <span>Sign in to launch model training runs.</span>
          </div>
          <Link to="/login" className="btn !py-1.5 text-xs">Sign In</Link>
        </div>
      )}

      <div className="card-pad mb-6">
        <h3 className="mb-4 text-sm font-semibold text-charcoal-900">Configure Training Run</h3>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="label">Training Dataset</label>
            <select
              value={dataset}
              onChange={(e) => setDataset(e.target.value)}
              className="input text-xs"
            >
              <option value="synthetic-pv-dev">synthetic-pv-dev (labelled dev generator)</option>
              {uploadedDatasets.map((d) => (
                <option key={d.dataset_id} value={d.dataset_id}>
                  Uploaded: {d.name} ({d.n_records} rows)
                </option>
              ))}
              <option value="gpvs-faults">gpvs-faults (requires local file)</option>
              <option value="fhc-twin-plant">fhc-twin-plant (requires local file)</option>
              <option value="tecnalia-pv-failure">tecnalia-pv-failure (requires local file)</option>
              <option value="nrel-pvdaq">nrel-pvdaq (requires local file)</option>
            </select>
          </div>
          <div>
            <label className="label">Window Samples</label>
            <input
              type="number"
              min={10}
              value={windowSamples}
              onChange={(e) => setWindowSamples(Number(e.target.value))}
              className="input font-mono text-xs"
            />
          </div>
          <div>
            <label className="label">Step Samples</label>
            <input
              type="number"
              min={5}
              value={stepSamples}
              onChange={(e) => setStepSamples(Number(e.target.value))}
              className="input font-mono text-xs"
            />
          </div>
          <div>
            <label className="label">Sampling Period (s)</label>
            <input
              type="number"
              min={1}
              value={samplingPeriod}
              onChange={(e) => setSamplingPeriod(Number(e.target.value))}
              className="input font-mono text-xs"
            />
          </div>
        </div>

        <div className="mt-4">
          <label className="label">Select Model Architectures</label>
          <div className="flex flex-wrap gap-2">
            {ALL_MODELS.map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => toggle(m)}
                className={`rounded-lg border px-3 py-1.5 font-mono text-xs transition ${
                  sel.includes(m)
                    ? "border-forest-600 bg-forest-50 font-semibold text-forest-800"
                    : "border-ivory-300 bg-white text-charcoal-500 hover:bg-ivory-100"
                }`}
              >
                {m}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button onClick={start} disabled={busy || !sel.length} className="btn">
            <Play size={14} /> {busy ? "Training in Progress…" : "Start Training Run"}
          </button>
          {err && <span className="text-xs text-red-600">{err}</span>}
        </div>

        {status && (
          <div className="mt-4 rounded-xl border border-ivory-300 bg-ivory-50 p-3.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-mono font-semibold text-charcoal-900">Run {status.run_id}</span>
              <span
                className={
                  status.status === "completed"
                    ? "badge-good"
                    : status.status === "failed"
                    ? "badge-crit"
                    : "badge-info"
                }
              >
                {status.status}
              </span>
            </div>
            {status.error && <div className="mt-2 text-red-600">{status.error}</div>}
            {status.report && (
              <div className="mt-2 text-charcoal-600">
                Dataset: <strong>{String(status.report.dataset)}</strong> · Windows:{" "}
                <strong className="font-mono">{String(status.report.n_windows)}</strong> · Models evaluated:{" "}
                <strong className="font-mono">{(status.report.reports as unknown[] | undefined)?.length ?? 0}</strong>
              </div>
            )}
          </div>
        )}
      </div>

      {lossCurve.length > 0 && (
        <div className="card-pad mb-6">
          <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
            Training vs. Validation Loss ({deepHistModel?.model_name})
          </h3>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={lossCurve}>
              <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
              <XAxis dataKey="epoch" stroke={CHART_AXIS} fontSize={11} />
              <YAxis stroke={CHART_AXIS} fontSize={11} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Legend />
              <Line type="monotone" dataKey="loss" name="Train Loss" stroke={CHART_COLORS.forest} strokeWidth={2} />
              <Line type="monotone" dataKey="val_loss" name="Val Loss" stroke={CHART_COLORS.teal} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card-pad">
          <h3 className="mb-3 text-sm font-semibold text-charcoal-900">Registered Model Artifacts</h3>
          {models.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-ivory-300 text-[11px] uppercase text-charcoal-400">
                  <tr>
                    <th className="py-2">Model</th>
                    <th>Version</th>
                    <th>Kind</th>
                    <th>Dataset</th>
                    <th>F1-Macro</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map((m, i) => (
                    <tr key={i} className="border-b border-ivory-200 last:border-0">
                      <td className="py-2.5 font-semibold text-charcoal-900">{m.model_name}</td>
                      <td className="font-mono text-charcoal-500">{m.version}</td>
                      <td>{m.kind}</td>
                      <td className="font-mono">{m.training_dataset}</td>
                      <td className="font-mono text-emerald-700">
                        {typeof m.validation_performance?.f1_macro === "number"
                          ? `${(m.validation_performance.f1_macro * 100).toFixed(1)}%`
                          : "—"}
                      </td>
                      <td>
                        <span className="badge-good">{m.status}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="flex items-center gap-2 text-xs text-charcoal-500">
              <Cpu size={15} /> No trained artifacts in registry yet. Start a training run above.
            </div>
          )}
        </div>

        <div className="card-pad">
          <h3 className="mb-3 text-sm font-semibold text-charcoal-900">Recent Training Runs</h3>
          {runs.length ? (
            <div className="space-y-2">
              {runs.slice(0, 8).map((r) => (
                <div key={r.run_id} className="flex items-center justify-between rounded-lg border border-ivory-200 bg-ivory-50 px-3 py-2 text-xs">
                  <div>
                    <div className="font-mono font-semibold text-charcoal-900">{r.run_id}</div>
                    <div className="text-[11px] text-charcoal-500">{(r.models || []).join(", ")}</div>
                  </div>
                  <span
                    className={
                      r.status === "completed"
                        ? "badge-good"
                        : r.status === "failed"
                        ? "badge-crit"
                        : "badge-info"
                    }
                  >
                    {r.status}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-xs text-charcoal-400">No training runs logged in database yet.</div>
          )}
        </div>
      </div>
    </div>
  );
}
