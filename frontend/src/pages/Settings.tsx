import PageHeader from "../components/PageHeader";
import { useTheme } from "../context/ThemeContext";

export default function Settings() {
  const { theme, toggle } = useTheme();
  return (
    <div>
      <PageHeader title="Settings" subtitle="Preferences and system information" />
      <div className="card-pad mb-4"><h3 className="mb-3 text-sm font-semibold">Appearance</h3>
        <div className="flex items-center justify-between"><span className="text-sm">Theme</span>
          <button onClick={toggle} className="btn-ghost">{theme === "dark" ? "Switch to light" : "Switch to dark"}</button>
        </div>
      </div>
      <div className="card-pad"><h3 className="mb-3 text-sm font-semibold">System</h3>
        <ul className="space-y-1 text-sm text-slate-500 dark:text-slate-400">
          <li>API base: {import.meta.env.VITE_API_BASE_URL || "/api/v1"}</li>
          <li>Backend: FastAPI + PostgreSQL + MQTT</li>
          <li>ML engine: scikit-learn, XGBoost, PyTorch/Keras, PyWavelets</li>
          <li>Firmware: ESP32 + INA219 + DS18B20</li>
        </ul>
      </div>
    </div>
  );
}
