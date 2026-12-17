import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Database, Play, SlidersHorizontal, UploadCloud } from "lucide-react";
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
import StatCard from "../components/StatCard";
import { EmptyState } from "../components/ui/EmptyState";
import { useToast } from "../components/ui/Toast";
import { CHART_AXIS, CHART_COLORS, CHART_GRID, TOOLTIP_STYLE } from "../components/charts/ChartTooltip";
import { endpoints, extractApiError } from "../services/api";
import type { DatasetInfo, PreprocessResult } from "../types";

export default function DataPreprocessing() {
  const [datasets, setDatasets] = useState<DatasetInfo[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [dropMissing, setDropMissing] = useState(true);
  const [syncPeriod, setSyncPeriod] = useState<string>("");
  const [iqrK, setIqrK] = useState(3.0);
  const [filterMethod, setFilterMethod] = useState("lowpass");
  const [cutoffHz, setCutoffHz] = useState(0.005);
  const [windowSamples, setWindowSamples] = useState(60);
  const [stepSamples, setStepSamples] = useState(30);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PreprocessResult | null>(null);
  const [err, setErr] = useState("");
  const toast = useToast();

  useEffect(() => {
    endpoints
      .datasets()
      .then((r) => {
        setDatasets(r.data);
        if (r.data.length) setDatasetId(r.data[0].dataset_id);
      })
      .catch(() => {});
  }, []);

  const run = async () => {
    if (!datasetId || busy) return;
    setBusy(true);
    setErr("");
    try {
      const r = await endpoints.preprocessDataset(datasetId, {
        drop_missing_critical: dropMissing,
        synchronize_period_s: syncPeriod ? Number(syncPeriod) : null,
        detect_outliers_iqr_k: iqrK,
        filter_method: filterMethod,
        cutoff_hz: cutoffHz,
        window_samples: windowSamples,
        step_samples: stepSamples,
      });
      setResult(r.data);
      toast.success("Preprocessing complete", `${r.data.rows_after} rows · ${r.data.n_windows} windows`);
    } catch (e) {
      const msg = extractApiError(e, "Preprocessing failed.");
      setErr(msg);
      toast.error("Preprocessing error", msg);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Data Preprocessing"
        subtitle="Timestamp synchronization, missing-value auditing, IQR outlier flagging, digital filtering, and leakage-safe window segmentation"
      />

      {!datasets.length ? (
        <EmptyState
          icon={Database}
          title="No uploaded CSV datasets available"
          description="Upload a PV electrical CSV dataset first to run real backend preprocessing, synchronization, and filtering."
          action={
            <Link to="/upload" className="btn text-xs">
              <UploadCloud size={14} /> Upload CSV Dataset
            </Link>
          }
        />
      ) : (
        <div className="grid gap-5 lg:grid-cols-4">
          {/* Configuration Sidebar */}
          <div className="card-pad space-y-4 lg:col-span-1">
            <div className="flex items-center gap-2 text-sm font-semibold text-charcoal-900">
              <SlidersHorizontal size={16} className="text-forest-700" />
              Pipeline Controls
            </div>

            <div>
              <label className="label">Target Dataset</label>
              <select
                value={datasetId}
                onChange={(e) => setDatasetId(e.target.value)}
                className="input text-xs"
              >
                {datasets.map((d) => (
                  <option key={d.dataset_id} value={d.dataset_id}>
                    {d.name} ({d.n_records} rows)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="label">Digital Filter</label>
              <select
                value={filterMethod}
                onChange={(e) => setFilterMethod(e.target.value)}
                className="input text-xs"
              >
                <option value="none">None (Raw Signals)</option>
                <option value="lowpass">Butterworth Low-Pass (Order 4)</option>
                <option value="median">Moving Median Denoising</option>
              </select>
            </div>

            {filterMethod === "lowpass" && (
              <div>
                <label className="label">Cutoff Frequency (Hz)</label>
                <input
                  type="number"
                  step="0.001"
                  value={cutoffHz}
                  onChange={(e) => setCutoffHz(Number(e.target.value))}
                  className="input font-mono text-xs"
                />
              </div>
            )}

            <div>
              <label className="label">Resample Period (s, optional)</label>
              <input
                type="number"
                placeholder="Preserve native cadence"
                value={syncPeriod}
                onChange={(e) => setSyncPeriod(e.target.value)}
                className="input font-mono text-xs"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="label">Window</label>
                <input
                  type="number"
                  min={8}
                  value={windowSamples}
                  onChange={(e) => setWindowSamples(Number(e.target.value))}
                  className="input font-mono text-xs"
                />
              </div>
              <div>
                <label className="label">Step</label>
                <input
                  type="number"
                  min={1}
                  value={stepSamples}
                  onChange={(e) => setStepSamples(Number(e.target.value))}
                  className="input font-mono text-xs"
                />
              </div>
            </div>

            <div>
              <label className="label">Outlier IQR Multiplier (k)</label>
              <input
                type="number"
                step="0.5"
                min={1.5}
                value={iqrK}
                onChange={(e) => setIqrK(Number(e.target.value))}
                className="input font-mono text-xs"
              />
            </div>

            <label className="flex items-center gap-2 text-xs text-charcoal-700">
              <input
                type="checkbox"
                checked={dropMissing}
                onChange={(e) => setDropMissing(e.target.checked)}
                className="rounded border-ivory-400 text-forest-700"
              />
              Drop rows missing voltage or current
            </label>

            <button onClick={run} disabled={busy || !datasetId} className="btn w-full justify-center">
              <Play size={14} /> {busy ? "Processing…" : "Run Preprocessing"}
            </button>

            {err && <div className="text-xs text-red-600">{err}</div>}
          </div>

          {/* Results */}
          <div className="space-y-5 lg:col-span-3">
            {result ? (
              <>
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                  <StatCard label="Rows Before / After" value={`${result.rows_before} → ${result.rows_after}`} sub={`${result.rows_dropped} rows dropped`} />
                  <StatCard label="Sampling Period" value={result.sampling_period_s} unit="s" accent="text-teal-700" />
                  <StatCard
                    label="Extracted Windows"
                    value={result.n_windows}
                    accent="text-forest-700"
                    sub={`Window=${result.effective_window_samples} samples`}
                  />
                  <StatCard
                    label="Outliers Flagged"
                    value={Object.values(result.outliers_flagged).reduce((a, b) => a + b, 0)}
                    accent="text-amber-600"
                    sub="Preserved for fault diagnostics"
                  />
                </div>

                {result.window_note && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800">
                    Windowing note: {result.window_note}
                  </div>
                )}

                <div className="card-pad">
                  <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                    Raw vs. Preprocessed Voltage (V)
                  </h3>
                  <ResponsiveContainer width="100%" height={240}>
                    <LineChart data={result.preview_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                      <XAxis dataKey="index" stroke={CHART_AXIS} fontSize={11} />
                      <YAxis stroke={CHART_AXIS} fontSize={11} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend />
                      <Line type="monotone" dataKey="raw_voltage" name="Raw Voltage (V)" stroke="#9CA3AF" strokeWidth={1.3} dot={false} />
                      <Line type="monotone" dataKey="proc_voltage" name="Processed Voltage (V)" stroke={CHART_COLORS.forest} strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>

                <div className="card-pad">
                  <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                    Raw vs. Preprocessed Current (A) & Power (W)
                  </h3>
                  <ResponsiveContainer width="100%" height={240}>
                    <LineChart data={result.preview_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                      <XAxis dataKey="index" stroke={CHART_AXIS} fontSize={11} />
                      <YAxis stroke={CHART_AXIS} fontSize={11} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend />
                      <Line type="monotone" dataKey="raw_current" name="Raw Current (A)" stroke="#9CA3AF" strokeWidth={1.2} dot={false} />
                      <Line type="monotone" dataKey="proc_current" name="Processed Current (A)" stroke={CHART_COLORS.teal} strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="proc_power" name="Power (W)" stroke={CHART_COLORS.slateBlue} strokeWidth={1.6} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </>
            ) : (
              <div className="card-pad">
                <EmptyState
                  icon={SlidersHorizontal}
                  title="Ready to run preprocessing"
                  description="Select a dataset and digital filter configuration on the left, then click Run Preprocessing to inspect before/after waveforms and window counts."
                  action={
                    <button onClick={run} className="btn text-xs">
                      <Play size={14} /> Run on {datasetId}
                    </button>
                  }
                />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
