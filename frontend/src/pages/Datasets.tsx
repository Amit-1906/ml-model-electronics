import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Activity,
  Database,
  Download,
  ExternalLink,
  Eye,
  FileSearch,
  RefreshCw,
  Sliders,
  Trash2,
  UploadCloud,
} from "lucide-react";
import PageHeader from "../components/PageHeader";
import { ConfirmDialog, Modal } from "../components/ui/Modal";
import { EmptyState, Skeleton } from "../components/ui/EmptyState";
import { useToast } from "../components/ui/Toast";
import { endpoints, extractApiError } from "../services/api";
import type { DatasetInfo, DatasetPreview } from "../types";

const KNOWN_SOURCES = [
  { id: "gpvs-faults", name: "GPVS-Faults (Mendeley)", url: "https://data.mendeley.com/datasets/n76t439f65/1", license: "CC BY 4.0" },
  { id: "fhc-twin-plant", name: "FHC Twin-Plant PV Anomaly (Zenodo)", url: "https://data.niaid.nih.gov/resources?id=zenodo_18979876", license: "CC BY 4.0" },
  { id: "tecnalia-pv-failure", name: "TECNALIA PV Failure Benchmark", url: "https://www.indatlas.com/datasets/tecnalia-pv-failure-benchmark/", license: "CC BY 4.0" },
  { id: "nrel-pvdaq", name: "NREL PVDAQ (data.gov)", url: "https://catalog.data.gov/dataset/photovoltaic-data-acquisition-pvdaq-public-datasets", license: "Public domain" },
  { id: "synthetic-pv-dev", name: "Synthetic PV (development)", url: "(local generator)", license: "Project MIT" },
];

const CANONICAL_FIELDS = [
  "timestamp",
  "voltage",
  "current",
  "power",
  "temperature",
  "irradiance",
  "fault_label",
  "experiment_id",
];

