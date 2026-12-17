export interface Telemetry {
  id?: number;
  timestamp: string;
  device_id: string;
  site_id: string;
  voltage: number | null;
  current: number | null;
  power: number | null;
  temperature: number | null;
  irradiance: number | null;
  source: string;
  data_quality: string;
}

export interface Device {
  device_id: string;
  site_id: string;
  device_type: string;
  firmware_version: string | null;
  is_online: boolean;
  last_seen: string | null;
}

export interface Prediction {
  predicted_class: number;
  predicted_name: string;
  confidence: number;
  is_unknown: boolean;
  probabilities: Record<string, number>;
  inference_latency_ms: number;
  model_name?: string;
  model_version: string;
  source: string;
  notes: string;
  severity?: string;
  electrical_summary?: Record<string, number>;
  anomaly_indicators?: string[];
  feature_contributions?: Record<string, number>;
  recommended_actions?: string[];
}

export interface PredictionHistoryItem {
  id: number;
  timestamp: string;
  model_name: string;
  model_version: string;
  predicted_name: string;
  predicted_class: number;
  confidence: number;
  is_unknown: boolean;
  source: string | null;
  status: string;
  probabilities: Record<string, number> | null;
  inference_latency_ms: number | null;
}

export interface FaultEvent {
  id: number;
  timestamp: string;
  site_id: string;
  device_id: string;
  fault_name: string;
  fault_class: number;
  confidence: number | null;
  model_version: string | null;
  acknowledged: boolean;
  resolved: boolean;
  resolution_notes?: string | null;
}

export interface AnalyticsOverview {
  total_sites: number;
  connected_devices: number;
  current_power: number | null;
  current_voltage: number | null;
  current_current: number | null;
  current_temperature: number | null;
  current_irradiance: number | null;
  active_fault_events: number;
  system_status: string;
  total_datasets?: number;
  total_predictions?: number;
  trained_models?: number;
}

export interface ColumnProfile {
  name: string;
  mapped_to: string | null;
  inferred_type: string;
  missing: number;
  non_numeric: number;
  infinite: number;
  mean: number | null;
  std: number | null;
  min: number | null;
  max: number | null;
}

export interface DatasetQualityReport {
  file_hash_sha256?: string;
  file_size_bytes?: number;
  encoding?: string;
  delimiter?: string;
  header?: string[];
  original_columns?: string[];
  n_rows?: number;
  n_columns?: number;
  schema_match?: boolean;
  matched_pv_columns?: string[];
  missing_pv_columns?: string[];
  column_mapping?: Record<string, string | null>;
  missing_values?: Record<string, number>;
  total_missing?: number;
  n_duplicates?: number;
  invalid_timestamps?: number;
  non_numeric_electrical?: Record<string, number>;
  infinite_values?: Record<string, number>;
  outliers_iqr?: Record<string, number>;
  available_labels?: Record<string, number>;
  column_profiles?: ColumnProfile[];
  quality_status?: "good" | "warn" | "bad";
  processing_status?: string;
  validation?: string;
}

export interface DatasetInfo {
  dataset_id: string;
  name: string;
  source_url: string | null;
  measurement_source: string;
  n_records: number;
  quality_report: DatasetQualityReport | null;
  created_at?: string | null;
}

export interface DatasetPreview {
  dataset_id: string;
  name: string;
  total_rows: number;
  offset: number;
  limit: number;
  columns: string[];
  rows: Record<string, unknown>[];
  quality_report: DatasetQualityReport | null;
}

export interface PreprocessResult {
  dataset_id: string;
  rows_before: number;
  rows_after: number;
  rows_dropped: number;
  sampling_period_s: number;
  filter_method: string;
  missing_before: Record<string, number>;
  missing_after: Record<string, number>;
  outliers_flagged: Record<string, number>;
  n_windows: number;
  effective_window_samples: number;
  window_note: string;
  preview_series: Array<{
    index: number;
    timestamp: string;
    raw_voltage: number | null;
    proc_voltage: number | null;
    raw_current: number | null;
    proc_current: number | null;
    proc_power: number | null;
  }>;
}

export interface SignalAnalysisResult {
  dataset_id?: string;
  source?: string;
  column: string;
  n_samples: number;
  sampling_period_s: number;
  sampling_freq_hz: number;
  filter_method: string;
  dominant_freq_hz: number;
  total_features_extracted: number;
  statistical_summary: Record<string, number>;
  wavelet_energies: Record<string, number>;
  electrical_summary: Record<string, number>;
  iv_characteristics: Record<string, number | null>;
  series: Array<{ index: number; timestamp: string; raw: number; filtered: number; residual: number }>;
  spectrum: Array<{ freq_hz: number; magnitude: number }>;
  psd: Array<{ freq_hz: number; psd: number }>;
}

export interface DatasetAnalyzeResult {
  dataset_id: string;
  model_name: string;
  model_version: string;
  n_windows_analyzed: number;
  fault_distribution: Record<string, number>;
  latest_window: Prediction & { window_index: number; start_row: number; end_row: number };
  windows: Array<Prediction & { window_index: number; start_row: number; end_row: number }>;
}

export interface ModelInfo {
  model_name: string;
  version: string;
  kind: string;
  training_dataset: string;
  status: string;
  validation_performance: Record<string, unknown> | null;
}

export interface ModelPerf {
  model_name: string;
  version: string;
  kind?: string;
  training_dataset?: string;
  training_timestamp?: string;
  accuracy: number;
  f1_macro: number;
  f1_weighted?: number;
  precision_macro: number;
  precision_weighted?: number;
  recall_macro: number;
  recall_weighted?: number;
  roc_auc?: number | null;
  pr_auc?: number | null;
  false_positive_rate: number;
  false_negative_rate: number;
  inference_latency_ms: number;
  confusion_matrix: number[][] | null;
  classes?: number[] | null;
  per_class?: Record<string, { precision: number; recall: number; f1: number; support: number }> | null;
  feature_importance?: Record<string, number> | null;
  roc_curve?: Array<{ fpr: number; tpr: number }> | null;
  pr_curve?: Array<{ recall: number; precision: number }> | null;
  training_history?: Record<string, number[]> | null;
}

export interface SystemHealth {
  status: string;
  database: string;
  database_persistent?: boolean;
  mqtt: string;
  model_registry: string;
  version: string;
  max_upload_mb?: number;
}

export interface TrainingStatus {
  run_id: string;
  status: string;
  models: string[] | null;
  report: Record<string, unknown> | null;
  error: string | null;
}

export interface UserProfile {
  id: number;
  username: string;
  email: string;
  role: string;
  is_active: boolean;
}
