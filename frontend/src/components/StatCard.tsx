import clsx from "clsx";

export default function StatCard({ label, value, unit, accent, sub }: {
  label: string; value: string | number | null; unit?: string; accent?: string; sub?: string;
}) {
  return (
    <div className="card-pad">
      <div className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</div>
      <div className="mt-2 flex items-baseline gap-1">
        <span className={clsx("text-2xl font-bold", accent || "text-slate-900 dark:text-white")}>{value ?? "—"}</span>
        {unit && <span className="text-xs text-slate-400">{unit}</span>}
      </div>
      {sub && <div className="mt-1 text-xs text-slate-400">{sub}</div>}
    </div>
  );
}
