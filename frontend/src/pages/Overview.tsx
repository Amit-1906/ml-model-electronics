import { useEffect, useState } from "react";
import { LineChart, Line, XAxis, YAxis, ResponsiveContainer, Tooltip } from "recharts";
import PageHeader from "../components/PageHeader";
import StatCard from "../components/StatCard";
import { endpoints } from "../services/api";
import type { AnalyticsOverview, Telemetry } from "../types";

const DEMO_SERIES = Array.from({ length: 30 }, (_, i) => ({
  t: i, power: 120 + 40 * Math.sin(i / 4) + (Math.random() - 0.5) * 10,
  irradiance: 600 + 150 * Math.sin(i / 5),
}));

export default function Overview() {
  const [ov, setOv] = useState<AnalyticsOverview | null>(null);
  const [series, setSeries] = useState(DEMO_SERIES);
  const [source, setSource] = useState<"backend" | "demo">("demo");

  useEffect(() => {
    endpoints.analytics().then((r) => { setOv(r.data); setSource("backend"); }).catch(() => setSource("demo"));
    endpoints.telemetryHistory("esp32-001", 120).then((r) => {
      const d: Telemetry[] = r.data;
      if (d.length) setSeries(d.map((t, i) => ({ t: i, power: t.power ?? 0, irradiance: t.irradiance ?? 0 })));
    }).catch(() => {});
  }, []);

  return (
    <div>
      <PageHeader title="Overview Dashboard" subtitle={source === "backend" ? "Backend-derived analytics" : "Demo data — connect backend for live values"} />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Solar Sites" value={ov?.total_sites ?? "—"} accent="text-electric" />
        <StatCard label="Connected Devices" value={ov?.connected_devices ?? "—"} accent="text-teal" />
        <StatCard label="Current Power" value={ov?.current_power?.toFixed(1) ?? DEMO_SERIES.at(-1)?.power.toFixed(1)} unit="W" accent="text-signal" />
        <StatCard label="Active Faults" value={ov?.active_fault_events ?? 0} accent="text-amber-500" />
        <StatCard label="Voltage" value={ov?.current_voltage?.toFixed(2) ?? "—"} unit="V" />
        <StatCard label="Current" value={ov?.current_current?.toFixed(3) ?? "—"} unit="A" />
        <StatCard label="Temperature" value={ov?.current_temperature?.toFixed(1) ?? "—"} unit="°C" />
        <StatCard label="Irradiance" value={ov?.current_irradiance?.toFixed(0) ?? "—"} unit="W/m²" />
      </div>
      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <div className="card-pad">
          <div className="mb-3 flex items-center justify-between"><h3 className="text-sm font-semibold">Power Output</h3><span className="badge bg-electric/10 text-electric">{source}</span></div>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={series}><XAxis dataKey="t" stroke="#94a3b8" fontSize={11} /><YAxis stroke="#94a3b8" fontSize={11} />
              <Tooltip contentStyle={{ background: "#0f1e3a", border: "none", borderRadius: 8, color: "#fff" }} />
              <Line type="monotone" dataKey="power" stroke="#3b82f6" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="card-pad">
          <div className="mb-3 flex items-center justify-between"><h3 className="text-sm font-semibold">Irradiance</h3><span className="badge bg-teal/10 text-teal">W/m²</span></div>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={series}><XAxis dataKey="t" stroke="#94a3b8" fontSize={11} /><YAxis stroke="#94a3b8" fontSize={11} />
              <Tooltip contentStyle={{ background: "#0f1e3a", border: "none", borderRadius: 8, color: "#fff" }} />
              <Line type="monotone" dataKey="irradiance" stroke="#14b8a6" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
