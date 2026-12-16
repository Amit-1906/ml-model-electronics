import { useEffect, useState } from "react";
import PageHeader from "../components/PageHeader";
import { endpoints } from "../services/api";
import type { ModelInfo, TrainingStatus } from "../types";

const ALL_MODELS = ["random_forest", "xgboost", "svm", "gradient_boosting", "isolation_forest", "autoencoder", "cnn1d", "lstm", "cnn_lstm"];

export default function ModelLab() {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [sel, setSel] = useState<string[]>(["random_forest", "xgboost", "gradient_boosting"]);
  const [dataset, setDataset] = useState("synthetic-pv-dev");
  const [status, setStatus] = useState<TrainingStatus | null>(null);
  const [msg, setMsg] = useState("");

  const load = () => endpoints.models().then((r) => setModels(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);

  const toggle = (m: string) => setSel((s) => s.includes(m) ? s.filter((x) => x !== m) : [...s, m]);

  const poll = (runId: string) => {
    const id = setInterval(async () => {
      try { const r = await endpoints.trainingStatus(runId); setStatus(r.data); if (r.data.status === "completed" || r.data.status === "failed") { clearInterval(id); load(); } }
      catch { clearInterval(id); }
    }, 3000);
  };

  const start = async () => {
    try { const r = await endpoints.startTraining({ dataset_id: dataset, models: sel, window_samples: 60, step_samples: 30, sampling_period_s: 60 }); setStatus(r.data); setMsg(`Training started: ${r.data.run_id}`); poll(r.data.run_id); }
    catch (e: unknown) { setMsg((e as { response?: { data?: { detail?: string } } }).response?.data?.detail || "Failed"); }
  };

  return (
    <div>
      <PageHeader title="ML Model Laboratory" subtitle="Train, evaluate and version models" />
      <div className="card-pad mb-4"><h3 className="mb-3 text-sm font-semibold">Start training run</h3>
        <div className="mb-3 flex items-end gap-3">
          <div><label className="mb-1 block text-xs text-slate-400">Dataset</label>
            <select value={dataset} onChange={(e) => setDataset(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white">
              <option value="synthetic-pv-dev">synthetic-pv-dev (available now)</option>
              <option value="gpvs-faults">gpvs-faults (needs download)</option>
              <option value="fhc-twin-plant">fhc-twin-plant (needs download)</option>
              <option value="tecnalia-pv-failure">tecnalia-pv-failure (needs download)</option>
              <option value="nrel-pvdaq">nrel-pvdaq (needs download)</option>
            </select></div>
          <button className="btn" onClick={start} disabled={!sel.length}>Start training</button>
          {msg && <span className="text-xs text-slate-400">{msg}</span>}
        </div>
        <div className="flex flex-wrap gap-2">{ALL_MODELS.map((m) => (
          <button key={m} onClick={() => toggle(m)} className={`rounded-lg border px-3 py-1 text-xs ${sel.includes(m) ? "border-electric bg-electric/10 text-electric" : "border-slate-300 text-slate-500 dark:border-navy-700"}`}>{m}</button>
        ))}</div>
        {status && (<div className="mt-3 rounded-lg bg-slate-100 p-3 text-xs dark:bg-navy-800"><div>Run: {status.run_id} — <span className="font-semibold">{status.status}</span></div>{status.error && <div className="text-red-400">{status.error}</div>}{status.report && <div className="mt-1 text-slate-400">{(status.report as { reports?: unknown[] }).reports?.length ?? 0} models evaluated</div>}</div>)}
      </div>
      <div className="card-pad"><h3 className="mb-3 text-sm font-semibold">Registered models</h3>
        {models.length ? (
          <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-slate-400"><tr><th className="py-2">Model</th><th>Version</th><th>Kind</th><th>Dataset</th><th>F1-macro</th><th>Status</th></tr></thead>
            <tbody>{models.map((m, i) => (
              <tr key={i} className="border-t border-slate-100 dark:border-navy-800"><td className="py-2">{m.model_name}</td><td>{m.version}</td><td>{m.kind}</td><td>{m.training_dataset}</td><td>{m.validation_performance?.f1_macro?.toFixed(3) ?? "—"}</td><td><span className="badge bg-signal/10 text-signal">{m.status}</span></td></tr>
            ))}</tbody>
          </table>
        ) : <div className="text-sm text-slate-400">No models yet. Start a training run.</div>}
      </div>
    </div>
  );
}
