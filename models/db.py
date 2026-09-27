from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from database.connection import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# 1. User
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="OPERATOR")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    __table_args__ = (
        CheckConstraint("role IN ('TECHNICIAN', 'ENGINEER', 'ADMIN', 'OPERATOR', 'RELIABILITY_ENGINEER')", name="ck_user_role"),
    )


# 2. Plant
class Plant(Base):
    __tablename__ = "plants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plant_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    location: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 3. PlantZone
class PlantZone(Base):
    __tablename__ = "plant_zones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    zone_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    plant_id: Mapped[str] = mapped_column(String(64), ForeignKey("plants.plant_id"), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


# 4. Asset
class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    zone_id: Mapped[str] = mapped_column(String(64), ForeignKey("plant_zones.zone_id"), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    specs: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="OPERATIONAL")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    @property
    def equipment_id(self) -> str:
        return self.asset_id


# 5. Sensor
class Sensor(Base):
    __tablename__ = "sensors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sensor_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    asset_id: Mapped[str] = mapped_column(String(64), ForeignKey("assets.asset_id"), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    sampling_rate_hz: Mapped[float] = mapped_column(Float, default=1.0)


# 6. TelemetryPoint
class TelemetryPoint(Base):
    __tablename__ = "telemetry_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sensor_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    asset_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    quality: Mapped[str] = mapped_column(String(32), default="good", nullable=False)

    __table_args__ = (Index("idx_telemetry_asset_ts_metric", "asset_id", "timestamp", "metric_name"),)

    @property
    def equipment_id(self) -> str:
        return self.asset_id


class DeadLetterMessage(Base):
    __tablename__ = "dead_letter_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dlq_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    error_type: Mapped[str] = mapped_column(String(64), nullable=False)
    error_details: Mapped[str] = mapped_column(Text, nullable=False)
    raw_payload: Mapped[str] = mapped_column(Text, nullable=False)


# 7. AssetBaseline
class AssetBaseline(Base):
    __tablename__ = "asset_baselines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    baseline_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    asset_id: Mapped[str] = mapped_column(String(64), ForeignKey("assets.asset_id"), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    baseline_mean: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_std: Mapped[float] = mapped_column(Float, nullable=False)
    min_expected: Mapped[float] = mapped_column(Float, nullable=False)
    max_expected: Mapped[float] = mapped_column(Float, nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, default=100)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 8. AnomalyEvent
class AnomalyEvent(Base):
    __tablename__ = "anomaly_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    asset_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    sensor_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    is_calibrated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    detector_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), default="MEDIUM")

    __table_args__ = (
        CheckConstraint("anomaly_score >= 0.0 AND anomaly_score <= 1.0", name="ck_anomaly_score_bounds"),
        Index("idx_anomalies_asset_ts", "asset_id", "timestamp"),
    )

    @property
    def anomaly_id(self) -> str:
        return self.event_id

    @property
    def equipment_id(self) -> str:
        return self.asset_id


# 9. StructuredEvidenceObject
class StructuredEvidenceObject(Base):
    __tablename__ = "structured_evidence_objects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schema_version: Mapped[str] = mapped_column(String(16), default="1.0.0", nullable=False)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    asset_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    plant_zone: Mapped[str] = mapped_column(String(128), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observed_metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    derived_metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    is_calibrated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    detected_pattern: Mapped[str] = mapped_column(String(128), nullable=False)
    detector_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    evidence_sources: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    data_quality: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)

    __table_args__ = (
        CheckConstraint("anomaly_score >= 0.0 AND anomaly_score <= 1.0", name="ck_seo_anomaly_score_bounds"),
    )

    @property
    def evidence_id(self) -> str:
        return self.event_id

    @property
    def equipment_id(self) -> str:
        return self.asset_id


# 10. ToolCallRecord
class ToolCallRecord(Base):
    __tablename__ = "tool_call_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    investigation_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    tool_args: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    result: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 11. Investigation
class Investigation(Base):
    __tablename__ = "investigations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    investigation_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    event_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    user_query: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    final_response: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 12. AuditRecord
