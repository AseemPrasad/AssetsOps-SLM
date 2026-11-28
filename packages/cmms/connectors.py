import logging
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

import httpx

from packages.cmms.schemas import WorkOrderDraft, WorkOrderStatus
from packages.config.config import settings

logger = logging.getLogger("assetops.cmms.connectors")


class BaseCMMSConnector(ABC):
    """Abstract Connector for Enterprise Computerized Maintenance Management Systems."""

    @abstractmethod
    async def dispatch_order(self, draft: WorkOrderDraft) -> Dict[str, Any]:
        """Dispatches an approved work order to the target enterprise CMMS."""
        pass


class LocalBufferCMMSConnector(BaseCMMSConnector):
    """
    Offline-first local fallback connector.
    Buffers work orders locally when edge is disconnected or for standard plant deployments.
    """

    def __init__(self):
        self._buffered_orders: Dict[str, WorkOrderDraft] = {}

    async def dispatch_order(self, draft: WorkOrderDraft) -> Dict[str, Any]:
        order_id = f"LOCAL-WO-{uuid.uuid4().hex[:8].upper()}"
        draft.status = WorkOrderStatus.DISPATCHED
        draft.external_system = "LOCAL_EDGE_BUFFER"
        draft.external_order_id = order_id
        self._buffered_orders[order_id] = draft

        logger.info(f"Dispatched Work Order {order_id} to local edge buffer.")
        return {
            "success": True,
            "system": "LOCAL_EDGE_BUFFER",
            "external_order_id": order_id,
            "status": "QUEUED_FOR_OUTBOX_SYNC",
        }


class SAPPMConnector(BaseCMMSConnector):
    """
    SAP Plant Maintenance (PM) Integration Connector.
    Constructs compliant BAPI_ALM_ORDER_MAINTAIN / OData MaintenanceNotification payloads.
    """

    def __init__(self, endpoint_url: str = "https://sap.plant.internal/odata/PM_ORDERS", client_id: Optional[str] = None):
        self.endpoint_url = endpoint_url
        self.client_id = client_id

    def build_sap_payload(self, draft: WorkOrderDraft) -> Dict[str, Any]:
        """Formats WorkOrderDraft into standard SAP PM01/PM02 JSON structure."""
        priority_map = {
            "EMERGENCY": "1",  # Very High
            "HIGH": "2",       # High
            "MEDIUM": "3",     # Medium
            "ROUTINE": "4",    # Low
        }
        return {
            "d": {
                "OrderType": draft.order_type,
                "FunctionalLocation": draft.plant_zone,
                "Equipment": draft.asset_id,
                "ShortText": draft.title[:40],  # SAP standard 40-char limit
                "Priority": priority_map.get(draft.priority.value, "2"),
                "LongText": "\n".join(
                    [
                        f"Detected Failure Mode: {draft.failure_mode}",
                        f"Component: {draft.component_affected}",
                        "Deterministic Evidence:",
                        *([f"- {e}" for e in draft.root_cause_evidence]),
                        "Recommended Intervention:",
                        *([f"- {a}" for e, a in enumerate(draft.recommended_actions, 1)]),
                        f"Planned Duration: {draft.estimated_hours} Hours | Required Craft: {draft.required_craft}",
                    ]
                ),
                "WorkCenter": "MECH_MAINT",
            }
        }

    async def dispatch_order(self, draft: WorkOrderDraft) -> Dict[str, Any]:
        payload = self.build_sap_payload(draft)
        endpoint = settings.SAP_PM_ENDPOINT or self.endpoint_url
        headers = {"Content-Type": "application/json"}
        if settings.SAP_PM_API_KEY:
            headers["Authorization"] = f"Bearer {settings.SAP_PM_API_KEY}"

        # If live HTTP endpoint is configured and active, dispatch over network
        if settings.SAP_PM_ENDPOINT and not settings.SAP_PM_ENDPOINT.startswith("https://sap.plant.internal"):
            try:
                async with httpx.AsyncClient(timeout=settings.CMMS_REQUEST_TIMEOUT_SECONDS) as client:
                    resp = await client.post(endpoint, json=payload, headers=headers)
                    resp.raise_for_status()
                    data = resp.json()
                    order_num = data.get("d", {}).get("OrderNumber", f"SAP-{uuid.uuid4().hex[:8].upper()}")
                    draft.status = WorkOrderStatus.DISPATCHED
                    draft.external_system = "SAP_PM"
                    draft.external_order_id = order_num
                    return {
                        "success": True,
                        "system": "SAP_PM",
                        "external_order_id": order_num,
                        "status": "CREATED_IN_SAP_PM",
                    }
            except Exception as exc:
                logger.warning(f"Live SAP PM dispatch failed: {exc}. Buffering locally.")
                # Safe fallback to local buffer on transient network fault
                order_num = f"SAP-LOCAL-BUF-{uuid.uuid4().hex[:8].upper()}"
                draft.status = WorkOrderStatus.DRAFT
                draft.external_system = "SAP_PM_BUFFERED"
                draft.external_order_id = order_num
                return {
                    "success": False,
                    "buffered": True,
                    "error": str(exc),
                    "external_order_id": order_num,
                    "status": "QUEUED_FOR_OUTBOX_SYNC",
                }

        # Plant simulation / mock mode
        order_num = f"SAP-PM-{uuid.uuid4().hex[:8].upper()}"
        draft.status = WorkOrderStatus.DISPATCHED
        draft.external_system = "SAP_PM"
        draft.external_order_id = order_num

        logger.info(f"Dispatched Work Order to SAP PM: {order_num}")
        return {
            "success": True,
            "system": "SAP_PM",
            "external_order_id": order_num,
            "sap_payload_preview": payload,
            "status": "CREATED_IN_SAP_PM",
        }


