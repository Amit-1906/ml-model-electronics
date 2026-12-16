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

// Turn any backend/network error into a clear message.
function extractErr(e: unknown): string {
  const resp = (e as { response?: { status?: number; data?: { detail?: unknown } } }).response;
  const detail = resp?.data?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length)
    return detail.map((d: { msg?: string }) => d?.msg || "").filter(Boolean).join("; ") || "Invalid input.";
  const status = resp?.status;
  if (status === 401) return "Sign in required to upload datasets.";
  if (status === 409) return "Dataset ID already exists.";
  if (status === 400) return "The file was rejected by the backend (invalid CSV or type).";
  if (status === 413) return "File too large.";
  if (status && status >= 500) return `Upload failed: server error (${status}).`;
  if (!resp) return "Upload failed: cannot reach server.";
  return "Upload failed.";
}

type Msg = { kind: "ok" | "err"; text: string } | null;

export default function Datasets() {
  const [datasets, setDatasets] = useState<DatasetInfo[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [id, setId] = useState("uploaded");
  const [msg, setMsg] = useState<Msg>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => endpoints.datasets().then((r) => setDatasets(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);

  const upload = async () => {
    if (!file || busy) return;
    setBusy(true);
    setMsg(null);
    setProgress(0);
    try {
      const r = await endpoints.uploadDataset(file, id, (pct) => setProgress(pct));
      const qr = r.data.quality_report as Record<string, unknown> | null;
      const hash = (qr?.file_hash_sha256 as string | undefined)?.slice(0, 12) || "—";
      const rows = r.data.n_records;
      const match = qr?.schema_match ? "PV schema ✓" : qr?.schema_match === false ? "non-PV" : "";
      setMsg({ kind: "ok", text: `Uploaded ${r.data.name} — ${rows} rows, sha256:${hash}… ${match}`.trim() });
      setFile(null);
      setProgress(null);
      load(); // refresh Registered Datasets automatically
    } catch (e: unknown) {
      setMsg({ kind: "err", text: extractErr(e) });
      setProgress(null);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHeader title="Dataset Laboratory" subtitle="Authentic research datasets + upload + provenance" />
      <div className="card-pad mb-4">
        <h3 className="mb-3 text-sm font-semibold">Upload dataset file</h3>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="mb-1 block text-xs text-slate-400">Dataset ID</label>
            <input value={id} onChange={(e) => setId(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-navy-700 dark:bg-navy-800 dark:text-white" />
          </div>
          <input type="file" accept=".csv,.mat,.parquet,.xlsx"
            onChange={(e) => { setFile(e.target.files?.[0] || null); setMsg(null); }}
            className="text-sm text-slate-500" />
          <button className="btn" onClick={upload} disabled={!file || busy}>
            {busy ? "Uploading…" : "Upload"}
          </button>
        </div>
        {progress !== null && (
          <div className="mt-3 h-2 w-full max-w-sm overflow-hidden rounded-full bg-slate-200 dark:bg-navy-800">
            <div className="h-full bg-electric transition-all" style={{ width: `${progress}%` }} />
          </div>
        )}
        {msg && (
          <div className={`mt-3 text-xs ${msg.kind === "ok" ? "text-signal" : "text-red-400"}`}>{msg.text}</div>
        )}
        <p className="mt-2 text-xs text-slate-400">Allowed: .csv, .mat, .parquet, .xlsx. CSVs are validated (encoding, headers, rows) and a SHA-256 hash + PV-schema check are recorded. Duplicate IDs are rejected.</p>
      </div>

      <div className="card-pad mb-4">
        <h3 className="mb-3 text-sm font-semibold">Known research sources</h3>
        <table className="w-full text-left text-sm">
          <thead className="text-xs uppercase text-slate-400">
            <tr><th className="py-2">Dataset</th><th>License</th><th>URL</th></tr>
          </thead>
          <tbody>
            {KNOWN_SOURCES.map((s) => (
              <tr key={s.id} className="border-t border-slate-100 dark:border-navy-800">
                <td className="py-2">{s.name}</td>
                <td><span className="badge bg-teal/10 text-teal">{s.license}</span></td>
                <td><a href={s.url} target="_blank" rel="noreferrer" className="text-xs text-electric hover:underline">{s.url}</a></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card-pad">
        <h3 className="mb-3 text-sm font-semibold">Registered datasets</h3>
        {datasets.length ? (
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-400">
              <tr><th className="py-2">ID</th><th>Name</th><th>Source</th><th>Rows</th><th>Schema</th><th>SHA-256</th></tr>
            </thead>
            <tbody>
              {datasets.map((d) => {
                const qr = d.quality_report as Record<string, unknown> | null;
                const hash = (qr?.file_hash_sha256 as string | undefined)?.slice(0, 10) || "—";
                const match = qr?.schema_match === true ? "PV ✓" : qr?.schema_match === false ? "non-PV" : "—";
                return (
                  <tr key={d.dataset_id} className="border-t border-slate-100 dark:border-navy-800">
                    <td className="py-2">{d.dataset_id}</td>
                    <td>{d.name}</td>
                    <td>{d.measurement_source}</td>
                <td>{d.n_records}</td>
                <td><span className={`badge ${qr?.schema_match ? "bg-signal/10 text-signal" : "bg-slate-200 text-slate-500"}`}>{match}</span></td>
                <td className="font-mono text-[11px] text-slate-400">{hash}…</td>
              </tr>
                );
              })}
            </tbody>
          </table>
        ) : <div className="text-sm text-slate-400">No datasets registered yet.</div>}
      </div>
    </div>
  );
}
