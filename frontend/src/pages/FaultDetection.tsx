import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, ResponsiveContainer, Tooltip, Cell } from "recharts";
import PageHeader from "../components/PageHeader";
import { endpoints } from "../services/api";
import type { FaultEvent, Prediction, Telemetry } from "../types";

const COLORS = ["#10b981", "#f59e0b", "#f59e0b", "#ef4444", "#ef4444", "#f59e0b", "#f59e0b", "#f59e0b", "#a855f7", "#64748b"];

export default function FaultDetection() {
  const [faults, setFaults] = useState<FaultEvent[]>([]);
  const [pred, setPred] = useState<Prediction | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => { endpoints.faults().then((r) => setFaults(r.data)).catch(() => {}); }, []);

  const runAnalysis = async () => {
    setBusy(true); setErr("");
    try {
      const hist = await endpoints.telemetryHistory("esp32-001", 60);
      const win: Telemetry[] = hist.data.length ? hist.data.slice(-60) : [];
      if (win.length < 30) { setErr("Not enough telemetry to form a 30+ sample window. Ingest more measurements first."); setBusy(false); return; }
      const res = await endpoints.analyze(win.map((t) => ({ timestamp: t.timestamp, device_id: t.device_id, site_id: t.site_id, voltage: t.voltage, current: t.current, power: t.power, temperature: t.temperature, irradiance: t.irradiance, source: t.source })));
      setPred(res.data);
      const f = await endpoints.faults(); setFaults(f.data);
    } catch (e: unknown) {
      setErr((e as { response?: { data?: { detail?: string } } }).response?.data?.detail || "Analysis failed");
    }
    setBusy(false);
  };

  const probData = pred ? Object.entries(pred.probabilities).map(([k, v]) => ({ name: k, value: +v.toFixed(3) })) : [];

  return (
    <div>
      <PageHeader title="Fault Detection & Classification" subtitle="Run the validated model on the latest telemetry window" />
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="card-pad lg:col-span-1">
          <h3 className="mb-3 text-sm font-semibold">Latest Prediction</h3>
          {pred ? (
            <div>
              <div className="text-xs text-slate-400">Predicted class</div>
              <div className={`text-xl font-bold ${pred.is_unknown ? "text-purple-400" : pred.predicted_class === 0 ? "text-signal" : "text-amber-500"}`}>{pred.predicted_name}</div>
              <div className="mt-2 text-xs text-slate-400">Confidence</div>
              <div className="text-lg font-semibold">{(pred.confidence * 100).toFixed(1)}%</div>
              <div className="mt-2 text-xs text-slate-400">Model version</div>
              <div className="text-sm">{pred.model_version}</div>
              <div className="mt-2 text-xs text-slate-400">Inference latency</div>
              <div className="text-sm">{pred.inference_latency_ms.toFixed(2)} ms</div>
              {pred.is_unknown && <div className="mt-2 rounded bg-purple-500/10 p-2 text-xs text-purple-300">Low-confidence — routed to UNKNOWN_ANOMALY. Recommend physical inspection.</div>}
            </div>
          ) : <div className="text-sm text-slate-400">No prediction yet. Click "Analyze latest window".</div>}
          <button onClick={runAnalysis} disabled={busy} className="btn mt-4 w-full justify-center">{busy ? "Analyzing…" : "Analyze latest window"}</button>
          {err && <div className="mt-2 text-xs text-red-400">{err}</div>}
        </div>
        <div className="card-pad lg:col-span-2">
          <h3 className="mb-3 text-sm font-semibold">Class Probability Distribution</h3>
          {probData.length ? (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={probData} layout="vertical" margin={{ left: 80 }}><XAxis type="number" domain={[0, 1]} stroke="#94a3b8" fontSize={11} /><YAxis type="category" dataKey="name" stroke="#94a3b8" fontSize={10} width={120} />
                <Tooltip contentStyle={{ background: "#0f1e3a", border: "none", borderRadius: 8, color: "#fff" }} />
                <Bar dataKey="value">{probData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : <div className="text-sm text-slate-400">Run an analysis to see probabilities.</div>}
        </div>
      </div>
      <div className="card-pad mt-4">
        <h3 className="mb-3 text-sm font-semibold">Fault History</h3>
        <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-slate-400"><tr><th className="py-2">Time</th><th>Device</th><th>Fault</th><th>Conf.</th><th>Status</th></tr></thead>
          <tbody>
            {faults.length ? faults.map((f) => (
              <tr key={f.id} className="border-t border-slate-100 dark:border-navy-800"><td className="py-2 text-xs text-slate-400">{new Date(f.timestamp).toLocaleString()}</td><td>{f.device_id}</td><td>{f.fault_name}</td><td>{f.confidence ? (f.confidence * 100).toFixed(0) + "%" : "—"}</td><td>{f.resolved ? "resolved" : f.acknowledged ? "ack" : "open"}</td></tr>
            )) : <tr><td colSpan={5} className="py-4 text-center text-slate-400">No fault events recorded.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
