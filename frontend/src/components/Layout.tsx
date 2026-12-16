import { ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { Sun, Moon, LogOut } from "lucide-react";
import { useTheme } from "../context/ThemeContext";

const NAV = [
  { to: "/", label: "Overview Dashboard", icon: "▦" },
  { to: "/live", label: "Live Electrical Monitoring", icon: "📡" },
  { to: "/faults", label: "Fault Detection & Classification", icon: "⚠" },
  { to: "/signal", label: "Signal Processing Lab", icon: "∿" },
  { to: "/sites", label: "Solar Site Management", icon: "☀" },
  { to: "/devices", label: "Device Management", icon: "🔌" },
  { to: "/analytics", label: "Historical Analytics", icon: "📈" },
  { to: "/datasets", label: "Dataset Laboratory", icon: "🗃" },
  { to: "/models", label: "ML Model Laboratory", icon: "🧠" },
  { to: "/compare", label: "Model Comparison", icon: "⚖" },
  { to: "/reports", label: "Reports", icon: "📄" },
  { to: "/settings", label: "Settings", icon: "⚙" },
];

export default function Layout({ children }: { children: ReactNode }) {
  const { theme, toggle } = useTheme();
  const navigate = useNavigate();
  const token = typeof window !== "undefined" && localStorage.getItem("pv-token");
  const logout = () => {
    localStorage.removeItem("pv-token");
    navigate("/");
  };
  return (
    <div className="flex min-h-screen bg-slate-50 dark:bg-navy-950">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white px-3 py-5 dark:border-navy-700/60 dark:bg-navy-900 lg:flex">
        <div className="mb-6 px-3">
          <div className="flex items-center gap-2">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-electric text-white">PV</span>
            <div>
              <div className="text-sm font-bold text-slate-900 dark:text-white">PV Fault Platform</div>
              <div className="text-[10px] uppercase tracking-wider text-slate-400">ML Diagnostics</div>
            </div>
          </div>
        </div>
        <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              end={n.to === "/"}
              className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
            >
              <span className="w-4 text-center text-slate-400">{n.icon}</span>
              <span>{n.label}</span>
            </NavLink>
          ))}
        </nav>
        {token && (
          <button onClick={logout} className="nav-link mt-4">
            <LogOut size={16} /> <span>Sign out</span>
          </button>
        )}
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white/80 px-5 backdrop-blur dark:border-navy-700/60 dark:bg-navy-900/80">
          <div className="text-sm font-semibold text-slate-700 dark:text-slate-200">
            Photovoltaic Fault Detection & Classification
          </div>
          <button onClick={toggle} className="btn-ghost !px-2 !py-1.5" aria-label="toggle theme">
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </button>
        </header>
        <main className="flex-1 overflow-y-auto p-5 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