function formatBytes(bytes?: number): string {
  if (!bytes) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function Datasets() {
  const [datasets, setDatasets] = useState<DatasetInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [preview, setPreview] = useState<DatasetPreview | null>(null);
  const [previewBusy, setPreviewBusy] = useState(false);
  const [detailTarget, setDetailTarget] = useState<DatasetInfo | null>(null);
  const [mapTarget, setMapTarget] = useState<DatasetInfo | null>(null);
  const [mappingDraft, setMappingDraft] = useState<Record<string, string>>({});
  const [deleteTarget, setDeleteTarget] = useState<DatasetInfo | null>(null);
  const [deleting, setDeleting] = useState(false);
  const navigate = useNavigate();
  const toast = useToast();

  const load = async () => {
    setLoading(true);
    setErr("");
    try {
      const r = await endpoints.datasets();
      setDatasets(r.data);
    } catch (e) {
      setErr(extractApiError(e, "Failed to load datasets."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const openPreview = async (ds: DatasetInfo) => {
    setPreviewBusy(true);
    try {
      const r = await endpoints.previewDataset(ds.dataset_id, 50, 0);
      setPreview(r.data);
    } catch (e) {
      toast.error("Preview unavailable", extractApiError(e));
    } finally {
      setPreviewBusy(false);
    }
  };

  const openMapping = (ds: DatasetInfo) => {
    const existing = ds.quality_report?.column_mapping || {};
    const draft: Record<string, string> = {};
    for (const f of CANONICAL_FIELDS) {
      draft[f] = existing[f] || "";
    }
    setMappingDraft(draft);
    setMapTarget(ds);
  };

  const saveMapping = async () => {
    if (!mapTarget) return;
    const clean: Record<string, string | null> = {};
    for (const f of CANONICAL_FIELDS) {
      clean[f] = mappingDraft[f] ? mappingDraft[f] : null;
    }
    try {
      await endpoints.updateDatasetMapping(mapTarget.dataset_id, clean);
      toast.success("Column mapping saved", `Re-profiled ${mapTarget.dataset_id}`);
      setMapTarget(null);
      load();
    } catch (e) {
      toast.error("Could not update mapping", extractApiError(e));
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await endpoints.deleteDataset(deleteTarget.dataset_id);
      toast.success("Dataset deleted", deleteTarget.name);
      setDeleteTarget(null);
      load();
    } catch (e) {
      toast.error("Delete failed", extractApiError(e));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Datasets"
        subtitle="Manage uploaded CSV datasets, inspect data quality profiles, preview rows, and launch analysis"
        actions={
          <>
            <button onClick={load} className="btn-ghost" disabled={loading}>
              <RefreshCw size={14} className={loading ? "animate-spin" : ""} /> Refresh
            </button>
            <Link to="/upload" className="btn">
              <UploadCloud size={15} /> Upload CSV
            </Link>
          </>
        }
      />

      {err && (
        <div className="mb-5 flex items-center justify-between rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <span>{err}</span>
          <button onClick={load} className="btn-ghost !py-1 text-xs">
            Retry
          </button>
        </div>
      )}

      {/* Registered Datasets Table */}
      <div className="card-pad mb-6">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-charcoal-900">Registered Datasets</h3>
            <p className="text-xs text-charcoal-500">
              {datasets.length} dataset{datasets.length === 1 ? "" : "s"} registered in database
            </p>
          </div>
        </div>

        {loading ? (
          <div className="space-y-2">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : datasets.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-ivory-300 text-[11px] uppercase tracking-wide text-charcoal-400">
                <tr>
                  <th className="py-2.5 pr-3">Dataset</th>
                  <th className="pr-3">Uploaded</th>
                  <th className="pr-3">Rows × Cols</th>
                  <th className="pr-3">Size</th>
                  <th className="pr-3">Quality</th>
                  <th className="pr-3">Labels</th>
                  <th className="pr-3">Status</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {datasets.map((d) => {
                  const qr = d.quality_report;
                  const qStatus = qr?.quality_status || (qr?.schema_match ? "good" : "warn");
                  const labels = qr?.available_labels ? Object.keys(qr.available_labels) : [];
                  return (
                    <tr key={d.dataset_id} className="border-b border-ivory-200 last:border-0 hover:bg-ivory-50/70">
                      <td className="py-3 pr-3">
                        <div className="font-semibold text-charcoal-900">{d.name}</div>
                        <div className="font-mono text-[11px] text-charcoal-400">{d.dataset_id}</div>
                      </td>
                      <td className="pr-3 text-charcoal-500">
                        {d.created_at ? new Date(d.created_at).toLocaleDateString() : "—"}
                      </td>
                      <td className="pr-3 font-mono tabular-nums text-charcoal-700">
                        {d.n_records.toLocaleString()} × {qr?.n_columns ?? "—"}
                      </td>
                      <td className="pr-3 font-mono tabular-nums text-charcoal-500">
                        {formatBytes(qr?.file_size_bytes)}
                      </td>
                      <td className="pr-3">
                        <span
                          className={
                            qStatus === "good"
                              ? "badge-good"
                              : qStatus === "bad"
                              ? "badge-crit"
                              : "badge-warn"
                          }
                        >
                          {qStatus}
                        </span>
                      </td>
                      <td className="pr-3">
                        {labels.length > 0 ? (
                          <span className="badge-info">{labels.length} classes</span>
                        ) : (
                          <span className="text-charcoal-400">Unlabelled</span>
                        )}
                      </td>
                      <td className="pr-3">
                        <span className="badge-muted">{qr?.processing_status || "stored"}</span>
                      </td>
                      <td className="py-2 text-right">
                        <div className="inline-flex flex-wrap justify-end gap-1">
                          <button
                            onClick={() => openPreview(d)}
                            disabled={previewBusy}
                            className="btn-ghost !px-2 !py-1 text-[11px]"
                            title="Preview rows"
                          >
                            <Eye size={13} /> Preview
                          </button>
                          <button
                            onClick={() => navigate(`/faults?dataset=${encodeURIComponent(d.dataset_id)}`)}
                            className="btn-ghost !px-2 !py-1 text-[11px] text-forest-700"
                            title="Analyze with ML model"
                          >
                            <Activity size={13} /> Analyze
                          </button>
                          <button
                            onClick={() => openMapping(d)}
                            className="btn-ghost !px-2 !py-1 text-[11px]"
                            title="Configure column mapping"
                          >
                            <Sliders size={13} /> Map
                          </button>
                          <button
                            onClick={() => setDetailTarget(d)}
                            className="btn-ghost !px-2 !py-1 text-[11px]"
                            title="View processing & quality details"
                          >
                            <FileSearch size={13} /> Details
                          </button>
                          <a
                            href={endpoints.downloadDatasetUrl(d.dataset_id)}
                            className="btn-ghost !px-2 !py-1 text-[11px]"
                            title="Download CSV"
                          >
                            <Download size={13} />
                          </a>
                          <button
                            onClick={() => setDeleteTarget(d)}
                            className="btn-danger !px-2 !py-1 text-[11px]"
                            title="Delete dataset"
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={Database}
            title="No datasets uploaded yet"
            description="Upload a CSV containing PV electrical measurements (voltage, current, power, irradiance, temperature) to profile data quality, preprocess signals, and run ML fault detection."
            action={
              <Link to="/upload" className="btn text-xs">
                <UploadCloud size={14} /> Upload First CSV Dataset
              </Link>
            }
          />
        )}
      </div>

      {/* Authentic Research Dataset Sources */}
      <div className="card-pad">
        <h3 className="mb-1 text-sm font-semibold text-charcoal-900">
          Supported Authentic Research Benchmarks
        </h3>
        <p className="mb-4 text-xs text-charcoal-500">
          Download official PV fault benchmark files from their original repositories and upload or load them via CLI.
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-ivory-300 text-[11px] uppercase text-charcoal-400">
              <tr>
                <th className="py-2">Benchmark</th>
                <th>Loader ID</th>
                <th>License</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              {KNOWN_SOURCES.map((s) => (
                <tr key={s.id} className="border-b border-ivory-200 last:border-0">
                  <td className="py-2.5 font-medium text-charcoal-900">{s.name}</td>
                  <td className="font-mono text-forest-700">{s.id}</td>
                  <td>
                    <span className="badge-info">{s.license}</span>
                  </td>
                  <td>
                    {s.url.startsWith("http") ? (
                      <a
                        href={s.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-slateb-600 hover:underline"
                      >
                        Open source <ExternalLink size={11} />
                      </a>
                    ) : (
                      <span className="text-charcoal-400">{s.url}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Preview Modal */}
      <Modal
        open={!!preview}
        onClose={() => setPreview(null)}
        title={preview ? `Dataset Preview: ${preview.name}` : ""}
        subtitle={
          preview
            ? `Showing ${preview.rows.length} of ${preview.total_rows.toLocaleString()} rows · ${preview.columns.length} columns`
            : ""
        }
        maxWidth="max-w-5xl"
      >
        {preview && (
          <div className="overflow-x-auto rounded-lg border border-ivory-300">
            <table className="w-full text-left text-xs">
              <thead className="bg-ivory-200 text-[11px] font-semibold text-charcoal-700">
                <tr>
                  {preview.columns.map((c) => (
                    <th key={c} className="whitespace-nowrap px-3 py-2">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.rows.map((row, i) => (
                  <tr key={i} className="border-t border-ivory-200">
                    {preview.columns.map((c) => (
                      <td key={c} className="whitespace-nowrap px-3 py-1.5 font-mono text-[11px] text-charcoal-700">
                        {row[c] === null || row[c] === undefined ? "—" : String(row[c])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Modal>

      {/* Processing & Quality Profile Modal */}
      <Modal
        open={!!detailTarget}
        onClose={() => setDetailTarget(null)}
        title={detailTarget ? `Quality & Processing Profile: ${detailTarget.name}` : ""}
        subtitle={detailTarget ? `ID: ${detailTarget.dataset_id}` : ""}
      >
        {detailTarget && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg bg-ivory-100 p-3">
                <div className="text-charcoal-400">Encoding / Delim</div>
                <div className="mt-1 font-mono font-semibold">
                  {detailTarget.quality_report?.encoding || "—"} / "{detailTarget.quality_report?.delimiter || ","}"
                </div>
              </div>
              <div className="rounded-lg bg-ivory-100 p-3">
                <div className="text-charcoal-400">Missing Values</div>
                <div className="mt-1 font-mono font-semibold">
                  {detailTarget.quality_report?.total_missing ?? 0}
                </div>
              </div>
              <div className="rounded-lg bg-ivory-100 p-3">
                <div className="text-charcoal-400">Duplicate Rows</div>
                <div className="mt-1 font-mono font-semibold">
                  {detailTarget.quality_report?.n_duplicates ?? 0}
                </div>
              </div>
              <div className="rounded-lg bg-ivory-100 p-3">
                <div className="text-charcoal-400">Invalid Timestamps</div>
                <div className="mt-1 font-mono font-semibold">
                  {detailTarget.quality_report?.invalid_timestamps ?? 0}
                </div>
              </div>
            </div>

            {detailTarget.quality_report?.outliers_iqr &&
              Object.keys(detailTarget.quality_report.outliers_iqr).length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-amber-900">
                  <strong>IQR Outliers Flagged (retained, not deleted):</strong>{" "}
                  {Object.entries(detailTarget.quality_report.outliers_iqr)
                    .map(([k, v]) => `${k}: ${v}`)
                    .join(", ")}
                </div>
              )}

            {detailTarget.quality_report?.column_profiles && (
              <div>
                <h4 className="mb-2 font-semibold text-charcoal-900">Column Profiles</h4>
                <div className="overflow-x-auto rounded-lg border border-ivory-300">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-ivory-200 text-[11px] text-charcoal-600">
                      <tr>
                        <th className="px-3 py-2">Column</th>
                        <th>Mapped To</th>
                        <th>Type</th>
                        <th>Missing</th>
                        <th>Min / Max</th>
                        <th>Mean ± Std</th>
                      </tr>
                    </thead>
                    <tbody>
                      {detailTarget.quality_report.column_profiles.map((cp) => (
                        <tr key={cp.name} className="border-t border-ivory-200">
                          <td className="px-3 py-1.5 font-mono font-medium">{cp.name}</td>
                          <td className="font-mono text-forest-700">{cp.mapped_to || "—"}</td>
                          <td>{cp.inferred_type}</td>
                          <td className="font-mono">{cp.missing}</td>
                          <td className="font-mono">
                            {cp.min !== null ? `${cp.min} / ${cp.max}` : "—"}
                          </td>
                          <td className="font-mono">
                            {cp.mean !== null ? `${cp.mean} ± ${cp.std ?? 0}` : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div className="rounded-lg bg-ivory-100 p-3 font-mono text-[11px] text-charcoal-500">
              SHA-256: {detailTarget.quality_report?.file_hash_sha256 || "—"}
            </div>
          </div>
        )}
      </Modal>

      {/* Column Mapping Modal */}
      <Modal
        open={!!mapTarget}
        onClose={() => setMapTarget(null)}
        title={mapTarget ? `Configure Column Mapping: ${mapTarget.name}` : ""}
        subtitle="Map arbitrary CSV headers to the unified PV diagnostic schema"
        maxWidth="max-w-xl"
      >
        {mapTarget && (
          <div className="space-y-3">
            {CANONICAL_FIELDS.map((field) => (
              <div key={field} className="grid grid-cols-3 items-center gap-3">
                <label className="font-mono text-xs font-semibold text-charcoal-700">{field}</label>
                <select
                  value={mappingDraft[field] || ""}
                  onChange={(e) => setMappingDraft((prev) => ({ ...prev, [field]: e.target.value }))}
                  className="input col-span-2 text-xs"
                >
                  <option value="">(unmapped)</option>
                  {(mapTarget.quality_report?.original_columns || []).map((col) => (
                    <option key={col} value={col}>
                      {col}
                    </option>
                  ))}
                </select>
              </div>
            ))}
            <div className="mt-5 flex justify-end gap-2">
              <button onClick={() => setMapTarget(null)} className="btn-ghost">
                Cancel
              </button>
              <button onClick={saveMapping} className="btn">
                Save Mapping & Re-Profile
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Delete Confirmation */}
      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete Dataset?"
        message={`This will permanently remove "${deleteTarget?.name}" (${deleteTarget?.dataset_id}) and its stored CSV file.`}
        confirmLabel="Delete Dataset"
        danger
        busy={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={confirmDelete}
      />
    </div>
  );
}
