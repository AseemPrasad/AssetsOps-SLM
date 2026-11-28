import pytest

from database.connection import AsyncSessionLocal, init_db
from packages.observability.fault_injector import fault_injector
from packages.outbox.sync_service import EventOutboxService


@pytest.mark.asyncio
async def test_fault_injection_and_resilience():
    await init_db()

    # 1. Test Fault Injector state mutations
    fault_injector.clear_all_faults()
    assert fault_injector.is_network_disconnected is False

    fault_injector.set_fault("network_disconnect", True)
    assert fault_injector.is_network_disconnected is True

    fault_injector.set_fault("slm_unavailable", True)
    assert fault_injector.is_slm_down is True

    # 2. Test Local Outbox Idempotent Sync
    outbox_svc = EventOutboxService()
    async with AsyncSessionLocal() as session:
        evt1 = await outbox_svc.record_outbox_event(
            session,
            aggregate_type="ANOMALY",
            aggregate_id="ANOM-TEST-01",
            event_type="ANOMALY_TRIGGERED",
            payload={"severity": "HIGH", "score": 0.85},
            event_id="EVT-IDEMPOTENT-001",
        )

        # Duplicate recording with same event_id must return existing event without duplicate DB insert
        evt2 = await outbox_svc.record_outbox_event(
            session,
            aggregate_type="ANOMALY",
            aggregate_id="ANOM-TEST-01",
            event_type="ANOMALY_TRIGGERED",
            payload={"severity": "HIGH", "score": 0.85},
            event_id="EVT-IDEMPOTENT-001",
        )

        assert evt1.id == evt2.id

    # 3. Synchronize outbox under WAN outage simulation
    res_outage = await outbox_svc.synchronize_outbox(simulate_network_down=True)
    assert res_outage["status"] == "NETWORK_UNAVAILABLE"

    # 4. Synchronize outbox when network recovers
    res_online = await outbox_svc.synchronize_outbox(simulate_network_down=False)
    assert res_online["status"] in ("SYNCHRONIZED", "IDLE")

    fault_injector.clear_all_faults()