class AuditRecord(Base):
    __tablename__ = "audit_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource: Mapped[str] = mapped_column(String(128), nullable=False)
    request_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    result_status: Mapped[str] = mapped_column(String(32), nullable=False)
    result_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    current_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    @property
    def log_id(self) -> str:
        return self.record_id


# 13. FeedbackRecord
class FeedbackRecord(Base):
    __tablename__ = "feedback_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    feedback_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    investigation_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    operator_pseudonym: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    thumbs_up: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    commentary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    correction: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    model_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    prompt_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    seo_context_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_query: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    final_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tool_calls_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    __table_args__ = (CheckConstraint("rating >= 1 AND rating <= 5", name="ck_feedback_rating_bounds"),)


# 14. OutboxEvent
class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(64), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    synced: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 15. ModelManifest
class ModelManifest(Base):
    __tablename__ = "model_manifests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), default="ollama", nullable=False)
    runtime: Mapped[str] = mapped_column(String(32), default="ollama", nullable=False)
    architecture: Mapped[str] = mapped_column(String(64), default="Qwen2.5-Coder", nullable=False)
    quantization: Mapped[str] = mapped_column(String(32), default="Q4_K_M", nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_url: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    compatibility_requirements: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 16. EdgeGateway
class EdgeGateway(Base):
    __tablename__ = "edge_gateways"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gateway_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    plant_id: Mapped[str] = mapped_column(String(64), default="PLANT-01", nullable=False)
    plant_zone: Mapped[str] = mapped_column(String(128), nullable=False)
    hostname: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ONLINE")
    firmware_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    model_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    app_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    config_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    cert_fingerprint: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    last_heartbeat: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 17. GatewayHeartbeat
class GatewayHeartbeat(Base):
    __tablename__ = "gateway_heartbeats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    heartbeat_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    gateway_id: Mapped[str] = mapped_column(String(64), ForeignKey("edge_gateways.gateway_id"), index=True, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    cpu_percent: Mapped[float] = mapped_column(Float, default=0.0)
    ram_percent: Mapped[float] = mapped_column(Float, default=0.0)
    disk_percent: Mapped[float] = mapped_column(Float, default=0.0)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    app_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    model_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    inference_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    fallback_rate: Mapped[float] = mapped_column(Float, default=0.0)
    tool_error_rate: Mapped[float] = mapped_column(Float, default=0.0)
    health_state: Mapped[str] = mapped_column(String(32), default="HEALTHY")
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


# 18. Deployment
class Deployment(Base):
    __tablename__ = "deployments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deployment_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    manifest_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rollout_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    target_plant_ids: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 19. DeploymentTarget
class DeploymentTarget(Base):
    __tablename__ = "deployment_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    deployment_id: Mapped[str] = mapped_column(String(64), ForeignKey("deployments.deployment_id"), nullable=False)
    gateway_id: Mapped[str] = mapped_column(String(64), ForeignKey("edge_gateways.gateway_id"), nullable=False)
    plant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING")  # PENDING | DOWNLOADING | VERIFYING | INSTALLED | HEALTHY | FAILED | ROLLED_BACK
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 20. Rollout
class Rollout(Base):
    __tablename__ = "rollouts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rollout_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    deployment_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    state: Mapped[str] = mapped_column(String(32), default="PENDING")  # PENDING | CANARY | EXPANDING | PAUSED | COMPLETED | ROLLED_BACK | FAILED
    canary_plant_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    canary_ratio: Mapped[float] = mapped_column(Float, default=0.1)
    safety_thresholds: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    error_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# 21. RolloutEvent
class RolloutEvent(Base):
    __tablename__ = "rollout_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    rollout_id: Mapped[str] = mapped_column(String(64), ForeignKey("rollouts.rollout_id"), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(String(256), nullable=False)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)


# 22. ConfigurationVersion
class ConfigurationVersion(Base):
    __tablename__ = "configuration_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    config_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# Legacy compatibility alias
DeploymentState = DeploymentTarget


# 18. MaintenanceRecord
class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    equipment_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    action_taken: Mapped[str] = mapped_column(String(256), nullable=False)
    technician: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


# Class Aliases for Convenience & Backward Compatibility
Equipment = Asset
Telemetry = TelemetryPoint
Anomaly = AnomalyEvent
AuditLog = AuditRecord
ModelFeedback = FeedbackRecord
