from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class WorkOrderStatus(str, Enum):
    WAITING_APPROVAL = "WAITING_FOR_HUMAN_APPROVAL"
    APPROVED = "APPROVED"
    DISPATCHED = "DISPATCHED"
    REJECTED = "REJECTED"


class WorkOrderPriority(str, Enum):
    EMERGENCY = "EMERGENCY"  # Immediate equipment trip risk
    HIGH = "HIGH"            # Sub-48 hour intervention
    MEDIUM = "MEDIUM"        # Next scheduled shift
    ROUTINE = "ROUTINE"      # Preventive maintenance


class WorkOrderDraft(BaseModel):
    draft_id: str
    asset_id: str
    plant_zone: str = "ZONE-BAY4"
    evidence_id: Optional[str] = None
    order_type: str = "PM01_CORRECTIVE"  # SAP standard corrective maintenance
    priority: WorkOrderPriority = WorkOrderPriority.HIGH
    title: str
    component_affected: str
    failure_mode: str
    root_cause_evidence: List[str] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    required_craft: str = "Mechanical Technician Level 2"
    estimated_hours: float = 2.5
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: WorkOrderStatus = WorkOrderStatus.WAITING_APPROVAL
    approved_by: Optional[str] = None
    approval_timestamp: Optional[datetime] = None
    external_system: Optional[str] = None  # "SAP_PM" | "IBM_MAXIMO"
    external_order_id: Optional[str] = None
