import pytest

from apps.ingestion.opc_modbus_boundary import MockModbusTCPAdapter
from packages.auth.security import UserRole, verify_tool_authorization
from packages.config import ProtocolAccessDeniedError, ToolAuthorizationError


def test_protocol_write_prohibition_security():
    adapter = MockModbusTCPAdapter()
    assert adapter.read_register(1) > 0.0

    with pytest.raises(ProtocolAccessDeniedError):
        adapter.write_register(1, 999.0)

    with pytest.raises(ProtocolAccessDeniedError):
        adapter.set_equipment_state("PUMP-101", "STOP")


def test_rbac_authorization_security():
    with pytest.raises(ToolAuthorizationError):
        verify_tool_authorization("get_maintenance_history", UserRole.OPERATOR)

    verify_tool_authorization("get_maintenance_history", UserRole.RELIABILITY_ENGINEER)
