import pytest

from packages.tools.investigation_tools import EquipmentTelemetryArgs


def test_tool_strict_schema_contract():
    with pytest.raises(Exception):
        EquipmentTelemetryArgs(equipment_id="PUMP-101", minutes_back=30, unexpected_malicious_arg="injection_attempt")
