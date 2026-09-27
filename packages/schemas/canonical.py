from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


# 1. User & Role
class UserRole(str, Enum):
    OPERATOR = "OPERATOR"
    RELIABILITY_ENGINEER = "RELIABILITY_ENGINEER"
    ADMIN = "ADMIN"


class QualityStatus(str, Enum):
    GOOD = "good"
    UNCERTAIN = "uncertain"
    BAD = "bad"


class CanonicalTelemetryEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$")
    timestamp: datetime
    asset_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    sensor_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    metric: str = Field(..., max_length=64)
    value: float
    unit: str = Field(..., max_length=32)
    quality: QualityStatus = Field(default=QualityStatus.GOOD)
    source: str = Field(default="simulator", max_length=64)
    raw_metadata: Dict[str, Any] = Field(default_factory=dict)


class UserSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    username: str = Field(..., min_length=3, max_length=64)
    role: UserRole
    email: Optional[str] = Field(default=None, max_length=128)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# 2. Plant & PlantZone
class PlantSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plant_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    name: str = Field(..., max_length=128)
    location: str = Field(..., max_length=128)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PlantZoneSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    zone_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    plant_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    name: str = Field(..., max_length=128)
    description: Optional[str] = None


# 3. Asset & Sensor
class AssetSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    zone_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    name: str = Field(..., max_length=128)
    asset_type: str = Field(..., max_length=64)
    manufacturer: Optional[str] = None
    specs: Dict[str, Any] = Field(default_factory=dict)
    status: str = Field(default="OPERATIONAL", max_length=32)


class SensorSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sensor_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    asset_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    metric_name: str = Field(..., max_length=64)
    unit: str = Field(..., max_length=32)
    sampling_rate_hz: float = Field(default=1.0, gt=0.0)


# 4. TelemetryPoint
class TelemetryPointSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    telemetry_id: Optional[str] = None
    sensor_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    asset_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    timestamp: datetime
    metric_name: str = Field(..., max_length=64)
    value: float
    unit: str = Field(..., max_length=32)


# 5. AssetBaseline
class AssetBaselineSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    baseline_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    asset_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    metric_name: str = Field(..., max_length=64)
    baseline_mean: float
    baseline_std: float
    min_expected: float
    max_expected: float
    sample_count: int = Field(default=100, ge=1)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# 6. AnomalyEvent
class AnomalyEventSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    asset_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    sensor_id: Optional[str] = None
    timestamp: datetime
    metric_name: str = Field(..., max_length=64)
    anomaly_score: float = Field(
        ..., ge=0.0, le=1.0, description="Normalized anomaly score between 0.0 and 1.0. NOT a probability."
    )
    is_calibrated: bool = Field(default=False)
    detector_version: str = Field(default="1.0.0", max_length=32)
    algorithm: str = Field(..., max_length=64)
    threshold: float
    severity: str = Field(..., pattern=r"^(LOW|MEDIUM|HIGH|CRITICAL)$")


# 7. Metric Evidence Detail for SEO
class MetricEvidenceSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current: float
    baseline: float
    delta_absolute: float
    delta_percent: float
    standard_deviation: Optional[float] = None
    z_score: Optional[float] = None
    unit: str = Field(..., max_length=32)
    timestamp: datetime


# 8. Evidence Source Reference
class EvidenceSourceSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_type: str = Field(..., max_length=64)  # "telemetry", "maintenance_log", "vibration_spectrum"
    source_id: str = Field(..., max_length=128)
    timestamp: datetime
    description: Optional[str] = None


# 9. Data Quality Indicator
class DataQualitySchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    completeness: float = Field(default=1.0, ge=0.0, le=1.0)
    freshness_seconds: float = Field(default=0.0, ge=0.0)
    sensor_health_score: float = Field(default=1.0, ge=0.0, le=1.0)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


# 10. Canonical Structured Evidence Object (SEO)
class StructuredEvidenceObjectSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$")
    event_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    timestamp: datetime
    asset_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    plant_zone: str = Field(..., max_length=128)

    # Metrics evidence
    observed_metrics: Dict[str, MetricEvidenceSchema]
    derived_metrics: Dict[str, float] = Field(default_factory=dict)

    # Anomaly evidence (score strictly constrained [0, 1])
    anomaly_score: float = Field(..., ge=0.0, le=1.0, description="Deterministic anomaly score bounded to [0.0, 1.0]")
    is_calibrated: bool = Field(default=False)
    detected_pattern: str = Field(..., max_length=128)
    detector_version: str = Field(default="1.0.0", max_length=32)

    # Provenance and quality
    evidence_sources: List[EvidenceSourceSchema] = Field(default_factory=list)
    data_quality: DataQualitySchema = Field(default_factory=DataQualitySchema)
    historical_references: List[Dict[str, Any]] = Field(default_factory=list)


# 11. ToolCallRecord
class ToolCallRecordSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    call_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    investigation_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    tool_name: str = Field(..., max_length=64)
    tool_args: Dict[str, Any]
    result: Optional[Any] = None
    status: str = Field(..., pattern=r"^(SUCCESS|FAILED|CANCELLED)$")
    error_message: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# 12. Investigation
class InvestigationSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    investigation_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    event_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    user_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    user_query: str = Field(..., max_length=512)
    status: str = Field(..., pattern=r"^(SUCCESS|FALLBACK|IN_PROGRESS|FAILED)$")
    final_response: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# 13. AuditRecord
class AuditRecordSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    timestamp: datetime
    actor_id: str = Field(..., max_length=64)
    actor_role: UserRole
    action: str = Field(..., max_length=64)
    resource: str = Field(..., max_length=128)
    request_payload: Dict[str, Any]
    result_status: str = Field(..., max_length=32)
    result_payload: Dict[str, Any]
    prev_hash: str = Field(..., min_length=64, max_length=64)
    current_hash: str = Field(..., min_length=64, max_length=64)


# 14. FeedbackRecord
class FeedbackRecordSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    feedback_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    investigation_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    event_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    user_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    rating: int = Field(..., ge=1, le=5)
    thumbs_up: bool
    commentary: Optional[str] = Field(default=None, max_length=1000)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# 15. OutboxEvent
class OutboxEventSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    aggregate_type: str = Field(..., max_length=64)
    aggregate_id: str = Field(..., max_length=64)
    event_type: str = Field(..., max_length=64)
    payload: Dict[str, Any]
    synced: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# 16. ModelManifest
class ModelManifestSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    name: str = Field(..., max_length=128)
    version: str = Field(..., pattern=r"^\d+\.\d+\.\d+$")
    provider: str = Field(..., max_length=32)
    config_hash: str = Field(..., max_length=64)
    active: bool = True


# 17. EdgeGateway
class EdgeGatewaySchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gateway_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    plant_zone: str = Field(..., max_length=128)
    hostname: str = Field(..., max_length=128)
    status: str = Field(default="ONLINE", max_length=32)
    last_heartbeat: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# 18. DeploymentState
class DeploymentStateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deployment_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    gateway_id: str = Field(..., pattern=r"^[a-zA-Z0-9_-]{3,64}$")
    model_version: str = Field(..., max_length=32)
    status: str = Field(..., pattern=r"^(PENDING|DEPLOYING|SUCCESS|FAILED|ROLLED_BACK)$")
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
