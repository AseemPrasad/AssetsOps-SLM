import time
from typing import Dict, Any, Optional

try:
    from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False


# Application Metrics
APP_REQUEST_COUNT = Counter(
    "assetops_app_request_total",
    "Total HTTP requests received",
    ["method", "endpoint", "status_code"],
) if PROMETHEUS_AVAILABLE else None

APP_REQUEST_LATENCY = Histogram(
    "assetops_app_request_latency_seconds",
    "HTTP request latency in seconds",
    ["endpoint"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 15.0),
) if PROMETHEUS_AVAILABLE else None

APP_ERROR_COUNT = Counter(
    "assetops_app_error_total",
    "Total application errors",
    ["error_type", "endpoint"],
) if PROMETHEUS_AVAILABLE else None

APP_FALLBACK_COUNT = Counter(
    "assetops_app_fallback_total",
    "Total fallback investigations triggered",
    ["reason"],
) if PROMETHEUS_AVAILABLE else None


# SLM Engine Metrics
SLM_INFERENCE_LATENCY = Histogram(
    "assetops_slm_inference_latency_seconds",
    "SLM model generation latency in seconds",
    ["model_name"],
    buckets=(0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 15.0),
) if PROMETHEUS_AVAILABLE else None

SLM_TTFT = Histogram(
    "assetops_slm_time_to_first_token_seconds",
    "SLM Time To First Token (TTFT)",
    ["model_name"],
    buckets=(0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0),
) if PROMETHEUS_AVAILABLE else None

SLM_TOKENS_PER_SEC = Gauge(
    "assetops_slm_tokens_per_second",
    "SLM generation throughput in tokens/sec",
    ["model_name"],
) if PROMETHEUS_AVAILABLE else None

SLM_MODEL_LOAD_STATE = Gauge(
    "assetops_slm_model_load_state",
    "SLM model load status (1 = Loaded/Online, 0 = Offline/Unloaded)",
    ["model_name"],
) if PROMETHEUS_AVAILABLE else None

SLM_INVALID_STRUCTURED_RESPONSES = Counter(
    "assetops_slm_invalid_structured_responses_total",
    "Total malformed JSON or schema-invalid SLM outputs",
    ["model_name"],
) if PROMETHEUS_AVAILABLE else None

SLM_TOOL_SELECTION_FAILURES = Counter(
    "assetops_slm_tool_selection_failures_total",
    "Total tool selection or unknown tool requests by SLM",
    ["model_name"],
) if PROMETHEUS_AVAILABLE else None


# Deterministic Tools Metrics
TOOL_INVOCATION_COUNT = Counter(
    "assetops_tool_invocation_total",
    "Total tool invocations",
    ["tool_name"],
) if PROMETHEUS_AVAILABLE else None

TOOL_FAILURES = Counter(
    "assetops_tool_failures_total",
    "Total tool execution failures",
    ["tool_name", "error_type"],
) if PROMETHEUS_AVAILABLE else None

TOOL_LATENCY = Histogram(
    "assetops_tool_latency_seconds",
    "Tool execution duration in seconds",
    ["tool_name"],
    buckets=(0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0),
) if PROMETHEUS_AVAILABLE else None

TOOL_AUTH_FAILURES = Counter(
    "assetops_tool_authorization_failures_total",
    "Total RBAC tool authorization rejections",
    ["tool_name", "user_role"],
) if PROMETHEUS_AVAILABLE else None


# Anomaly Detection Engine Metrics
ANOMALY_PROCESSED_POINTS = Counter(
    "assetops_anomaly_processed_points_total",
    "Total telemetry points evaluated by anomaly engine",
    ["detector_name"],
) if PROMETHEUS_AVAILABLE else None

ANOMALY_EVENTS_TOTAL = Counter(
    "assetops_anomaly_events_total",
    "Total anomaly events triggered",
    ["severity", "pattern"],
) if PROMETHEUS_AVAILABLE else None

ANOMALY_DETECTION_LATENCY = Histogram(
    "assetops_anomaly_detection_latency_seconds",
    "Anomaly detector evaluation latency in seconds",
    ["detector_name"],
    buckets=(0.0001, 0.001, 0.005, 0.01, 0.05, 0.1),
) if PROMETHEUS_AVAILABLE else None

ANOMALY_SUPPRESSED_DUPLICATES = Counter(
    "assetops_anomaly_suppressed_duplicates_total",
    "Total duplicate anomaly triggers suppressed by hysteresis/cooldown",
    ["detector_name"],
) if PROMETHEUS_AVAILABLE else None


# Infrastructure Metrics
INFRA_CPU_USAGE_PERCENT = Gauge(
    "assetops_infra_cpu_usage_percent",
    "Container/Host CPU usage percentage",
) if PROMETHEUS_AVAILABLE else None

INFRA_RAM_USAGE_BYTES = Gauge(
    "assetops_infra_ram_usage_bytes",
    "Container/Host RSS RAM usage in bytes",
) if PROMETHEUS_AVAILABLE else None

INFRA_DISK_FREE_BYTES = Gauge(
    "assetops_infra_disk_free_bytes",
    "Free disk space in bytes",
) if PROMETHEUS_AVAILABLE else None

INFRA_DB_HEALTH = Gauge(
    "assetops_infra_db_health",
    "Database connectivity status (1 = Connected, 0 = Down)",
) if PROMETHEUS_AVAILABLE else None


def record_request_metrics(method: str, endpoint: str, status_code: int, duration_sec: float) -> None:
    if PROMETHEUS_AVAILABLE:
        APP_REQUEST_COUNT.labels(method=method, endpoint=endpoint, status_code=str(status_code)).inc()
        APP_REQUEST_LATENCY.labels(endpoint=endpoint).observe(duration_sec)


def get_prometheus_metrics_payload() -> tuple[bytes, str]:
    if PROMETHEUS_AVAILABLE:
        return generate_latest(), CONTENT_TYPE_LATEST
    return b"# Prometheus metrics not installed\n", "text/plain"
