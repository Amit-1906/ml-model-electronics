import clsx from "clsx";
import { LucideIcon } from "lucide-react";

export default function StatCard({
  label,
  value,
  unit,
  accent,
  sub,
  icon: Icon,
  loading = false,
}: {
  label: string;
  value: string | number | null | undefined;
  unit?: string;
  accent?: string;
  sub?: string;
  icon?: LucideIcon;
  loading?: boolean;
}) {
  return (
    <div className="card-pad">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-charcoal-400">
          {label}
        </span>
        {Icon && <Icon size={15} className="text-charcoal-400" />}
      </div>
      {loading ? (
        <div className="mt-2.5 h-7 w-24 animate-pulse rounded bg-ivory-200" />
      ) : (
        <div className="mt-2 flex items-baseline gap-1.5">
          <span className={clsx("font-mono text-2xl font-bold tabular-nums", accent || "text-charcoal-900")}>
            {value ?? "—"}
          </span>
          {unit && <span className="text-xs font-medium text-charcoal-400">{unit}</span>}
        </div>
      )}
      {sub && <div className="mt-1.5 text-xs text-charcoal-500">{sub}</div>}
    </div>
  );
}
