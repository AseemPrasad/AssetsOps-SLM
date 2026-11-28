from datetime import datetime, timezone
import pytest

from packages.cmms.connectors import LocalBufferCMMSConnector, SAPPMConnector, IBMMaximoConnector
from packages.cmms.generator import WorkOrderGenerator
from packages.cmms.schemas import WorkOrderDraft, WorkOrderPriority, WorkOrderStatus
from packages.schemas.enterprise import resolve_asset_topology
from packages.schemas.seo import SEOModel, TelemetryMetricSummary
from apps.reporting.shift_dossier import ShiftDossierGenerator, ShiftHandoverDossier, ShiftHandoverIncident


@pytest.fixture
def sample_seo():
    now = datetime.now(timezone.utc)
    return SEOModel(
        evidence_id="EV-TEST-001",
        version="1.0.0",
        anomaly_id="ANOM-TEST-001",
        equipment_id="PUMP-101",
        timestamp=now,
        timeframe_start=now,
        timeframe_end=now,
        telemetry_snapshot={
            "vibration_rms": TelemetryMetricSummary(
                metric_name="vibration_rms",
                unit="mm/s",
                current_value=7.42,
                mean=1.85,
                std_dev=0.1,
                min_value=1.0,
                max_value=8.0,
                delta_from_baseline=5.57,
            )
        },
        derived_metrics={"rate_of_change": 5.57},
        candidate_rules=[],
        system_status={"equipment_name": "Hydrocracker Feed Pump 101", "location": "ZONE-BAY4"},
        anomaly_metrics={"anomaly_score": 0.88, "detected_pattern": "BEARING_DEGRADATION"},
    )


def test_work_order_generator_from_seo(sample_seo):
    draft = WorkOrderGenerator.draft_from_seo(sample_seo)

    assert isinstance(draft, WorkOrderDraft)
    assert draft.asset_id == "PUMP-101"
    assert draft.priority == WorkOrderPriority.EMERGENCY
    assert "Drive End Bearing" in draft.component_affected
    assert draft.status == WorkOrderStatus.WAITING_APPROVAL
    assert len(draft.recommended_actions) >= 3
    assert any("LOTO" in a for a in draft.recommended_actions)


@pytest.mark.asyncio
async def test_sap_pm_connector_dispatch(sample_seo):
    draft = WorkOrderGenerator.draft_from_seo(sample_seo)
    connector = SAPPMConnector()

    payload = connector.build_sap_payload(draft)
    assert payload["d"]["OrderType"] == "PM01_CORRECTIVE"
    assert payload["d"]["Equipment"] == "PUMP-101"
    assert payload["d"]["Priority"] == "1"

    result = await connector.dispatch_order(draft)
    assert result["success"] is True
    assert result["system"] == "SAP_PM"
    assert draft.status == WorkOrderStatus.DISPATCHED
    assert draft.external_order_id.startswith("SAP-PM-")


@pytest.mark.asyncio
async def test_maximo_connector_dispatch(sample_seo):
    draft = WorkOrderGenerator.draft_from_seo(sample_seo)
    connector = IBMMaximoConnector()

    payload = connector.build_maximo_payload(draft)
    assert payload["status"] == "WAPPR"
    assert payload["assetnum"] == "PUMP-101"

    result = await connector.dispatch_order(draft)
    assert result["success"] is True
    assert result["system"] == "IBM_MAXIMO"
    assert draft.status == WorkOrderStatus.DISPATCHED


def test_shift_handover_dossier_html_rendering():
    dossier = ShiftHandoverDossier(
        dossier_id="DOSSIER-TEST-001",
        audit_chain_start_hash="0000000000000000",
        audit_chain_latest_hash="abcdef1234567890",
        incidents_triaged=[
            ShiftHandoverIncident(
                asset_id="PUMP-101",
                asset_name="Hydrocracker Feed Pump 101",
                severity="CRITICAL",
                metric="vibration_rms",
                current_value=7.42,
                baseline_value=1.85,
                unit="mm/s",
                detected_pattern="BEARING_DEGRADATION",
                work_order_id="SAP-WO-101",
            )
        ],
    )

    html = ShiftDossierGenerator.render_html_dossier(dossier)
    assert "ASSET RELIABILITY SHIFT HANDOVER DOSSIER" in html
    assert "PUMP-101" in html
    assert "abcdef1234567890" in html
    assert "CRITICAL" in html


def test_isa95_topology_resolution():
    topo = resolve_asset_topology("PUMP-101")
    assert topo.equipment_name == "Hydrocracker Feed Pump 101"
    assert "BAYTOWN" in topo.site_id
    assert topo.full_hierarchical_path == "GLOBAL-ENERGY-CORP/SITE-BAYTOWN-TX/AREA-HYDROCRACKER-02/BAY-04-PUMP-SKID/PUMP-101"
