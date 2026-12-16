import { useEffect, useState } from "react";
import PageHeader from "../components/PageHeader";
import { endpoints } from "../services/api";
import type { DatasetInfo } from "../types";

const KNOWN_SOURCES = [
  { id: "gpvs-faults", name: "GPVS-Faults (Mendeley)", url: "https://data.mendeley.com/datasets/n76t439f65/1", license: "CC BY 4.0" },
  { id: "fhc-twin-plant", name: "FHC Twin-Plant PV Anomaly (Zenodo)", url: "https://data.niaid.nih.gov/resources?id=zenodo_18979876", license: "CC BY 4.0" },
  { id: "tecnalia-pv-failure", name: "TECNALIA PV Failure Benchmark", url: "https://www.indatlas.com/datasets/tecnalia-pv-failure-benchmark/", license: "CC BY 4.0" },
  { id: "nrel-pvdaq", name: "NREL PVDAQ (data.gov)", url: "https://catalog.data.gov/dataset/photovoltaic-data-acquisition-pvdaq-public-datasets", license: "Public domain" },
  { id: "synthetic-pv-dev", name: "Synthetic PV (development)", url: "(local generator)", license: "Project MIT" },
];

export default function Datasets() {
  const [datasets, setDatasets] = useState<DatasetInfo[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [id, setId] = useState("uploaded");
  const [msg, setMsg] = useState("");

  const load = () => endpoints.datasets().then((r) => setDatasets(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);

  const upload = async () => {
    if (!file) return;
    try { await endpoints.uploadDataset(file, id); setMsg(`Uploaded ${file.name}`); load(); }
    catch (e: unknown) { setMsg((e as { response?: { data?: { detail?: string } } }).response?.data?.detail || "Upload failed"); }
  };

  return (
    <div>
      <PageHeader title="Dataset Laboratory" subtitle="Authentic research datasets + upload + provenance" />
      <div className="card-pad mb-4"><h3 className="mb-3 text-sm font-semibold">Upload dataset file</h3>
        <div className="flex flex-wrap items-end gap-3">
          <div><label className="mb-1 block text-xs text-slate-400">Dataset ID</label>
            <input value={id} onChange={(e) => setId(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white" /></div>
          <input type="file" accept=".csv,.mat,.parquet,.xlsx" onChange={(e) => setFile(e.target.files?.[0] || null)} className="text-sm text-slate-500" />
          <button className="btn" onClick={upload} disabled={!file}>Upload</button>
          {msg && <span className="text-xs text-slate-400">{msg}</span>}
        </div>
        <p className="mt-2 text-xs text-slate-400">Allowed: .csv, .mat, .parquet, .xlsx. Arbitrary executable uploads are rejected.</p>
      </div>
      <div className="card-pad mb-4"><h3 className="mb-3 text-sm font-semibold">Known research sources</h3>
        <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-slate-400"><tr><th className="py-2">Dataset</th><th>License</th><th>URL</th></tr></thead>
          <tbody>{KNOWN_SOURCES.map((s) => (
            <tr key={s.id} className="border-t border-slate-100 dark:border-navy-800"><td className="py-2">{s.name}</td><td><span className="badge bg-teal/10 text-teal">{s.license}</span></td><td><a href={s.url} target="_blank" rel="noreferrer" className="text-xs text-electric hover:underline">{s.url}</a></td></tr>
          ))}</tbody>
        </table>
      </div>
      <div className="card-pad"><h3 className="mb-3 text-sm font-semibold">Registered datasets</h3>
        {datasets.length ? (
          <table className="w-full text-left text-sm"><thead className="text-xs uppercase text-slate-400"><tr><th className="py-2">ID</th><th>Name</th><th>Source</th><th>Records</th></tr></thead>
            <tbody>{datasets.map((d) => (<tr key={d.dataset_id} className="border-t border-slate-100 dark:border-navy-800"><td className="py-2">{d.dataset_id}</td><td>{d.name}</td><td>{d.measurement_source}</td><td>{d.n_records}</td></tr>))}</tbody>
          </table>
        ) : <div className="text-sm text-slate-400">No datasets registered yet.</div>}
      </div>
    </div>
  );
}
