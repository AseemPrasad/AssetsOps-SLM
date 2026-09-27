from abc import ABC, abstractmethod
from typing import Any, Dict, List

from packages.config import ProtocolAccessDeniedError


class ReadOnlyProtocolAdapter(ABC):
    """
    Abstract Base Class for Industrial Read-Only Protocol Adapters.
    STRICT SECURITY RULE:
    No generic 'write register' or 'set value' APIs are exposed.
    Any attempt to execute control or write operations MUST raise ProtocolAccessDeniedError.
    """

    @abstractmethod
    def read_register(self, register_address: int) -> float:
        """Read a single register."""
        pass

    @abstractmethod
    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        """Read multiple nodes."""
        pass

    def write_register(self, register_address: int, value: float) -> None:
        """SCADA/PLC write attempt. MUST ALWAYS FAIL-CLOSED."""
        raise ProtocolAccessDeniedError(
            "SCADA/PLC write operations are strictly forbidden in AssetOps-SLM architecture."
        )

    def set_value(self, node_id: str, value: Any) -> None:
        """SCADA/PLC set value attempt. MUST ALWAYS FAIL-CLOSED."""
        raise ProtocolAccessDeniedError("Setpoint modifications are strictly forbidden in AssetOps-SLM architecture.")

    def set_equipment_state(self, asset_id: str, state: str) -> None:
        """SCADA/PLC equipment state modification attempt. MUST ALWAYS FAIL-CLOSED."""
        raise ProtocolAccessDeniedError(
            "Equipment control operations are strictly forbidden in AssetOps-SLM architecture."
        )


class MockModbusTCPAdapter(ReadOnlyProtocolAdapter):
    """Read-only Modbus TCP simulator adapter test double."""

    def __init__(self, host: str = "127.0.0.1", port: int = 502):
        self.host = host
        self.port = port
        self.read_count = 0

    def read_register(self, register_address: int) -> float:
        self.read_count += 1
        return 42.0 + (register_address % 10) * 1.5

    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        self.read_count += len(node_ids)
        return {node_id: 100.0 + i for i, node_id in enumerate(node_ids)}


class MockOPCUAAdapter(ReadOnlyProtocolAdapter):
    """Read-only OPC-UA simulator adapter test double."""

    def __init__(self, endpoint_url: str = "opc.tcp://localhost:4840"):
        self.endpoint_url = endpoint_url
        self.read_count = 0

    def read_register(self, register_address: int) -> float:
        self.read_count += 1
        return 18.5 + (register_address % 5) * 0.5

    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        self.read_count += len(node_ids)
        return {node_id: 25.4 + i * 2.0 for i, node_id in enumerate(node_ids)}
