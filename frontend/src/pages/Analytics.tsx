import { useEffect, useState } from "react";
import { LineChart, Line, XAxis, YAxis, ResponsiveContainer, Tooltip } from "recharts";
import PageHeader from "../components/PageHeader";
import { endpoints } from "../services/api";
import type { Telemetry } from "../types";

const DEMO: Telemetry[] = Array.from({ length: 60 }, (_, i) => {
  const v = 30 + 0.005 * (600 + 150 * Math.sin(i / 5));
  const i2 = 0.18 * (600 + 150 * Math.sin(i / 5)) / 1000 * 8;
  return { timestamp: new Date(Date.now() - (60 - i) * 60000).toISOString(), device_id: "esp32-001", site_id: "site-001", voltage: v, current: i2, power: v * i2, temperature: 28 + Math.sin(i / 6), irradiance: 600 + 150 * Math.sin(i / 5), source: "demo", data_quality: "good" };
});

export default function Analytics() {
  const [data, setData] = useState<Telemetry[]>(DEMO);
  const [source, setSource] = useState<"backend" | "demo">("demo");

  useEffect(() => { endpoints.telemetryHistory("esp32-001", 1440).then((r) => { if (r.data.length) { setData(r.data); setSource("backend"); } }).catch(() => setSource("demo")); }, []);

  const chart = data.map((t, i) => ({ t: i, power: t.power, voltage: t.voltage, current: t.current, temperature: t.temperature }));

  return (
    <div>
      <PageHeader title="Historical Analytics" subtitle={`Source: ${source} — up to 24h`} />
      <div className="grid gap-4 lg:grid-cols-2">
        {[{ k: "power", c: "#10b981", t: "Power (W)" }, { k: "voltage", c: "#3b82f6", t: "Voltage (V)" }, { k: "current", c: "#14b8a6", t: "Current (A)" }, { k: "temperature", c: "#f59e0b", t: "Temperature (°C)" }].map((s) => (
          <div key={s.k} className="card-pad"><h3 className="mb-3 text-sm font-semibold">{s.t}</h3>
            <ResponsiveContainer width="100%" height={180}><LineChart data={chart}><XAxis dataKey="t" stroke="#94a3b8" fontSize={11} /><YAxis stroke="#94a3b8" fontSize={11} /><Tooltip contentStyle={{ background: "#0f1e3a", border: "none", borderRadius: 8, color: "#fff" }} /><Line dataKey={s.k} stroke={s.c} strokeWidth={2} dot={false} /></LineChart></ResponsiveContainer>
          </div>
        ))}
      </div>
    </div>
  );
}
