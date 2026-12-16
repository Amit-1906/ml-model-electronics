import { useEffect, useState } from "react";
import PageHeader from "../components/PageHeader";
import { endpoints } from "../services/api";
import type { Device } from "../types";

export default function Devices() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [form, setForm] = useState({ device_id: "esp32-001", site_id: "site-001" });
  const [msg, setMsg] = useState("");

  const load = () => endpoints.devices().then((r) => setDevices(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);

  const register = async () => {
    try { await endpoints.registerDevice(form); setMsg(`Registered ${form.device_id}`); load(); }
    catch (e: unknown) { setMsg((e as { response?: { data?: { detail?: string } } }).response?.data?.detail || "Failed"); }
  };

  return (
    <div>
      <PageHeader title="Device Management" subtitle="Register ESP32 monitoring devices" />
      <div className="card-pad mb-4">
        <div className="flex flex-wrap items-end gap-3">
          <div><label className="mb-1 block text-xs text-slate-400">Device ID</label>
            <input value={form.device_id} onChange={(e) => setForm({ ...form, device_id: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white" /></div>
          <div><label className="mb-1 block text-xs text-slate-400">Site ID</label>
            <input value={form.site_id} onChange={(e) => setForm({ ...form, site_id: e.target.value })} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white" /></div>
          <button className="btn" onClick={register}>Register</button>
          {msg && <span className="text-xs text-slate-400">{msg}</span>}
        </div>
      </div>
      <div className="card-pad">
        <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-slate-400"><tr><th className="py-2">Device</th><th>Site</th><th>Type</th><th>Firmware</th><th>Status</th><th>Last seen</th></tr></thead>
          <tbody>
            {devices.length ? devices.map((d) => (
              <tr key={d.device_id} className="border-t border-slate-100 dark:border-navy-800"><td className="py-2">{d.device_id}</td><td>{d.site_id}</td><td>{d.device_type}</td><td>{d.firmware_version || "—"}</td><td>{d.is_online ? "online" : "offline"}</td><td className="text-xs text-slate-400">{d.last_seen ? new Date(d.last_seen).toLocaleString() : "—"}</td></tr>
            )) : <tr><td colSpan={6} className="py-4 text-center text-slate-400">No devices registered.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
