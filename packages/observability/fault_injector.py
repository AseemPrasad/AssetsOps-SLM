import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("assetops.fault_injector")


class FaultInjector:
    """
    Fault Injection Harness for Offline-First & Resiliency Testing.
    Supported Simulations:
    - network_disconnect (WAN / Cloud control plane down)
    - db_restart (Simulates transient database failure)
    - mqtt_restart (Simulates broker disconnect)
    - slm_unavailable (Simulates model outage)
    - control_plane_unavailable (Simulates cloud sync rejection)
    """

    def __init__(self):
        self._network_disconnected: bool = False
        self._db_down: bool = False
        self._mqtt_down: bool = False
        self._slm_down: bool = False
        self._control_plane_down: bool = False

    def set_fault(self, fault_type: str, enabled: bool) -> None:
        if fault_type == "network_disconnect":
            self._network_disconnected = enabled
        elif fault_type == "db_restart":
            self._db_down = enabled
        elif fault_type == "mqtt_restart":
            self._mqtt_down = enabled
        elif fault_type == "slm_unavailable":
            self._slm_down = enabled
        elif fault_type == "control_plane_unavailable":
            self._control_plane_down = enabled
        else:
            raise ValueError(f"Unknown fault type: '{fault_type}'")

        logger.warning(f"FaultInjector state updated: fault='{fault_type}', enabled={enabled}")

    def clear_all_faults(self) -> None:
        self._network_disconnected = False
        self._db_down = False
        self._mqtt_down = False
        self._slm_down = False
        self._control_plane_down = False
        logger.info("FaultInjector: All injected faults cleared.")

    @property
    def is_network_disconnected(self) -> bool:
        return self._network_disconnected

    @property
    def is_db_down(self) -> bool:
        return self._db_down

    @property
    def is_mqtt_down(self) -> bool:
        return self._mqtt_down

    @property
    def is_slm_down(self) -> bool:
        return self._slm_down

    @property
    def is_control_plane_down(self) -> bool:
        return self._control_plane_down


fault_injector = FaultInjector()
