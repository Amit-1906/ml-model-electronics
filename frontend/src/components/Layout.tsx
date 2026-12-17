import { ReactNode, useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Cpu,
  Database,
  FileSpreadsheet,
  GitCompare,
  History,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  Scale,
  Settings as SettingsIcon,
  SlidersHorizontal,
  Sun,
  UploadCloud,
  X,
} from "lucide-react";
import { endpoints } from "../services/api";
import type { SystemHealth } from "../types";

const NAV_GROUPS = [
  {
    label: "Platform",
    items: [
      { to: "/", label: "Overview / Dashboard", icon: LayoutDashboard },
      { to: "/hardware", label: "Hardware / ESP32", icon: Cpu },
    ],
  },
  {
    label: "Data & Signal Pipeline",
    items: [
      { to: "/datasets", label: "Datasets", icon: Database },
      { to: "/upload", label: "Data Upload", icon: UploadCloud },
      { to: "/preprocessing", label: "Data Preprocessing", icon: SlidersHorizontal },
      { to: "/signal", label: "Signal Analysis", icon: Activity },
    ],
  },
  {
    label: "Diagnostics & ML",
    items: [
      { to: "/faults", label: "Fault Detection", icon: AlertTriangle },
      { to: "/models", label: "Model Training", icon: BarChart3 },
      { to: "/evaluation", label: "Model Evaluation", icon: Scale },
      { to: "/compare", label: "Model Comparison", icon: GitCompare },
      { to: "/predictions", label: "Prediction History", icon: History },
    ],
  },
  {
    label: "Administration",
    items: [
      { to: "/settings", label: "System Settings", icon: SettingsIcon },
    ],
  },
];

export default function Layout({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [healthErr, setHealthErr] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  const token = typeof window !== "undefined" ? localStorage.getItem("pv-token") : null;
  const userJson = typeof window !== "undefined" ? localStorage.getItem("pv-user") : null;
  const username = (() => {
    try {
      return userJson ? (JSON.parse(userJson) as { username?: string }).username : null;
    } catch {
      return null;
    }
  })();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let active = true;
    const check = () =>
      endpoints
        .health()
        .then((r) => {
          if (active) {
            setHealth(r.data);
            setHealthErr(false);
          }
        })
        .catch(() => {
          if (active) setHealthErr(true);
        });
    check();
    const id = setInterval(check, 30000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, []);

  const logout = () => {
    localStorage.removeItem("pv-token");
    localStorage.removeItem("pv-user");
    navigate("/");
  };

  const sidebarBody = (
    <>
      <div className="mb-5 flex items-center justify-between px-2">
        <Link to="/" className="flex items-center gap-2.5">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-forest-700 text-white shadow-sm">
            <Sun size={18} />
          </span>
          <div>
            <div className="text-sm font-bold tracking-tight text-charcoal-900">HelioSignal PV</div>
            <div className="text-[10px] font-semibold uppercase tracking-wider text-forest-600">
              Fault Diagnostics
            </div>
          </div>
        </Link>
        <button
          onClick={() => setMobileOpen(false)}
          className="rounded-lg p-1 text-charcoal-400 hover:bg-ivory-200 lg:hidden"
          aria-label="Close navigation"
        >
          <X size={18} />
        </button>
      </div>

      <nav className="flex flex-1 flex-col gap-4 overflow-y-auto pr-1">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-wider text-charcoal-400">
              {group.label}
            </div>
            <div className="flex flex-col gap-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
                  >
                    <Icon size={16} className="shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="mt-4 border-t border-ivory-300 pt-3">
        <Link
          to="/reports"
          className="nav-link mb-2 text-xs text-charcoal-500"
        >
          <FileSpreadsheet size={15} />
          <span>Technical Reports</span>
        </Link>
        {token ? (
          <div className="rounded-lg border border-ivory-300 bg-ivory-100 p-2.5">
            <div className="flex items-center justify-between">
              <div className="min-w-0">
                <div className="truncate text-xs font-semibold text-charcoal-900">
                  {username || "Signed-in Engineer"}
                </div>
                <div className="text-[11px] text-emerald-700">Write access active</div>
              </div>
              <button
                onClick={logout}
                className="rounded-md p-1.5 text-charcoal-500 hover:bg-white hover:text-red-600"
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOut size={15} />
              </button>
            </div>
          </div>
        ) : (
          <Link to="/login" className="btn w-full justify-center !py-2 text-xs">
            <LogIn size={14} /> Engineer Sign In
          </Link>
        )}
      </div>
    </>
  );

  return (
    <div className="flex min-h-screen bg-ivory-100 text-charcoal-900">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-ivory-300 bg-white px-3 py-5 lg:flex">
        {sidebarBody}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-charcoal-900/40"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col border-r border-ivory-300 bg-white px-3 py-5 shadow-elevated">
            {sidebarBody}
          </aside>
        </div>
      )}

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-ivory-300 bg-white/95 px-4 backdrop-blur lg:px-8">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-ivory-300 p-1.5 text-charcoal-700 hover:bg-ivory-200 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu size={18} />
            </button>
            <div className="hidden text-xs font-medium text-charcoal-500 sm:block">
              Solar PV Fault Detection & Electrical Signal Classification
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {healthErr ? (
              <span className="badge-crit">API Offline</span>
            ) : health ? (
              <span className={health.status === "operational" ? "badge-good" : "badge-warn"}>
                <span className="h-1.5 w-1.5 rounded-full bg-current" />
                API {health.status} · {health.model_registry}
              </span>
            ) : (
              <span className="badge-muted">Checking API…</span>
            )}
            {!token && (
              <Link to="/login" className="btn-ghost !px-3 !py-1.5 text-xs hidden sm:inline-flex">
                <LogIn size={13} /> Sign in
              </Link>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
