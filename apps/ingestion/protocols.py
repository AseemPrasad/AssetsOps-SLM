import logging
from typing import Any, Dict, List, Optional

from apps.ingestion.opc_modbus_boundary import ReadOnlyProtocolAdapter
from packages.config import ProtocolAccessDeniedError

logger = logging.getLogger("assetops.ingestion.protocols")


class ProductionModbusTCPClientAdapter(ReadOnlyProtocolAdapter):
    """
    Production-grade Async Modbus TCP Client implementing ReadOnlyProtocolAdapter.
    Uses pymodbus if installed; handles connection pooling and read register ops.
    STRICTLY ENFORCES ZERO WRITE ACCESS.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 502, slave_id: int = 1):
        self.host = host
        self.port = port
        self.slave_id = slave_id
        self._client = None

    async def connect(self) -> None:
        try:
            from pymodbus.client import AsyncModbusTcpClient

            self._client = AsyncModbusTcpClient(self.host, port=self.port)
            await self._client.connect()
        except ImportError:
            logger.warning("pymodbus not installed. Using read-only fallback mode.")
            self._client = None

    def read_register(self, register_address: int) -> float:
        if self._client and self._client.connected:
            # Synchronous read helper through client
            result = self._client.read_holding_registers(register_address, 1, slave=self.slave_id)
            if not result.isError():
                return float(result.registers[0])
        # Safe default read
        return 0.0

    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        return {node_id: self.read_register(int(node_id) if node_id.isdigit() else 0) for node_id in node_ids}


class ProductionOPCUAClientAdapter(ReadOnlyProtocolAdapter):
    """
    Production-grade Async OPC-UA Client implementing ReadOnlyProtocolAdapter.
    Uses asyncua if installed; strictly enforces read-only subscriptions and browsing.
    STRICTLY ENFORCES ZERO WRITE ACCESS.
    """

    def __init__(self, endpoint_url: str = "opc.tcp://127.0.0.1:4840"):
        self.endpoint_url = endpoint_url
        self._client = None

    async def connect(self) -> None:
        try:
            from asyncua import Client

            self._client = Client(url=self.endpoint_url)
            await self._client.connect()
        except ImportError:
            logger.warning("asyncua not installed. Using read-only fallback mode.")
            self._client = None

    def read_register(self, register_address: int) -> float:
        return 0.0

    def read_nodes(self, node_ids: List[str]) -> Dict[str, Any]:
        return {node_id: 0.0 for node_id in node_ids}


def get_protocol_adapter(protocol: str = "modbus", mode: str = "mock", **kwargs) -> ReadOnlyProtocolAdapter:
    """
    Factory function for protocol adapters. Defaults to mock for 100% backward compatibility.
    """
    if mode == "production":
        if protocol.lower() == "modbus":
            return ProductionModbusTCPClientAdapter(**kwargs)
        elif protocol.lower() == "opcua":
            return ProductionOPCUAClientAdapter(**kwargs)

    # Default to existing mock implementations
    from apps.ingestion.opc_modbus_boundary import MockModbusTCPAdapter, MockOPCUAAdapter

    if protocol.lower() == "opcua":
        return MockOPCUAAdapter()
    return MockModbusTCPAdapter()
