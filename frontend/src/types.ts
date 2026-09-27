export type UserRole = "OPERATOR" | "RELIABILITY_ENGINEER" | "ADMIN";

export interface TelemetryPoint {
  id?: number;
  equipment_id: str;
  timestamp: string;
  metric_name: string;
  value: number;
  unit: string;
}

export interface AnomalyRecord {
  anomaly_id: string;
  equipment_id: string;
  timestamp: string;
  metric_name: string;
  anomaly_score: number;
  is_calibrated: boolean;
  algorithm: string;
  threshold: number;
  severity: "LOW" | "MEDIUM" | "HIGH";
  status: string;
}

export interface SEOObject {
  evidence_id: string;
  version: string;
  anomaly_id: string;
  equipment_id: string;
  timestamp: string;
  telemetry_snapshot: Record<string, {
    metric_name: string;
    unit: string;
    current_value: number;
    mean: number;
    std_dev: number;
    min_value: number;
    max_value: number;
    delta_from_baseline: number;
  }>;
  anomaly_metrics: Record<string, any>;
  candidate_rules: Array<{ rule_id: string; description?: string; status: string }>;
  system_status: Record<string, any>;
  derived_metrics?: Record<string, any>;
}

export interface ToolExecutionStep {
  tool_name: string;
  tool_args: Record<string, any>;
  result: any;
  status: "SUCCESS" | "FAILED";
  error_message?: string;
}

export interface InvestigationResult {
  investigation_id: string;
  evidence_id: string;
  status: "SUCCESS" | "FALLBACK";
  final_response: string;
  tool_trace: ToolExecutionStep[];
  observed_facts: string[];
  derived_metrics: Record<string, any>;
  hypotheses: string[];
  error_details?: string;
}

export interface AuditLogRecord {
  log_id: string;
  timestamp: string;
  actor_id: string;
  actor_role: UserRole;
  action: string;
  resource: string;
  request_payload: Record<string, any>;
  result_status: string;
  prev_hash: string;
  current_hash: string;
  synced: boolean;
}

export interface SystemHealth {
  system_status: string;
  database_connected: boolean;
  slm_provider: string;
  slm_healthy: boolean;
  fallback_mode_active: boolean;
  metrics: {
    total_requests: number;
    error_rate: number;
    avg_latency_seconds: number;
  };
}

export interface FleetDevice {
  device_id: string;
  name: string;
  status: string;
  last_heartbeat: string;
  firmware_version: string;
  model_version: string;
  config_hash: string;
}
