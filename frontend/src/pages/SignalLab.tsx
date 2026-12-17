import { useEffect, useState } from "react";
import { Activity, Play } from "lucide-react";
import {
  Area,
  AreaChart,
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
import type { DatasetInfo, Device, SignalAnalysisResult } from "../types";

export default function SignalLab() {
  const [datasets, setDatasets] = useState<DatasetInfo[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [sourceMode, setSourceMode] = useState<"dataset" | "device" | "synthetic">("dataset");
  const [selectedId, setSelectedId] = useState("");
  const [column, setColumn] = useState("voltage");
  const [filterMethod, setFilterMethod] = useState("lowpass");
  const [cutoffHz, setCutoffHz] = useState(0.005);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [analysis, setAnalysis] = useState<SignalAnalysisResult | null>(null);
  const toast = useToast();

  useEffect(() => {
    Promise.all([endpoints.datasets(), endpoints.devices()])
      .then(([dsRes, devRes]) => {
        setDatasets(dsRes.data || []);
        setDevices(devRes.data || []);
        if (dsRes.data?.length) {
          setSourceMode("dataset");
          setSelectedId(dsRes.data[0].dataset_id);
        } else if (devRes.data?.length) {
          setSourceMode("device");
          setSelectedId(devRes.data[0].device_id);
        } else {
          setSourceMode("synthetic");
        }
      })
      .catch(() => setSourceMode("synthetic"));
  }, []);

  const runAnalysis = async () => {
    setBusy(true);
    setErr("");
    try {
      let res;
      if (sourceMode === "dataset" && selectedId) {
        res = await endpoints.signalAnalysisDataset(selectedId, {
          column,
          filter_method: filterMethod,
          cutoff_hz: cutoffHz,
          limit: 512,
        });
      } else if (sourceMode === "device" && selectedId) {
        res = await endpoints.signalAnalysisTelemetry({
          device_id: selectedId,
          column,
          filter_method: filterMethod,
          cutoff_hz: cutoffHz,
          limit: 512,
        });
      } else {
        res = await endpoints.signalAnalysisTelemetry({
          column,
          filter_method: filterMethod,
          cutoff_hz: cutoffHz,
          limit: 120,
        });
      }
      setAnalysis(res.data);
    } catch (e) {
      const msg = extractApiError(e, "Signal analysis failed.");
      setErr(msg);
      toast.error("Signal analysis failed", msg);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Signal Analysis"
        subtitle="Backend-computed FFT, Welch PSD, Butterworth/median filtering, Daubechies-4 wavelet energies, and 123-feature extraction"
        badge={
          analysis?.source === "synthetic" ? (
            <span className="badge-warn">Synthetic Dev Waveform</span>
          ) : analysis ? (
            <span className="badge-good">Real Signal Analysis</span>
          ) : null
        }
      />

      {/* Controls Bar */}
      <div className="card-pad mb-5">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="label">Signal Source</label>
            <select
              value={sourceMode}
              onChange={(e) => {
                const m = e.target.value as "dataset" | "device" | "synthetic";
                setSourceMode(m);
                if (m === "dataset" && datasets.length) setSelectedId(datasets[0].dataset_id);
                if (m === "device" && devices.length) setSelectedId(devices[0].device_id);
              }}
              className="input text-xs"
            >
              <option value="dataset" disabled={!datasets.length}>
                Uploaded CSV Dataset ({datasets.length})
              </option>
              <option value="device" disabled={!devices.length}>
                Live Device Telemetry ({devices.length})
              </option>
              <option value="synthetic">Synthetic Dev Signal (dev only)</option>
            </select>
          </div>

          {sourceMode !== "synthetic" && (
            <div>
              <label className="label">{sourceMode === "dataset" ? "Dataset" : "Device"}</label>
              <select
                value={selectedId}
                onChange={(e) => setSelectedId(e.target.value)}
                className="input text-xs"
              >
                {sourceMode === "dataset"
                  ? datasets.map((d) => (
                      <option key={d.dataset_id} value={d.dataset_id}>
                        {d.name}
                      </option>
                    ))
                  : devices.map((d) => (
                      <option key={d.device_id} value={d.device_id}>
                        {d.device_id} ({d.site_id})
                      </option>
                    ))}
              </select>
            </div>
          )}

          <div>
            <label className="label">Channel</label>
            <select value={column} onChange={(e) => setColumn(e.target.value)} className="input text-xs">
              <option value="voltage">Voltage (V)</option>
              <option value="current">Current (A)</option>
              <option value="power">Power (W)</option>
              <option value="temperature">Temperature (°C)</option>
              <option value="irradiance">Irradiance (W/m²)</option>
            </select>
          </div>

          <div>
            <label className="label">Filter</label>
            <select value={filterMethod} onChange={(e) => setFilterMethod(e.target.value)} className="input text-xs">
              <option value="lowpass">Butterworth Low-Pass</option>
              <option value="median">Moving Median</option>
              <option value="none">Unfiltered</option>
            </select>
          </div>

          <div className="flex items-end">
            <button onClick={runAnalysis} disabled={busy} className="btn w-full justify-center">
              <Play size={14} /> {busy ? "Computing DSP…" : "Analyze Signal"}
            </button>
          </div>
        </div>
        {err && <div className="mt-3 text-xs text-red-600">{err}</div>}
      </div>

      {analysis ? (
        <>
          <div className="mb-5 grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard label="Samples Analyzed" value={analysis.n_samples} sub={`fs = ${analysis.sampling_freq_hz} Hz`} />
            <StatCard label="Dominant Frequency" value={analysis.dominant_freq_hz} unit="Hz" accent="text-teal-700" />
            <StatCard label="Extracted Feature Vector" value={analysis.total_features_extracted} unit="features" accent="text-forest-700" />
            <StatCard
              label="Estimated Pmp / Voc"
              value={
                analysis.iv_characteristics?.pmp != null
                  ? `${analysis.iv_characteristics.pmp}W / ${analysis.iv_characteristics.voc}V`
                  : "—"
              }
              accent="text-slateb-600"
            />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <div className="card-pad">
              <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                Time-Domain Waveform: Raw vs. Filtered ({analysis.column})
              </h3>
              <ResponsiveContainer width="100%" height={240}>
                <LineChart data={analysis.series}>
                  <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                  <XAxis dataKey="index" stroke={CHART_AXIS} fontSize={11} />
                  <YAxis stroke={CHART_AXIS} fontSize={11} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend />
                  <Line type="monotone" dataKey="raw" name="Raw" stroke="#9CA3AF" strokeWidth={1.2} dot={false} />
                  <Line type="monotone" dataKey="filtered" name="Filtered" stroke={CHART_COLORS.forest} strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>

            <div className="card-pad">
              <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                Frequency Spectrum (|FFT| Magnitude)
              </h3>
              <ResponsiveContainer width="100%" height={240}>
                <AreaChart data={analysis.spectrum}>
                  <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                  <XAxis dataKey="freq_hz" stroke={CHART_AXIS} fontSize={11} />
                  <YAxis stroke={CHART_AXIS} fontSize={11} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Area type="monotone" dataKey="magnitude" stroke={CHART_COLORS.teal} fill="#0D948822" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <div className="card-pad">
              <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                Welch Power Spectral Density (PSD)
              </h3>
              <ResponsiveContainer width="100%" height={220}>
                <LineChart data={analysis.psd}>
                  <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                  <XAxis dataKey="freq_hz" stroke={CHART_AXIS} fontSize={11} />
                  <YAxis stroke={CHART_AXIS} fontSize={11} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Line type="monotone" dataKey="psd" name="PSD" stroke={CHART_COLORS.slateBlue} strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>

            <div className="card-pad">
              <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                Wavelet & Statistical Feature Snapshot
              </h3>
              <div className="grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-3">
                {Object.entries(analysis.statistical_summary).slice(0, 6).map(([k, v]) => (
                  <div key={k} className="rounded-lg border border-ivory-300 bg-ivory-50 p-2.5">
                    <div className="text-[11px] uppercase text-charcoal-400">{k}</div>
                    <div className="mt-0.5 font-mono font-semibold text-charcoal-900">{v}</div>
                  </div>
                ))}
                {Object.entries(analysis.wavelet_energies).map(([k, v]) => (
                  <div key={k} className="rounded-lg border border-forest-100 bg-forest-50 p-2.5">
                    <div className="text-[11px] uppercase text-forest-700">db4 {k}</div>
                    <div className="mt-0.5 font-mono font-semibold text-forest-800">{v}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      ) : (
        <div className="card-pad">
          <EmptyState
            icon={Activity}
            title="Run backend DSP signal analysis"
            description="Select an uploaded CSV dataset, a live ESP32 device, or the synthetic development waveform, then click Analyze Signal to compute FFT, Welch PSD, and wavelet subband features."
            action={
              <button onClick={runAnalysis} className="btn text-xs">
                <Play size={14} /> Run Signal Analysis
              </button>
            }
          />
        </div>
      )}
    </div>
  );
}
