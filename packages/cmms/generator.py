import uuid
from typing import Optional

from packages.cmms.schemas import WorkOrderDraft, WorkOrderPriority, WorkOrderStatus
from packages.schemas.seo import SEOModel


class WorkOrderGenerator:
    """
    Automated Work Order Generator.
    Converts deterministic Structured Evidence Objects (SEO) into pre-drafted,
    actionable CMMS work orders for plant maintenance teams.
    """

    @classmethod
    def draft_from_seo(cls, seo: SEOModel, custom_notes: Optional[str] = None) -> WorkOrderDraft:
        asset_id = seo.equipment_id
        eq_info = seo.system_status
        eq_name = eq_info.get("equipment_name", asset_id)
        zone = eq_info.get("location", "ZONE-BAY4")

        # Determine failure mode and severity from evidence
        failure_pattern = seo.anomaly_metrics.get("detected_pattern", "BEARING_DEGRADATION")
        score = seo.anomaly_metrics.get("anomaly_score", 0.5)

        evidence_summary = []
        for m_name, snap in seo.telemetry_snapshot.items():
            diff_pct = 0.0
            if snap.mean and snap.mean != 0:
                diff_pct = round(((snap.current_value - snap.mean) / snap.mean) * 100.0, 1)
            evidence_summary.append(
                f"{m_name}: Current={snap.current_value} {snap.unit} (Baseline={snap.mean} {snap.unit}, Drift=+{diff_pct}%)"
            )

        # Map to component, actions, and priority
        if "BEARING" in failure_pattern.upper() or "VIB" in failure_pattern.upper():
            component = "Drive End Bearing Assembly"
            title = f"Emergency Bearing Inspection & Lubrication - {eq_name}"
            actions = [
                "Isolate equipment and execute Lockout-Tagout (LOTO) per Safety Procedure SOP-04.",
                "Inspect Drive-End bearing housing for thermal discoloration or grease leakage.",
                "Verify shaft alignment and check coupling elastomer for wear.",
                "Replenish synthetic polyurea grease (35 grams) or replace bearing cartridge if spalling is detected.",
            ]
            craft = "Mechanical Technician Level 2"
            hours = 2.5
            priority = WorkOrderPriority.EMERGENCY if score > 0.8 else WorkOrderPriority.HIGH

        elif "THERMAL" in failure_pattern.upper() or "TEMP" in failure_pattern.upper():
            component = "Motor Stator & Cooling Jacket"
            title = f"Thermal Runaway Diagnostic & Coolant Flush - {eq_name}"
            actions = [
                "Check coolant flow meter and inspect inlet strainer for fouling.",
                "Measure motor winding resistance with megohmmeter (500V test).",
                "Verify thermal overload relay trip settings.",
            ]
            craft = "Electrical / Reliability Specialist"
            hours = 3.0
            priority = WorkOrderPriority.HIGH

        elif "CAVITATION" in failure_pattern.upper() or "FLOW" in failure_pattern.upper():
            component = "Suction Impeller & Volute Casing"
            title = f"Suction Strainer Inspection & Cavitation Diagnostic - {eq_name}"
            actions = [
                "Inspect suction basket strainer for differential pressure blockage.",
                "Verify Net Positive Suction Head Available (NPSHa) against pump curve.",
                "Inspect impeller vanes for pitting or erosive cavitation damage.",
            ]
            craft = "Process Mechanical Specialist"
            hours = 3.5
            priority = WorkOrderPriority.MEDIUM

        else:
            component = "General Mechanical Drive Train"
            title = f"Automated Anomaly Investigation - {eq_name}"
            actions = [
                "Conduct full sensory inspection (vibration, heat, acoustic).",
                "Log visual check in CMMS shift record.",
            ]
            craft = "General Plant Technician"
            hours = 1.5
            priority = WorkOrderPriority.MEDIUM

        if custom_notes:
            actions.append(f"Operator Shift Note: {custom_notes}")

        return WorkOrderDraft(
            draft_id=f"DRAFT-WO-{uuid.uuid4().hex[:8].upper()}",
            asset_id=asset_id,
            plant_zone=zone,
            evidence_id=seo.anomaly_id,
            order_type="PM01_CORRECTIVE",
            priority=priority,
            title=title,
            component_affected=component,
            failure_mode=failure_pattern,
            root_cause_evidence=evidence_summary,
            recommended_actions=actions,
            required_craft=craft,
            estimated_hours=hours,
            status=WorkOrderStatus.WAITING_APPROVAL,
        )
