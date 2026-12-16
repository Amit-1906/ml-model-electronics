import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, ResponsiveContainer, Tooltip, Legend } from "recharts";
import PageHeader from "../components/PageHeader";
import { endpoints } from "../services/api";
import type { ModelPerf } from "../types";

export default function ModelComparison() {
  const [perf, setPerf] = useState<ModelPerf[]>([]);
  useEffect(() => { endpoints.modelPerformance().then((r) => setPerf(r.data)).catch(() => {}); }, []);

  const chart = perf.map((p) => ({ name: p.model_name, accuracy: +p.accuracy.toFixed(3), f1_macro: +p.f1_macro.toFixed(3), precision: +p.precision_macro.toFixed(3), recall: +p.recall_macro.toFixed(3) }));

  return (
    <div>
      <PageHeader title="Model Comparison" subtitle="All validated models under the same evaluation protocol" />
      <div className="card-pad mb-4"><h3 className="mb-3 text-sm font-semibold">Metric comparison</h3>
        {chart.length ? (
          <ResponsiveContainer width="100%" height={300}><BarChart data={chart}><XAxis dataKey="name" stroke="#94a3b8" fontSize={11} /><YAxis domain={[0, 1]} stroke="#94a3b8" fontSize={11} /><Tooltip contentStyle={{ background: "#0f1e3a", border: "none", borderRadius: 8, color: "#fff" }} /><Legend /><Bar dataKey="accuracy" fill="#3b82f6" /><Bar dataKey="f1_macro" fill="#14b8a6" /><Bar dataKey="precision" fill="#10b981" /><Bar dataKey="recall" fill="#f59e0b" /></BarChart></ResponsiveContainer>
        ) : <div className="text-sm text-slate-400">No validated models. Train models first.</div>}
      </div>
      <div className="card-pad"><h3 className="mb-3 text-sm font-semibold">Detailed metrics</h3>
        <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-slate-400"><tr><th className="py-2">Model</th><th>Accuracy</th><th>F1</th><th>Precision</th><th>Recall</th><th>FPR</th><th>FNR</th><th>Latency</th></tr></thead>
          <tbody>{perf.map((p, i) => (
            <tr key={i} className="border-t border-slate-100 dark:border-navy-800"><td className="py-2">{p.model_name}</td><td>{p.accuracy.toFixed(3)}</td><td>{p.f1_macro.toFixed(3)}</td><td>{p.precision_macro.toFixed(3)}</td><td>{p.recall_macro.toFixed(3)}</td><td>{p.false_positive_rate.toFixed(3)}</td><td>{p.false_negative_rate.toFixed(3)}</td><td>{p.inference_latency_ms.toFixed(2)} ms</td></tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}
