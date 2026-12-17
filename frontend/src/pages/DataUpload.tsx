import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  Lock,
  Trash2,
  UploadCloud,
} from "lucide-react";
import PageHeader from "../components/PageHeader";
import { useToast } from "../components/ui/Toast";
import { useAuth } from "../context/AuthContext";
import { endpoints, extractApiError } from "../services/api";
import type { DatasetInfo } from "../types";

interface ClientPreview {
  headers: string[];
  rows: string[][];
  totalLines: number;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function sanitizeId(name: string): string {
  const stem = name.replace(/\.[^/.]+$/, "").toLowerCase().replace(/[^a-z0-9_-]+/g, "-").replace(/^-+|-+$/g, "");
  return (stem || "pv-dataset").slice(0, 48);
}

export default function DataUpload() {
  const [file, setFile] = useState<File | null>(null);
  const [datasetId, setDatasetId] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const [clientPreview, setClientPreview] = useState<ClientPreview | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [uploaded, setUploaded] = useState<DatasetInfo | null>(null);
  const [history, setHistory] = useState<DatasetInfo[]>([]);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const toast = useToast();
  const { token, isAuthenticated } = useAuth();

  const loadHistory = () => {
    endpoints.datasets().then((r) => setHistory(r.data)).catch(() => {});
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const selectFile = async (f: File | null) => {
    setErr("");
    setUploaded(null);
    setClientPreview(null);
    setFile(f);
    if (!f) return;

    const ext = f.name.split(".").pop()?.toLowerCase() || "";
    if (!["csv", "mat", "parquet"].includes(ext)) {
      setErr(`Unsupported file extension '.${ext}'. Please select a .csv, .mat, or .parquet file.`);
      return;
    }
    if (f.size === 0) {
      setErr("Selected file is empty (0 bytes).");
      return;
    }

    setDatasetId(sanitizeId(f.name) + "-" + String(Date.now()).slice(-4));

    if (ext === "csv") {
      try {
        const text = await f.slice(0, 65536).text();
        const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
        if (lines.length > 0) {
          const delim = lines[0].includes(";") && !lines[0].includes(",") ? ";" : lines[0].includes("\t") ? "\t" : ",";
          const headers = lines[0].split(delim).map((h) => h.trim().replace(/^"|"$/g, ""));
          const rows = lines.slice(1, 8).map((l) => l.split(delim).map((c) => c.trim().replace(/^"|"$/g, "")));
          setClientPreview({ headers, rows, totalLines: lines.length - 1 });
        }
      } catch {
        // non-fatal preview skip
      }
    }
  };

  const removeFile = () => {
    setFile(null);
    setClientPreview(null);
    setErr("");
    setProgress(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleUpload = async () => {
    if (!file || busy) return;
    if (!isAuthenticated || !token) {
      const msg = "Authentication required. Sign in with your engineer credentials to upload datasets.";
      setErr(msg);
      toast.error("Sign in required", msg);
      return;
    }
    if (!datasetId.trim() || !/^[a-zA-Z0-9_-]+$/.test(datasetId.trim())) {
      setErr("Dataset ID must contain only letters, numbers, '-' or '_'.");
      return;
    }
    setBusy(true);
    setErr("");
    setProgress(0);
    try {
      const res = await endpoints.uploadDataset(file, datasetId.trim(), (pct) => setProgress(pct));
      setUploaded(res.data);
      toast.success("Dataset uploaded & profiled", `${res.data.name} (${res.data.n_records} rows)`);
      loadHistory();
    } catch (e) {
      const msg = extractApiError(e, "Upload failed.");
      setErr(msg);
      toast.error("Upload failed", msg);
    } finally {
      setBusy(false);
      setProgress(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="Data Upload"
        subtitle="Upload photovoltaic electrical time-series CSV datasets for validation, profiling, and ML diagnostics"
        actions={
          <Link to="/datasets" className="btn-ghost text-xs">
            <Database size={14} /> View All Datasets
          </Link>
        }
      />

      {!token && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <Lock size={15} className="shrink-0 text-amber-700" />
            <span>
              Engineer authentication is required to persist uploaded datasets to the backend.
            </span>
          </div>
          <Link to="/login?next=/upload" className="btn !py-1.5 text-xs">
            Sign in to Upload
          </Link>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Upload Dropzone & Controls */}
        <div className="card-pad lg:col-span-2">
          <h3 className="mb-3 text-sm font-semibold text-charcoal-900">Select Dataset File</h3>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              selectFile(e.dataTransfer.files?.[0] || null);
            }}
            className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition ${
              dragOver
                ? "border-forest-600 bg-forest-50/70"
                : "border-ivory-400 bg-ivory-50 hover:border-forest-500"
            }`}
          >
            <div className="mb-3 grid h-12 w-12 place-items-center rounded-full bg-forest-50 text-forest-700">
              <UploadCloud size={24} />
            </div>
            <p className="text-sm font-semibold text-charcoal-900">
              Drag and drop your PV CSV dataset here
            </p>
            <p className="mt-1 text-xs text-charcoal-500">
              Supports CSV (auto-detects UTF-8/Latin-1 encoding and delimiter), MAT, or Parquet up to 25 MB
            </p>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,.mat,.parquet"
              className="hidden"
              onChange={(e) => selectFile(e.target.files?.[0] || null)}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="btn-ghost mt-4 text-xs"
            >
              Browse Files
            </button>
          </div>

          {file && (
            <div className="mt-4 rounded-xl border border-ivory-300 bg-ivory-50 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <FileSpreadsheet className="h-8 w-8 text-forest-700" />
                  <div>
                    <div className="text-sm font-semibold text-charcoal-900">{file.name}</div>
                    <div className="font-mono text-xs text-charcoal-500">
                      {formatBytes(file.size)} · {file.type || "text/csv"}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="btn-ghost !py-1.5 text-xs"
                  >
                    Replace
                  </button>
                  <button
                    type="button"
                    onClick={removeFile}
                    className="btn-danger !py-1.5 text-xs"
                  >
                    <Trash2 size={13} /> Remove
                  </button>
                </div>
              </div>

              <div className="mt-4 grid gap-3 sm:grid-cols-3">
                <div className="sm:col-span-2">
                  <label className="label">Dataset Identifier</label>
                  <input
                    value={datasetId}
                    onChange={(e) => setDatasetId(e.target.value)}
                    placeholder="e.g. site-01-july-faults"
                    className="input font-mono text-xs"
                  />
                </div>
                <div className="flex items-end">
                  <button
                    type="button"
                    onClick={handleUpload}
                    disabled={busy || !file}
                    className="btn w-full justify-center"
                  >
                    {busy ? "Uploading & Profiling…" : "Upload & Profile CSV"}
                  </button>
                </div>
              </div>

              {progress !== null && (
                <div className="mt-3">
                  <div className="mb-1 flex justify-between text-[11px] text-charcoal-500">
                    <span>Uploading payload…</span>
                    <span className="font-mono">{progress}%</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-ivory-300">
                    <div
                      className="h-full bg-forest-700 transition-all duration-200"
                      style={{ width: `${progress}%` }}
                    />
                  </div>
                </div>
              )}
            </div>
          )}

          {err && (
            <div className="mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700">
              <AlertCircle size={16} className="mt-0.5 shrink-0" />
              <span>{err}</span>
            </div>
          )}

          {uploaded && (
            <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
              <div className="flex items-center gap-2 font-semibold text-emerald-800">
                <CheckCircle2 size={16} />
                Upload Confirmed & Profiled: {uploaded.name}
              </div>
              <div className="mt-2 grid gap-2 sm:grid-cols-4">
                <div>
                  <span className="text-emerald-700">Rows:</span>{" "}
                  <strong className="font-mono">{uploaded.n_records}</strong>
                </div>
                <div>
                  <span className="text-emerald-700">Columns:</span>{" "}
                  <strong className="font-mono">{uploaded.quality_report?.n_columns ?? "—"}</strong>
                </div>
                <div>
                  <span className="text-emerald-700">PV Schema:</span>{" "}
                  <strong>{uploaded.quality_report?.schema_match ? "Matched" : "Non-PV"}</strong>
                </div>
                <div>
                  <span className="text-emerald-700">Quality:</span>{" "}
                  <strong className="uppercase">{uploaded.quality_report?.quality_status || "ok"}</strong>
                </div>
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <Link to="/datasets" className="btn !py-1.5 text-xs">
                  Inspect in Datasets
                </Link>
                <Link to="/preprocessing" className="btn-ghost !py-1.5 text-xs">
                  Run Preprocessing
                </Link>
                <Link to="/faults" className="btn-ghost !py-1.5 text-xs">
                  Run Fault Detection
                </Link>
              </div>
            </div>
          )}

          {/* Pre-upload local CSV preview */}
          {clientPreview && (
            <div className="mt-5">
              <div className="mb-2 flex items-center justify-between">
                <h4 className="text-xs font-semibold uppercase tracking-wide text-charcoal-500">
                  Pre-Upload Local Preview (first {clientPreview.rows.length} rows)
                </h4>
                <span className="font-mono text-[11px] text-charcoal-400">
                  {clientPreview.headers.length} columns detected
                </span>
              </div>
              <div className="overflow-x-auto rounded-lg border border-ivory-300">
                <table className="w-full text-left text-xs">
                  <thead className="bg-ivory-200 text-[11px] font-semibold text-charcoal-700">
                    <tr>
                      {clientPreview.headers.map((h, i) => (
                        <th key={i} className="whitespace-nowrap px-3 py-2">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {clientPreview.rows.map((r, ri) => (
                      <tr key={ri} className="border-t border-ivory-200 bg-white">
                        {clientPreview.headers.map((_, ci) => (
                          <td key={ci} className="whitespace-nowrap px-3 py-1.5 font-mono text-[11px] text-charcoal-700">
                            {r[ci] ?? "—"}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* Schema Requirements & Upload History */}
        <div className="space-y-5">
          <div className="card-pad">
            <h3 className="text-sm font-semibold text-charcoal-900">Expected PV Telemetry Columns</h3>
            <p className="mt-1 text-xs text-charcoal-500">
              Column names are automatically mapped and can be customized after upload.
            </p>
            <ul className="mt-3 space-y-2 text-xs">
              {[
                ["voltage", "V — DC string or module voltage"],
                ["current", "A — DC string or module current"],
                ["power", "W — Computed as V × I if omitted"],
                ["irradiance", "W/m² — Plane-of-array irradiance"],
                ["temperature", "°C — Module / cell temperature"],
                ["timestamp", "ISO-8601 or datetime string"],
                ["fault_label", "Optional ground-truth fault label"],
              ].map(([col, desc]) => (
                <li key={col} className="flex items-start gap-2">
                  <code className="rounded bg-forest-50 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-forest-700">
                    {col}
                  </code>
                  <span className="text-charcoal-500">{desc}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="card-pad">
            <h3 className="mb-3 text-sm font-semibold text-charcoal-900">Recent Upload History</h3>
            {history.length ? (
              <div className="space-y-2">
                {history.slice(0, 6).map((d) => (
                  <div key={d.dataset_id} className="flex items-center justify-between rounded-lg border border-ivory-200 bg-ivory-50 px-3 py-2 text-xs">
                    <div className="min-w-0">
                      <div className="truncate font-medium text-charcoal-900">{d.name}</div>
                      <div className="font-mono text-[11px] text-charcoal-400">
                        {d.n_records} rows · {d.dataset_id}
                      </div>
                    </div>
                    <span className={d.quality_report?.schema_match ? "badge-good" : "badge-warn"}>
                      {d.quality_report?.schema_match ? "PV" : "Unmapped"}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs text-charcoal-400">No datasets uploaded yet.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
