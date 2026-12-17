import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Cpu, Lock, Plus, RefreshCw } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import PageHeader from "../components/PageHeader";
import { EmptyState } from "../components/ui/EmptyState";
import { useToast } from "../components/ui/Toast";
import { useAuth } from "../context/AuthContext";
import { CHART_AXIS, CHART_COLORS, CHART_GRID, TOOLTIP_STYLE } from "../components/charts/ChartTooltip";
import { endpoints, extractApiError } from "../services/api";
import type { Device, Telemetry } from "../types";

export default function HardwareMonitoring() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [selectedDevice, setSelectedDevice] = useState("esp32-001");
  const [telemetry, setTelemetry] = useState<Telemetry[]>([]);
  const [regForm, setRegForm] = useState({ device_id: "esp32-001", site_id: "site-001", firmware_version: "0.1.0" });
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const { isAuthenticated: token } = useAuth();

  const load = async (devId = selectedDevice) => {
    try {
      const devRes = await endpoints.devices();
      const list: Device[] = devRes.data || [];
      setDevices(list);
      const target = list.some((d) => d.device_id === devId) ? devId : list[0]?.device_id || devId;
      if (target) {
        setSelectedDevice(target);
        const telRes = await endpoints.telemetryHistory(target, 1440, 200);
        setTelemetry(telRes.data || []);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    load();
    const id = setInterval(() => load(selectedDevice), 10000);
    return () => clearInterval(id);
  }, [selectedDevice]);

  const registerDevice = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await endpoints.registerDevice(regForm);
      toast.success("Device registered", `${regForm.device_id} @ ${regForm.site_id}`);
      load(regForm.device_id);
    } catch (err) {
      toast.error("Registration failed", extractApiError(err));
    } finally {
      setBusy(false);
    }
  };

  const chart = telemetry.map((t) => ({
    time: new Date(t.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
    voltage: t.voltage,
    current: t.current,
    power: t.power,
    temperature: t.temperature,
    irradiance: t.irradiance,
  }));

  return (
    <div>
      <PageHeader
        title="Hardware / ESP32 Monitoring"
        subtitle="Manage ESP32 + INA219 + DS18B20 sensor nodes, MQTT topics, and live REST telemetry streams"
        actions={
          <button onClick={() => load()} className="btn-ghost text-xs">
            <RefreshCw size={14} /> Refresh
          </button>
        }
      />

      {!token && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <Lock size={15} className="text-amber-700" />
            <span>Sign in to register new ESP32 devices or push authenticated REST telemetry.</span>
          </div>
          <Link to="/login" className="btn !py-1.5 text-xs">Sign In</Link>
        </div>
      )}

      <div className="mb-6 grid gap-5 lg:grid-cols-3">
        {/* Register Device */}
        <form onSubmit={registerDevice} className="card-pad space-y-3">
          <h3 className="text-sm font-semibold text-charcoal-900">Register ESP32 Node</h3>
          <div>
            <label className="label">Device ID</label>
            <input
              value={regForm.device_id}
              onChange={(e) => setRegForm({ ...regForm, device_id: e.target.value })}
              className="input font-mono text-xs"
            />
          </div>
          <div>
            <label className="label">Site ID</label>
            <input
              value={regForm.site_id}
              onChange={(e) => setRegForm({ ...regForm, site_id: e.target.value })}
              className="input font-mono text-xs"
            />
          </div>
          <div>
            <label className="label">Firmware Version</label>
            <input
              value={regForm.firmware_version}
              onChange={(e) => setRegForm({ ...regForm, firmware_version: e.target.value })}
              className="input font-mono text-xs"
            />
          </div>
          <button type="submit" disabled={busy} className="btn w-full justify-center text-xs">
            <Plus size={14} /> Register Device
          </button>
          <div className="rounded-lg bg-ivory-100 p-2.5 text-[11px] text-charcoal-500">
            MQTT topics: <code className="font-mono">pv/{"{site_id}"}/{"{device_id}"}/telemetry</code>. Serverless deployments accept REST ingestion via <code className="font-mono">POST /api/v1/telemetry/ingest</code>.
          </div>
        </form>

        {/* Registered Devices */}
        <div className="card-pad lg:col-span-2">
          <h3 className="mb-3 text-sm font-semibold text-charcoal-900">Registered Hardware Nodes</h3>
          {devices.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-ivory-300 text-[11px] uppercase text-charcoal-400">
                  <tr>
                    <th className="py-2">Device ID</th>
                    <th>Site</th>
                    <th>Type</th>
                    <th>Firmware</th>
                    <th>Status</th>
                    <th>Last Seen</th>
                  </tr>
                </thead>
                <tbody>
                  {devices.map((d) => (
                    <tr
                      key={d.device_id}
                      onClick={() => setSelectedDevice(d.device_id)}
                      className={`cursor-pointer border-b border-ivory-200 last:border-0 hover:bg-ivory-50 ${
                        selectedDevice === d.device_id ? "bg-forest-50/50" : ""
                      }`}
                    >
                      <td className="py-2.5 font-mono font-semibold text-charcoal-900">{d.device_id}</td>
                      <td className="font-mono">{d.site_id}</td>
                      <td>{d.device_type}</td>
                      <td className="font-mono">{d.firmware_version || "—"}</td>
                      <td>
                        <span className={d.is_online ? "badge-good" : "badge-muted"}>
                          {d.is_online ? "online" : "offline"}
                        </span>
                      </td>
                      <td className="text-charcoal-500">
                        {d.last_seen ? new Date(d.last_seen).toLocaleString() : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              icon={Cpu}
              title="No hardware devices registered"
              description="Register your ESP32 monitor node on the left or stream readings via REST / MQTT."
            />
          )}
        </div>
      </div>

      {/* Live Charts */}
      {chart.length > 0 ? (
        <div className="grid gap-5 lg:grid-cols-2">
          {[
            { k: "voltage", title: "Voltage vs Time (V)", color: CHART_COLORS.forest },
            { k: "current", title: "Current vs Time (A)", color: CHART_COLORS.teal },
            { k: "power", title: "Power vs Time (W)", color: CHART_COLORS.emerald },
            { k: "temperature", title: "Module Temperature vs Time (°C)", color: CHART_COLORS.amber },
            { k: "irradiance", title: "Plane-of-Array Irradiance vs Time (W/m²)", color: CHART_COLORS.slateBlue },
          ].map((s) => (
            <div key={s.k} className="card-pad">
              <h3 className="mb-3 text-sm font-semibold text-charcoal-900">
                {s.title} — <span className="font-mono text-xs text-charcoal-500">{selectedDevice}</span>
              </h3>
              <ResponsiveContainer width="100%" height={200}>
                <LineChart data={chart}>
                  <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} />
                  <XAxis dataKey="time" stroke={CHART_AXIS} fontSize={10} />
                  <YAxis stroke={CHART_AXIS} fontSize={11} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Line type="monotone" dataKey={s.k} stroke={s.color} strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ))}
        </div>
      ) : (
        <div className="card-pad">
          <EmptyState
            icon={Cpu}
            title={`No telemetry received for ${selectedDevice}`}
            description="Once the ESP32 firmware or REST client posts readings to /api/v1/telemetry/ingest, Voltage, Current, Power, Temperature, and Irradiance charts will stream here."
          />
        </div>
      )}
    </div>
  );
}
