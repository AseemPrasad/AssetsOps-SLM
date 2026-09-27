import json
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from apps.ingestion.buffer import BoundedLocalBuffer
from apps.ingestion.deduplicator import TelemetryDeduplicator
from apps.ingestion.envelope import TelemetryNormalizer
from apps.ingestion.mqtt_service import MQTTIngestionService
from apps.ingestion.opc_modbus_boundary import MockModbusTCPAdapter, MockOPCUAAdapter
from database.connection import AsyncSessionLocal, init_db
from models.db import DeadLetterMessage, TelemetryPoint
from packages.config import ProtocolAccessDeniedError


@pytest.mark.asyncio
async def test_canonical_envelope_parsing_and_unit_normalization():
    now = datetime.now(timezone.utc)
    raw = {
        "schema_version": "1.0.0",
        "timestamp": now.isoformat(),
        "asset_id": "PUMP-101",
        "sensor_id": "SENS-TMP-01",
        "metric": "bearing_temperature",
        "value": 140.0,  # 140 degF
        "unit": "°F",
        "quality": "good",
    }
    env = TelemetryNormalizer.parse_and_normalize(json.dumps(raw))
    # 140 degF = (140 - 32) * 5/9 = 60.0 °C
    assert env.value == 60.0
    assert env.unit == "°C"
    assert env.quality.value == "good"


@pytest.mark.asyncio
async def test_malformed_packets_routed_to_dlq():
    await init_db()
    service = MQTTIngestionService()
    malformed_json = "{ invalid_json_payload: true "

    async with AsyncSessionLocal() as session:
        success = await service.process_raw_message(malformed_json)
        assert success is False

        # Verify DLQ record
        stmt = select(DeadLetterMessage).order_by(DeadLetterMessage.id.desc()).limit(1)
        res = await session.execute(stmt)
        dlq_item = res.scalar_one_or_none()

        assert dlq_item is not None
        assert dlq_item.error_type == "SchemaError"
        assert dlq_item.source == "mqtt"


@pytest.mark.asyncio
async def test_duplicate_message_deduplication():
    dedup = TelemetryDeduplicator()
    now = datetime.now(timezone.utc)
    raw = {
        "timestamp": now.isoformat(),
        "asset_id": "PUMP-101",
        "sensor_id": "SENS-01",
        "metric": "vibration_rms",
        "value": 2.5,
        "unit": "mm/s",
    }
    env1 = TelemetryNormalizer.parse_and_normalize(json.dumps(raw))
    env2 = TelemetryNormalizer.parse_and_normalize(json.dumps(raw))

    assert dedup.is_duplicate(env1) is False
    assert dedup.is_duplicate(env2) is True  # Duplicate detected!


@pytest.mark.asyncio
async def test_bounded_local_buffer_outage_resilience():
    await init_db()
    buffer = BoundedLocalBuffer(capacity=10)
    now = datetime.now(timezone.utc)
    raw = {
        "timestamp": now.isoformat(),
        "asset_id": "PUMP-101",
        "sensor_id": "SENS-01",
        "metric": "vibration_rms",
        "value": 3.2,
        "unit": "mm/s",
        "quality": "good",
    }
    env = TelemetryNormalizer.parse_and_normalize(json.dumps(raw))

    # 1. Enqueue in buffer during outage
    buffer.enqueue(env)
    assert buffer.size == 1

    # 2. Flush to database when DB available
    async with AsyncSessionLocal() as session:
        flushed = await buffer.flush(session)
        assert flushed == 1
        assert buffer.size == 0

        # Verify persisted telemetry point with quality field
        stmt = (
            select(TelemetryPoint)
            .where(TelemetryPoint.asset_id == "PUMP-101")
            .order_by(TelemetryPoint.id.desc())
            .limit(1)
        )
        res = await session.execute(stmt)
        pt = res.scalar_one_or_none()

        assert pt is not None
        assert pt.value == 3.2
        assert pt.quality == "good"


def test_opc_ua_and_modbus_read_only_protection():
    modbus = MockModbusTCPAdapter()
    opc = MockOPCUAAdapter()

    # Read works
    assert modbus.read_register(1) > 0.0
    assert opc.read_register(1) > 0.0

    # Write operations strictly raise ProtocolAccessDeniedError
    with pytest.raises(ProtocolAccessDeniedError):
        modbus.write_register(1, 100.0)

    with pytest.raises(ProtocolAccessDeniedError):
        opc.set_value("node_1", 100.0)
