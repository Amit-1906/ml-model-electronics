import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { GitCompare } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import PageHeader from "../components/PageHeader";
import { EmptyState, Skeleton } from "../components/ui/EmptyState";
import { CHART_AXIS, CHART_COLORS, CHART_GRID, TOOLTIP_STYLE } from "../components/charts/ChartTooltip";
import { endpoints } from "../services/api";
import type { ModelPerf } from "../types";

export default function ModelComparison() {
  const [perf, setPerf] = useState<ModelPerf[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    endpoints
      .modelPerformance()
      .then((r) => setPerf(r.data || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const chart = perf.map((p) => ({
    name: `${p.model_name}`,
    accuracy: +p.accuracy.toFixed(3),
    f1_macro: +p.f1_macro.toFixed(3),
    precision: +p.precision_macro.toFixed(3),
    recall: +p.recall_macro.toFixed(3),
  }));

  return (
    <div>
      <PageHeader
        title="Model Comparison"
        subtitle="Side-by-side comparison of all validated models evaluated on leakage-safe held-out splits"
        actions={
          <Link to="/evaluation" className="btn-ghost text-xs">
            Detailed Evaluation →
          </Link>
        }
      />

      {loading ? (
        <Skeleton className="h-72 w-full" />
      ) : !chart.length ? (
        <EmptyState
          icon={GitCompare}
          title="No validated models available to compare"
          description="Train two or more model families in Model Training to benchmark accuracy, Macro F1, FPR, FNR, and inference latency."
          action={
            <Link to="/models" className="btn text-xs">
              Train Models
            </Link>
          }
        />
      ) : (
        <>
          <div className="card-pad mb-5">
            <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
              Classification & Anomaly Benchmark Comparison
            </h3>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={chart}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                <XAxis dataKey="name" stroke={CHART_AXIS} fontSize={11} />
                <YAxis domain={[0, 1]} stroke={CHART_AXIS} fontSize={11} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend />
                <Bar dataKey="accuracy" name="Accuracy" fill={CHART_COLORS.forest} radius={[4, 4, 0, 0]} />
                <Bar dataKey="f1_macro" name="Macro F1" fill={CHART_COLORS.emerald} radius={[4, 4, 0, 0]} />
                <Bar dataKey="precision" name="Precision" fill={CHART_COLORS.teal} radius={[4, 4, 0, 0]} />
                <Bar dataKey="recall" name="Recall" fill={CHART_COLORS.slateBlue} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="card-pad">
            <h3 className="mb-3 text-sm font-semibold text-charcoal-900">Detailed Benchmark Table</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-ivory-300 text-[11px] uppercase text-charcoal-400">
                  <tr>
                    <th className="py-2">Model</th>
                    <th>Version</th>
                    <th>Accuracy</th>
                    <th>Macro F1</th>
                    <th>Precision</th>
                    <th>Recall</th>
                    <th>ROC-AUC</th>
                    <th>FPR</th>
                    <th>FNR</th>
                    <th>Latency</th>
                  </tr>
                </thead>
                <tbody>
                  {perf.map((p, i) => (
                    <tr key={i} className="border-b border-ivory-200 last:border-0">
                      <td className="py-2.5 font-semibold text-charcoal-900">{p.model_name}</td>
                      <td className="font-mono text-charcoal-500">{p.version}</td>
                      <td className="font-mono">{(p.accuracy * 100).toFixed(1)}%</td>
                      <td className="font-mono font-semibold text-forest-700">{(p.f1_macro * 100).toFixed(1)}%</td>
                      <td className="font-mono">{(p.precision_macro * 100).toFixed(1)}%</td>
                      <td className="font-mono">{(p.recall_macro * 100).toFixed(1)}%</td>
                      <td className="font-mono">{p.roc_auc != null ? p.roc_auc.toFixed(3) : "—"}</td>
                      <td className="font-mono">{(p.false_positive_rate * 100).toFixed(1)}%</td>
                      <td className="font-mono">{(p.false_negative_rate * 100).toFixed(1)}%</td>
                      <td className="font-mono">{p.inference_latency_ms.toFixed(2)} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
