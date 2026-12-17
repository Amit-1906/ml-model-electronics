import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Scale } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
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
import { endpoints } from "../services/api";
import type { ModelPerf } from "../types";

const FAULT_LABELS: Record<number, string> = {
  0: "NORMAL",
  1: "PARTIAL_SHADING",
  2: "SOILING",
  3: "OPEN_CIRCUIT",
  4: "SHORT_CIRCUIT",
  5: "ELECTRICAL_CONN",
  6: "DEGRADATION",
  7: "INVERTER_FAULT",
  8: "SENSOR_MALF",
  9: "UNKNOWN",
};

export default function ModelEvaluation() {
  const [perf, setPerf] = useState<ModelPerf[]>([]);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    endpoints
      .modelPerformance()
      .then((r) => setPerf(r.data || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const active = perf[selectedIdx] || null;

  const featureImp = active?.feature_importance
    ? Object.entries(active.feature_importance)
        .slice(0, 12)
        .map(([feature, importance]) => ({ feature, importance: +importance.toFixed(4) }))
    : [];

  const perClassRows = active?.per_class
    ? Object.entries(active.per_class).map(([cls, stats]) => ({
        cls: Number(cls),
        name: FAULT_LABELS[Number(cls)] || `CLASS_${cls}`,
        ...stats,
      }))
    : [];

  return (
    <div>
      <PageHeader
        title="Model Evaluation"
        subtitle="Held-out test metrics, confusion matrix, ROC/PR curves, per-class breakdown, and feature importance"
        actions={
          perf.length > 0 && (
            <select
              value={selectedIdx}
              onChange={(e) => setSelectedIdx(Number(e.target.value))}
              className="input w-auto text-xs font-semibold"
            >
              {perf.map((m, i) => (
                <option key={`${m.model_name}-${m.version}`} value={i}>
                  {m.model_name} ({m.version}) — F1 {(m.f1_macro * 100).toFixed(1)}%
                </option>
              ))}
            </select>
          )
        }
      />

      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-72 w-full" />
        </div>
      ) : !active ? (
        <EmptyState
          icon={Scale}
          title="No validated model evaluations found"
          description="Train at least one model in Model Training to inspect real held-out accuracy, Macro/Weighted F1, ROC-AUC, PR-AUC, FPR/FNR, and confusion matrices."
          action={
            <Link to="/models" className="btn text-xs">
              Open Model Training
            </Link>
          }
        />
      ) : (
        <>
          <div className="mb-5 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
            <StatCard label="Accuracy" value={(active.accuracy * 100).toFixed(2)} unit="%" accent="text-forest-700" />
            <StatCard label="Macro F1" value={(active.f1_macro * 100).toFixed(2)} unit="%" accent="text-emerald-700" sub={`Weighted ${( (active.f1_weighted ?? active.f1_macro) * 100).toFixed(1)}%`} />
            <StatCard label="Macro Precision / Recall" value={`${(active.precision_macro * 100).toFixed(1)}% / ${(active.recall_macro * 100).toFixed(1)}%`} accent="text-teal-700" />
            <StatCard label="ROC-AUC / PR-AUC" value={`${active.roc_auc != null ? active.roc_auc.toFixed(3) : "—"} / ${active.pr_auc != null ? active.pr_auc.toFixed(3) : "—"}`} accent="text-slateb-600" />
            <StatCard label="FPR / FNR & Latency" value={`${(active.false_positive_rate * 100).toFixed(1)}% / ${(active.false_negative_rate * 100).toFixed(1)}%`} sub={`${active.inference_latency_ms.toFixed(2)} ms / batch`} />
          </div>

          <div className="mb-4 rounded-xl border border-ivory-300 bg-white px-4 py-3 text-xs text-charcoal-600">
            <strong>Provenance:</strong> Model{" "}
            <span className="font-mono font-semibold text-charcoal-900">{active.model_name}@{active.version}</span> · Kind:{" "}
            <strong>{active.kind}</strong> · Dataset:{" "}
            <span className="font-mono">{active.training_dataset || "—"}</span> · Trained:{" "}
            <span>{active.training_timestamp ? new Date(active.training_timestamp).toLocaleString() : "—"}</span>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            {/* Confusion Matrix */}
            <div className="card-pad">
              <h3 className="mb-3 text-sm font-semibold text-charcoal-900">Confusion Matrix</h3>
              {active.confusion_matrix && active.confusion_matrix.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-center font-mono text-[11px]">
                    <thead>
                      <tr>
                        <th className="p-1.5 text-left text-charcoal-400">True \ Pred</th>
                        {(active.classes || active.confusion_matrix.map((_, idx) => idx)).map((c) => (
                          <th key={c} className="p-1.5 text-charcoal-600">
                            {FAULT_LABELS[c]?.slice(0, 6) || c}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {active.confusion_matrix.map((row, rIdx) => {
                        const maxVal = Math.max(1, ...row);
                        const clsId = active.classes?.[rIdx] ?? rIdx;
                        return (
                          <tr key={rIdx}>
                            <td className="p-1.5 text-left font-semibold text-charcoal-700">
                              {FAULT_LABELS[clsId]?.slice(0, 8) || clsId}
                            </td>
                            {row.map((val, cIdx) => {
                              const intensity = val / maxVal;
                              const isDiag = rIdx === cIdx;
                              return (
                                <td
                                  key={cIdx}
                                  className="border border-ivory-200 p-2 font-semibold"
                                  style={{
                                    backgroundColor: isDiag
                                      ? `rgba(27, 67, 50, ${0.1 + intensity * 0.65})`
                                      : val > 0
                                      ? `rgba(217, 119, 6, ${0.1 + intensity * 0.4})`
                                      : "#FAF9F5",
                                    color: isDiag && intensity > 0.5 ? "#FFFFFF" : "#1C2421",
                                  }}
                                >
                                  {val}
                                </td>
                              );
                            })}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="text-xs text-charcoal-400">Confusion matrix unavailable.</div>
              )}
            </div>

            {/* Feature Importance */}
            <div className="card-pad">
              <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                Top Feature Importance (Model-Native)
              </h3>
              {featureImp.length > 0 ? (
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={featureImp} layout="vertical" margin={{ left: 100 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                    <XAxis type="number" stroke={CHART_AXIS} fontSize={11} />
                    <YAxis type="category" dataKey="feature" stroke={CHART_AXIS} fontSize={10} width={140} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="importance" fill={CHART_COLORS.forest} radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="text-xs text-charcoal-400">
                  Feature importance is available for tree-based and linear models.
                </div>
              )}
            </div>

            {/* ROC & PR Curves */}
            {active.roc_curve && active.roc_curve.length > 0 && (
              <div className="card-pad">
                <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                  ROC Curve (AUC = {active.roc_auc?.toFixed(3) ?? "—"})
                </h3>
                <ResponsiveContainer width="100%" height={220}>
                  <LineChart data={active.roc_curve}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                    <XAxis dataKey="fpr" stroke={CHART_AXIS} fontSize={11} label={{ value: "FPR", position: "insideBottom", offset: -2, fontSize: 10 }} />
                    <YAxis domain={[0, 1]} stroke={CHART_AXIS} fontSize={11} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Line type="monotone" dataKey="tpr" name="TPR" stroke={CHART_COLORS.emerald} strokeWidth={2.2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}

            {active.pr_curve && active.pr_curve.length > 0 && (
              <div className="card-pad">
                <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                  Precision-Recall Curve (PR-AUC = {active.pr_auc?.toFixed(3) ?? "—"})
                </h3>
                <ResponsiveContainer width="100%" height={220}>
                  <LineChart data={active.pr_curve}>
                    <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                    <XAxis dataKey="recall" stroke={CHART_AXIS} fontSize={11} />
                    <YAxis domain={[0, 1]} stroke={CHART_AXIS} fontSize={11} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Line type="monotone" dataKey="precision" name="Precision" stroke={CHART_COLORS.teal} strokeWidth={2.2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Per-Class Performance */}
          {perClassRows.length > 0 && (
            <div className="card-pad mt-5">
              <h3 className="mb-3 text-sm font-semibold text-charcoal-900">Per-Class Evaluation Report</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-ivory-300 text-[11px] uppercase text-charcoal-400">
                    <tr>
                      <th className="py-2">Fault Class</th>
                      <th>Precision</th>
                      <th>Recall</th>
                      <th>F1-Score</th>
                      <th>Support</th>
                    </tr>
                  </thead>
                  <tbody>
                    {perClassRows.map((r) => (
                      <tr key={r.cls} className="border-b border-ivory-200 last:border-0">
                        <td className="py-2 font-semibold text-charcoal-900">{r.name}</td>
                        <td className="font-mono">{(r.precision * 100).toFixed(1)}%</td>
                        <td className="font-mono">{(r.recall * 100).toFixed(1)}%</td>
                        <td className="font-mono text-forest-700">{(r.f1 * 100).toFixed(1)}%</td>
                        <td className="font-mono">{r.support}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
