import { useEffect, useState } from "react";
import PageHeader from "../components/PageHeader";
import { endpoints } from "../services/api";
import type { Device } from "../types";

export default function Sites() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [source, setSource] = useState<"backend" | "demo">("demo");

  useEffect(() => { endpoints.devices().then((r) => { setDevices(r.data); setSource("backend"); }).catch(() => setSource("demo")); }, []);

  const sites = devices.reduce<Record<string, Device[]>>((acc, d) => { (acc[d.site_id] = acc[d.site_id] || []).push(d); return acc; }, {});

  return (
    <div>
      <PageHeader title="Solar Site Management" subtitle={`Source: ${source}`} />
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {Object.entries(sites).length ? Object.entries(sites).map(([sid, devs]) => (
          <div key={sid} className="card-pad">
            <div className="flex items-center justify-between"><h3 className="font-semibold">{sid}</h3><span className="badge bg-electric/10 text-electric">{devs.length} devices</span></div>
            <ul className="mt-3 space-y-1 text-sm">{devs.map((d) => (
              <li key={d.device_id} className="flex items-center justify-between"><span className="text-slate-600 dark:text-slate-300">{d.device_id}</span><span className={`badge ${d.is_online ? "bg-signal/10 text-signal" : "bg-slate-200 text-slate-500"}`}>{d.is_online ? "online" : "offline"}</span></li>
            ))}</ul>
          </div>
        )) : <div className="card-pad text-sm text-slate-400">No sites. Register a device to create a site.</div>}
      </div>
    </div>
  );
}
