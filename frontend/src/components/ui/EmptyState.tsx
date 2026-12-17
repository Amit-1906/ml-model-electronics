import { ReactNode } from "react";
import { LucideIcon } from "lucide-react";

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-ivory-400 bg-ivory-50/70 px-6 py-10 text-center">
      <div className="mb-3 grid h-11 w-11 place-items-center rounded-full bg-forest-50 text-forest-700">
        <Icon size={20} />
      </div>
      <h4 className="text-sm font-semibold text-charcoal-900">{title}</h4>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-charcoal-500">{description}</p>
      {action && <div className="mt-4 flex flex-wrap justify-center gap-2">{action}</div>}
    </div>
  );
}

export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div className={`animate-pulse rounded-md bg-ivory-200 ${className}`} />;
}
