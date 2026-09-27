from abc import ABC, abstractmethod
from typing import Any, Dict, List

from packages.config import ProtocolAccessDeniedError


class ReadOnlyProtocolAdapter(ABC):
    @abstractmethod
    def read_register(self, register_address: int) -> float:
        pass

    @abstractmethod
    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        pass

    def write_register(self, register_address: int, value: float) -> None:
        raise ProtocolAccessDeniedError(
            "SCADA/PLC write operations are strictly forbidden in AssetOps-SLM architecture."
        )

    def set_equipment_state(self, equipment_id: str, state: str) -> None:
        raise ProtocolAccessDeniedError(
            "Equipment control/start/stop operations are strictly forbidden in AssetOps-SLM architecture."
        )


class MockModbusTCPAdapter(ReadOnlyProtocolAdapter):
    def __init__(self, host: str = "127.0.0.1", port: int = 502):
        self.host = host
        self.port = port

    def read_register(self, register_address: int) -> float:
        return 42.0 + (register_address % 10) * 1.5

    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        return {node_id: 100.0 + i for i, node_id in enumerate(node_ids)}
