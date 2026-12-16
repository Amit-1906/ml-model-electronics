export interface Telemetry {
  timestamp: string; device_id: string; site_id: string;
  voltage: number | null; current: number | null; power: number | null;
  temperature: number | null; irradiance: number | null;
  source: string; data_quality: string;
}
export interface Device {
  device_id: string; site_id: string; device_type: string;
  firmware_version: string | null; is_online: boolean; last_seen: string | null;
}
export interface Prediction {
  predicted_class: number; predicted_name: string; confidence: number;
  is_unknown: boolean; probabilities: Record<string, number>;
  inference_latency_ms: number; model_version: string; source: string; notes: string;
}
export interface FaultEvent {
  id: number; timestamp: string; site_id: string; device_id: string;
  fault_name: string; fault_class: number; confidence: number | null;
  model_version: string | null; acknowledged: boolean; resolved: boolean;
}
export interface AnalyticsOverview {
  total_sites: number; connected_devices: number;
  current_power: number | null; current_voltage: number | null;
  current_current: number | null; current_temperature: number | null;
  current_irradiance: number | null; active_fault_events: number; system_status: string;
}
export interface ModelInfo {
  model_name: string; version: string; kind: string; training_dataset: string;
  status: string; validation_performance: Record<string, number> | null;
}
export interface ModelPerf {
  model_name: string; version: string; accuracy: number; f1_macro: number;
  precision_macro: number; recall_macro: number; false_positive_rate: number;
  false_negative_rate: number; inference_latency_ms: number; confusion_matrix: number[][] | null;
}
export interface DatasetInfo {
  dataset_id: string; name: string; source_url: string | null;
  measurement_source: string; n_records: number; quality_report: Record<string, unknown> | null;
}
export interface SystemHealth {
  status: string; database: string; mqtt: string; model_registry: string; version: string;
}
export interface TrainingStatus {
  run_id: string; status: string; models: string[] | null;
  report: Record<string, unknown> | null; error: string | null;
}
