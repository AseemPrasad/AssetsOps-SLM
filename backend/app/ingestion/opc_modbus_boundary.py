from abc import ABC, abstractmethod
from typing import Dict, Any, List
from backend.app.core.errors import ProtocolAccessDeniedError

class ReadOnlyProtocolAdapter(ABC):
    """
    Extensible industrial protocol adapter interface.
    STRICT SECURITY REQUIREMENT:
    All protocol integration boundaries in AssetOps-SLM are strictly READ-ONLY.
    SCADA/PLC write operations, setpoint modifications, or equipment control are explicitly forbidden.
    """

    @abstractmethod
    def read_register(self, register_address: int) -> float:
        """Read a single register / tag value."""
        pass

    @abstractmethod
    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        """Read multiple nodes / tags."""
        pass

    def write_register(self, register_address: int, value: float) -> None:
        """SCADA/PLC write attempt. MUST ALWAYS FAIL-CLOSED."""
        raise ProtocolAccessDeniedError(
            "SCADA/PLC write operations are strictly forbidden in AssetOps-SLM architecture. "
            "System is strictly read-only by safety design."
        )

    def set_equipment_state(self, equipment_id: str, state: str) -> None:
        """Equipment control attempt. MUST ALWAYS FAIL-CLOSED."""
        raise ProtocolAccessDeniedError(
            "Equipment control/start/stop operations are strictly forbidden in AssetOps-SLM architecture."
        )

class MockModbusTCPAdapter(ReadOnlyProtocolAdapter):
    """Read-only Modbus TCP simulator adapter."""
    def __init__(self, host: str = "127.0.0.1", port: int = 502):
        self.host = host
        self.port = port
        self.read_count = 0

    def read_register(self, register_address: int) -> float:
        self.read_count += 1
        # Returns simulated sensor data
        return 42.0 + (register_address % 10) * 1.5

    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        self.read_count += len(node_ids)
        return {node_id: 100.0 + i for i, node_id in enumerate(node_ids)}

class MockOPCUAAdapter(ReadOnlyProtocolAdapter):
    """Read-only OPC-UA simulator adapter."""
    def __init__(self, endpoint_url: str = "opc.tcp://localhost:4840"):
        self.endpoint_url = endpoint_url

    def read_register(self, register_address: int) -> float:
        return 18.5

    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        return {node_id: 25.4 for node_id in node_ids}
