import { useEffect, useState } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, ResponsiveContainer, Tooltip, Legend } from "recharts";
import PageHeader from "../components/PageHeader";
import { endpoints } from "../services/api";
import type { Telemetry } from "../types";

const DEMO: Telemetry[] = Array.from({ length: 40 }, (_, i) => {
  const v = 30 + 0.005 * (600 + 150 * Math.sin(i / 5));
  const i2 = 0.18 * (600 + 150 * Math.sin(i / 5)) / 1000 * 8;
  return { timestamp: new Date(Date.now() - (40 - i) * 5000).toISOString(), device_id: "esp32-001", site_id: "site-001", voltage: v, current: i2, power: 0, temperature: 28 + Math.sin(i / 6), irradiance: 600 + 150 * Math.sin(i / 5), source: "demo", data_quality: "good" };
}).map((t) => ({ ...t, power: (t.voltage ?? 0) * (t.current ?? 0) }));

export default function LiveMonitoring() {
  const [data, setData] = useState<Telemetry[]>(DEMO);
  const [device, setDevice] = useState("esp32-001");
  const [source, setSource] = useState<"backend" | "demo">("demo");

  useEffect(() => {
    const load = () => endpoints.telemetryHistory(device, 60).then((r) => { if (r.data.length) { setData(r.data); setSource("backend"); } }).catch(() => setSource("demo"));
    load(); const id = setInterval(load, 5000); return () => clearInterval(id);
  }, [device]);

  const chart = data.map((t, i) => ({ t: i, V: t.voltage, I: t.current, P: t.power, T: t.temperature, G: t.irradiance }));

  return (
    <div>
      <PageHeader title="Live Electrical Monitoring" subtitle={`Source: ${source === "backend" ? "backend telemetry" : "demo data (no live readings)"}`} />
      <div className="mb-4 flex items-center gap-3">
        <label className="text-xs text-slate-500">Device</label>
        <input value={device} onChange={(e) => setDevice(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white" />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Signal title="Voltage (V)" data={chart} keyName="V" color="#3b82f6" />
        <Signal title="Current (A)" data={chart} keyName="I" color="#14b8a6" />
        <Signal title="Power (W)" data={chart} keyName="P" color="#10b981" />
        <Signal title="Temperature (°C)" data={chart} keyName="T" color="#f59e0b" />
      </div>
      <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-500">
        <span>Latest reading: {data.at(-1)?.timestamp ?? "—"}</span>
        <span>Data quality: {data.at(-1)?.data_quality ?? "—"}</span>
        <span>Sensor connectivity: {source === "backend" ? "connected" : "simulated"}</span>
      </div>
    </div>
  );
}

function Signal({ title, data, keyName, color }: { title: string; data: Record<string, number>[]; keyName: string; color: string }) {
  return (
    <div className="card-pad">
      <h3 className="mb-3 text-sm font-semibold">{title}</h3>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={data}><CartesianGrid strokeDasharray="3 3" stroke="#1e3a5f" opacity={0.2} />
          <XAxis dataKey="t" stroke="#94a3b8" fontSize={11} /><YAxis stroke="#94a3b8" fontSize={11} />
          <Tooltip contentStyle={{ background: "#0f1e3a", border: "none", borderRadius: 8, color: "#fff" }} /><Legend />
          <Line dataKey={keyName} stroke={color} strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