class IBMMaximoConnector(BaseCMMSConnector):
    """
    IBM Maximo Asset Management REST / OSLC Connector.
    Constructs compliant WORKORDER objects with WAPPR (Waiting for Approval) status.
    """

    def __init__(self, endpoint_url: str = "https://maximo.plant.internal/maximo/oslc/os/mxwo"):
        self.endpoint_url = endpoint_url

    def build_maximo_payload(self, draft: WorkOrderDraft) -> Dict[str, Any]:
        return {
            "wonum": f"WO-{uuid.uuid4().hex[:6].upper()}",
            "description": draft.title,
            "assetnum": draft.asset_id,
            "location": draft.plant_zone,
            "wopriority": 1 if draft.priority.value == "EMERGENCY" else 2,
            "worktype": "CM",  # Corrective Maintenance
            "status": "WAPPR",
            "description_longdescription": "\n".join(draft.recommended_actions),
        }

    async def dispatch_order(self, draft: WorkOrderDraft) -> Dict[str, Any]:
        payload = self.build_maximo_payload(draft)
        endpoint = settings.MAXIMO_ENDPOINT or self.endpoint_url
        headers = {"Content-Type": "application/json"}
        if settings.MAXIMO_API_KEY:
            headers["apikey"] = settings.MAXIMO_API_KEY

        # If live HTTP endpoint is configured and active, dispatch over network
        if settings.MAXIMO_ENDPOINT and not settings.MAXIMO_ENDPOINT.startswith("https://maximo.plant.internal"):
            try:
                async with httpx.AsyncClient(timeout=settings.CMMS_REQUEST_TIMEOUT_SECONDS) as client:
                    resp = await client.post(endpoint, json=payload, headers=headers)
                    resp.raise_for_status()
                    data = resp.json()
                    maximo_wonum = data.get("wonum", payload["wonum"])
                    draft.status = WorkOrderStatus.DISPATCHED
                    draft.external_system = "IBM_MAXIMO"
                    draft.external_order_id = maximo_wonum
                    return {
                        "success": True,
                        "system": "IBM_MAXIMO",
                        "external_order_id": maximo_wonum,
                        "status": "CREATED_IN_MAXIMO",
                    }
            except Exception as exc:
                logger.warning(f"Live IBM Maximo dispatch failed: {exc}. Buffering locally.")
                maximo_wonum = f"MAXIMO-BUF-{uuid.uuid4().hex[:6].upper()}"
                draft.status = WorkOrderStatus.DRAFT
                draft.external_system = "IBM_MAXIMO_BUFFERED"
                draft.external_order_id = maximo_wonum
                return {
                    "success": False,
                    "buffered": True,
                    "error": str(exc),
                    "external_order_id": maximo_wonum,
                    "status": "QUEUED_FOR_OUTBOX_SYNC",
                }

        maximo_wonum = payload["wonum"]
        draft.status = WorkOrderStatus.DISPATCHED
        draft.external_system = "IBM_MAXIMO"
        draft.external_order_id = maximo_wonum

        logger.info(f"Dispatched Work Order to IBM Maximo: {maximo_wonum}")
        return {
            "success": True,
            "system": "IBM_MAXIMO",
            "external_order_id": maximo_wonum,
            "status": "CREATED_IN_MAXIMO",
        }
