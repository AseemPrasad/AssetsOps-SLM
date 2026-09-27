import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.db import Deployment, DeploymentTarget, EdgeGateway, GatewayHeartbeat, Rollout, RolloutEvent, utc_now

logger = logging.getLogger("assetops.control_plane.staged_rollout")


class SafetyThresholds:
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        cfg = config or {}
        self.max_inference_latency_ms: float = cfg.get("max_inference_latency_ms", 5000.0)
        self.max_fallback_rate: float = cfg.get("max_fallback_rate", 0.05)
        self.max_tool_error_rate: float = cfg.get("max_tool_error_rate", 0.02)
        self.max_cpu_percent: float = cfg.get("max_cpu_percent", 90.0)
        self.max_ram_percent: float = cfg.get("max_ram_percent", 90.0)
        self.min_healthy_ratio: float = cfg.get("min_healthy_ratio", 0.95)


class StagedRolloutEngine:
    """
    Orchestrates staged rollout progression across plants and edge gateways.
    States: PENDING -> CANARY -> EXPANDING -> COMPLETED (or PAUSED / ROLLED_BACK / FAILED).
    """

    async def create_rollout(
        self,
        db: AsyncSession,
        deployment_id: str,
        name: str,
        canary_plant_id: str,
        canary_ratio: float = 0.1,
        safety_thresholds: Optional[Dict[str, Any]] = None,
    ) -> Rollout:
        rollout_id = f"ROLL-{uuid.uuid4().hex[:8].upper()}"
        default_thresholds = {
            "max_inference_latency_ms": 5000.0,
            "max_fallback_rate": 0.05,
            "max_tool_error_rate": 0.02,
            "max_cpu_percent": 90.0,
            "max_ram_percent": 90.0,
            "min_healthy_ratio": 0.95,
        }
        if safety_thresholds:
            default_thresholds.update(safety_thresholds)

        rollout = Rollout(
            rollout_id=rollout_id,
            deployment_id=deployment_id,
            name=name,
            state="PENDING",
            canary_plant_id=canary_plant_id,
            canary_ratio=canary_ratio,
            safety_thresholds=default_thresholds,
        )
        db.add(rollout)

        event = RolloutEvent(
            event_id=f"EVT-{uuid.uuid4().hex[:8].upper()}",
            rollout_id=rollout_id,
            event_type="ROLLOUT_CREATED",
            message=f"Created rollout '{name}' targeting canary plant '{canary_plant_id}'",
            details={"canary_ratio": canary_ratio},
        )
        db.add(event)

        await db.commit()
        await db.refresh(rollout)
        return rollout

    async def start_canary_phase(self, db: AsyncSession, rollout_id: str) -> Rollout:
        stmt = select(Rollout).where(Rollout.rollout_id == rollout_id)
        res = await db.execute(stmt)
        rollout = res.scalar_one_or_none()
        if not rollout:
            raise ValueError(f"Rollout '{rollout_id}' not found.")

        rollout.state = "CANARY"
        rollout.updated_at = utc_now()

        event = RolloutEvent(
            event_id=f"EVT-{uuid.uuid4().hex[:8].upper()}",
            rollout_id=rollout_id,
            event_type="CANARY_STARTED",
            message=f"Canary phase initiated for plant '{rollout.canary_plant_id}'",
            details={},
        )
        db.add(event)
        await db.commit()
        await db.refresh(rollout)
        return rollout

    async def evaluate_rollout_gates(self, db: AsyncSession, rollout_id: str) -> Dict[str, Any]:
        """
        Evaluates safety thresholds against latest gateway heartbeats.
        If safety thresholds are violated, automatically transitions rollout to PAUSED.
        """
        stmt = select(Rollout).where(Rollout.rollout_id == rollout_id)
        res = await db.execute(stmt)
        rollout = res.scalar_one_or_none()
        if not rollout:
            raise ValueError(f"Rollout '{rollout_id}' not found.")

        thresholds = SafetyThresholds(rollout.safety_thresholds)

        # Get gateways targeted in this rollout's deployment
        stmt_dt = select(DeploymentTarget).where(DeploymentTarget.deployment_id == rollout.deployment_id)
        res_dt = await db.execute(stmt_dt)
        targets = list(res_dt.scalars().all())

        if not targets:
            return {"status": "NO_TARGETS", "state": rollout.state}

        target_gw_ids = [t.gateway_id for t in targets]

        # Query recent heartbeats for these targets
        stmt_hb = select(GatewayHeartbeat).where(GatewayHeartbeat.gateway_id.in_(target_gw_ids)).order_by(GatewayHeartbeat.timestamp.desc())
        res_hb = await db.execute(stmt_hb)
        heartbeats = list(res_hb.scalars().all())

        violations = []
        high_latency_count = 0
        high_fallback_count = 0
        high_tool_error_count = 0
        high_cpu_count = 0

        # Map latest heartbeat per gateway
        latest_hb_map = {}
        for hb in heartbeats:
            if hb.gateway_id not in latest_hb_map:
                latest_hb_map[hb.gateway_id] = hb

        total_active_gws = len(latest_hb_map)
        healthy_count = 0

        for gw_id, hb in latest_hb_map.items():
            if hb.health_state == "HEALTHY":
                healthy_count += 1

            if hb.inference_latency_ms > thresholds.max_inference_latency_ms:
                high_latency_count += 1
                violations.append(f"Gateway {gw_id} latency {hb.inference_latency_ms}ms exceeds threshold {thresholds.max_inference_latency_ms}ms")

            if hb.fallback_rate > thresholds.max_fallback_rate:
                high_fallback_count += 1
                violations.append(f"Gateway {gw_id} fallback rate {hb.fallback_rate} exceeds threshold {thresholds.max_fallback_rate}")

            if hb.tool_error_rate > thresholds.max_tool_error_rate:
                high_tool_error_count += 1
                violations.append(f"Gateway {gw_id} tool error rate {hb.tool_error_rate} exceeds threshold {thresholds.max_tool_error_rate}")

            if hb.cpu_percent > thresholds.max_cpu_percent:
                high_cpu_count += 1
                violations.append(f"Gateway {gw_id} CPU {hb.cpu_percent}% exceeds threshold {thresholds.max_cpu_percent}%")

        healthy_ratio = (healthy_count / total_active_gws) if total_active_gws > 0 else 1.0
        if healthy_ratio < thresholds.min_healthy_ratio:
            violations.append(f"Fleet healthy ratio {healthy_ratio:.2f} below threshold {thresholds.min_healthy_ratio}")

        if violations and rollout.state in ("CANARY", "EXPANDING"):
            logger.warning(f"Safety threshold violated in rollout '{rollout_id}': {violations}")
            rollout.state = "PAUSED"
            rollout.error_reason = "; ".join(violations[:3])
            rollout.updated_at = utc_now()

            event = RolloutEvent(
                event_id=f"EVT-{uuid.uuid4().hex[:8].upper()}",
                rollout_id=rollout_id,
                event_type="SAFETY_THRESHOLD_VIOLATED",
                message=f"Rollout automatically PAUSED due to safety violations",
                details={"violations": violations},
            )
            db.add(event)
            await db.commit()

        return {
            "rollout_id": rollout_id,
            "state": rollout.state,
            "violations_count": len(violations),
            "violations": violations,
            "healthy_ratio": healthy_ratio,
        }

    async def promote_expanding(self, db: AsyncSession, rollout_id: str) -> Rollout:
        stmt = select(Rollout).where(Rollout.rollout_id == rollout_id)
        res = await db.execute(stmt)
        rollout = res.scalar_one_or_none()
        if not rollout:
            raise ValueError(f"Rollout '{rollout_id}' not found.")

        rollout.state = "EXPANDING"
        rollout.updated_at = utc_now()

        event = RolloutEvent(
            event_id=f"EVT-{uuid.uuid4().hex[:8].upper()}",
            rollout_id=rollout_id,
            event_type="EXPANDING_PROMOTED",
            message="Canary evaluation passed. Promoting rollout fleet-wide.",
            details={},
        )
        db.add(event)
        await db.commit()
        await db.refresh(rollout)
        return rollout

    async def trigger_rollback(self, db: AsyncSession, rollout_id: str, reason: str = "Operator requested rollback") -> Rollout:
        """Executes rollback command across all target deployment gateways."""
        stmt = select(Rollout).where(Rollout.rollout_id == rollout_id)
        res = await db.execute(stmt)
        rollout = res.scalar_one_or_none()
        if not rollout:
            raise ValueError(f"Rollout '{rollout_id}' not found.")

        rollout.state = "ROLLED_BACK"
        rollout.error_reason = reason
        rollout.updated_at = utc_now()

        # Update all target states to ROLLED_BACK
        stmt_dt = select(DeploymentTarget).where(DeploymentTarget.deployment_id == rollout.deployment_id)
        res_dt = await db.execute(stmt_dt)
        targets = list(res_dt.scalars().all())

        for target in targets:
            target.status = "ROLLED_BACK"
            target.error_message = reason

        event = RolloutEvent(
            event_id=f"EVT-{uuid.uuid4().hex[:8].upper()}",
            rollout_id=rollout_id,
            event_type="ROLLBACK_EXECUTED",
            message=f"Rollout rolled back: {reason}",
            details={"targets_affected": len(targets)},
        )
        db.add(event)

        await db.commit()
        await db.refresh(rollout)
        return rollout
