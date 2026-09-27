import type { AssetInfo, AnomalyEvent, AuditRecord, SystemHealthMetrics } from './types';

export const MOCK_ASSETS: AssetInfo[] = [
  {
    asset_id: 'PUMP-101',
    name: 'Centrifugal Water Pump P-101',
    zone_id: 'ZONE-BAY4',
    asset_type: 'Centrifugal Pump',
    status: 'DEGRADED',
    manufacturer: 'FlowServe Industrial',
    anomaly_score: 0.82,
    detected_pattern: 'gradual_vibration_degradation',
    latest_telemetry: {
      vibration_rms: { value: 4.25, unit: 'mm/s', delta_pct: 31.4 },
      temperature_c: { value: 78.5, unit: '°C', delta_pct: 1.9 },
      current_a: { value: 45.1, unit: 'A', delta_pct: 7.3 },
      rpm: { value: 2950, unit: 'RPM', delta_pct: -0.2 }
    },
    baselines: {
      vibration_rms: { metric_name: 'vibration_rms', baseline_mean: 1.80, baseline_std: 0.15, min_expected: 1.0, max_expected: 3.2 },
      temperature_c: { metric_name: 'temperature_c', baseline_mean: 72.0, baseline_std: 2.5, min_expected: 60.0, max_expected: 82.0 }
    }
  },
  {
    asset_id: 'COMPRESSOR-01',
    name: 'Discharge Gas Compressor C-01',
    zone_id: 'ZONE-BAY4',
    asset_type: 'Reciprocating Compressor',
    status: 'OPERATIONAL',
    manufacturer: 'Atlas Copco',
    anomaly_score: 0.15,
    latest_telemetry: {
      vibration_rms: { value: 1.75, unit: 'mm/s', delta_pct: -2.1 },
      pressure_bar: { value: 12.4, unit: 'bar', delta_pct: 0.5 },
      temperature_c: { value: 65.2, unit: '°C', delta_pct: -0.8 }
    },
    baselines: {
      vibration_rms: { metric_name: 'vibration_rms', baseline_mean: 1.80, baseline_std: 0.10, min_expected: 1.0, max_expected: 3.0 }
    }
  },
  {
    asset_id: 'FAN-302',
    name: 'Cooling Tower Induced Fan F-302',
    zone_id: 'ZONE-HVAC',
    asset_type: 'Axial Fan',
    status: 'CRITICAL',
    manufacturer: 'Howden Turbo',
    anomaly_score: 0.94,
    detected_pattern: 'sudden_vibration_spike',
    latest_telemetry: {
      vibration_rms: { value: 8.92, unit: 'mm/s', delta_pct: 145.0 },
      temperature_c: { value: 88.3, unit: '°C', delta_pct: 22.1 }
    },
    baselines: {
      vibration_rms: { metric_name: 'vibration_rms', baseline_mean: 2.10, baseline_std: 0.20, min_expected: 1.2, max_expected: 3.5 }
    }
  }
];

export const MOCK_ANOMALIES: AnomalyEvent[] = [
  {
    anomaly_id: 'ANOM-8821',
    equipment_id: 'PUMP-101',
    metric_name: 'vibration_rms',
    score: 0.82,
    severity: 'HIGH',
    detected_pattern: 'gradual_vibration_degradation',
    timestamp: '2026-09-27T22:10:00Z',
    status: 'INVESTIGATING'
  },
  {
    anomaly_id: 'ANOM-8822',
    equipment_id: 'FAN-302',
    metric_name: 'vibration_rms',
    score: 0.94,
    severity: 'CRITICAL',
    detected_pattern: 'sudden_vibration_spike',
    timestamp: '2026-09-27T22:05:00Z',
    status: 'OPEN'
  }
];

export const MOCK_AUDIT_LOGS: AuditRecord[] = [
  {
    audit_id: 'AUD-8F3A29B',
    timestamp: '2026-09-27T22:12:00Z',
    actor_id: 'USR-ENG-01',
    actor_role: 'ENGINEER',
    action: 'INVESTIGATE_ASSET',
    resource: 'PUMP-101',
    request_payload: { query: 'Check vibration anomaly for PUMP-101' },
    result_status: 'SUCCESS',
    result_payload: { fallback: false, latency_ms: 1240.5, tool_calls_count: 2 },
    prev_hash: '0000000000000000000000000000000000000000000000000000000000000000',
    current_hash: 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'
  }
];

export const MOCK_SYSTEM_HEALTH: SystemHealthMetrics = {
  total_investigations: 142,
  fallback_count: 3,
  fallback_rate_pct: 2.11,
  tool_call_failures: 1,
  model_failures: 0,
  avg_latency_ms: 1120.4,
  p95_latency_ms: 2450.0,
  model_version_usage: {
    'qwen2.5-coder:1.5b': 120,
    'deterministic-fallback-engine': 22
  },
  retention_policy: '365 days (append-only)'
};
