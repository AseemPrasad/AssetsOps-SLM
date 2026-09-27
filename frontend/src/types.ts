export type ViewMode = 
  | 'plant_overview'
  | 'zone_view'
  | 'asset_list'
  | 'asset_detail'
  | 'active_anomalies'
  | 'anomaly_timeline'
  | 'investigation'
  | 'audit_trail'
  | 'system_health'
  | 'feedback';

export type EpistemicCategory = 'OBSERVED' | 'DERIVED' | 'HYPOTHESIS' | 'UNAVAILABLE';

export interface TelemetryPoint {
  sensor_id: string;
  asset_id: string;
  timestamp: string;
  metric_name: string;
  value: number;
  unit: string;
  quality: 'good' | 'bad' | 'stale';
}

export interface MetricBaseline {
  metric_name: string;
  baseline_mean: number;
  baseline_std: number;
  min_expected: number;
  max_expected: number;
}

export interface AssetInfo {
  asset_id: string;
  name: string;
  zone_id: string;
  asset_type: string;
  status: 'OPERATIONAL' | 'DEGRADED' | 'CRITICAL' | 'MAINTENANCE';
  manufacturer?: string;
  specs?: Record<string, any>;
  latest_telemetry: Record<string, { value: number; unit: string; delta_pct: number }>;
  baselines: Record<string, MetricBaseline>;
  anomaly_score: number;
  detected_pattern?: string;
}

export interface AnomalyEvent {
  anomaly_id: string;
  equipment_id: string;
  metric_name: string;
  score: number;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  detected_pattern: string;
  timestamp: string;
  status: 'OPEN' | 'INVESTIGATING' | 'RESOLVED';
}

export interface ToolCallTrace {
  tool_name: string;
  tool_args: Record<string, any>;
  status: 'SUCCESS' | 'FAILED';
  error_message?: string;
}

export interface InvestigationResponse {
  investigation_id: string;
  request_id: string;
  correlation_id: string;
  response: string;
  evidence: Array<{ source_type: string; source_id: string }>;
  tool_calls: ToolCallTrace[];
  fallback: boolean;
  model_version: string;
  latency_ms: number;
}

export interface AuditRecord {
  audit_id: string;
  timestamp: string;
  actor_id: string;
  actor_role: string;
  action: string;
  resource: string;
  request_payload: Record<string, any>;
  result_status: string;
  result_payload: Record<string, any>;
  prev_hash: string;
  current_hash: string;
}

export interface SystemHealthMetrics {
  total_investigations: number;
  fallback_count: number;
  fallback_rate_pct: number;
  tool_call_failures: number;
  model_failures: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  model_version_usage: Record<string, number>;
  retention_policy: string;
}

export interface FeedbackSubmission {
  investigation_id: string;
  rating: number;
  thumbs_up: boolean;
  reason?: string;
  commentary?: string;
}
