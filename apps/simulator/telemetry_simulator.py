import math
import random
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class TelemetryPoint(BaseModel):
    equipment_id: str
    timestamp: datetime
    metric_name: str
    value: float
    unit: str
    raw_metadata: Dict[str, Any] = {}


class IndustrialTelemetrySimulator:
    def __init__(self, seed: Optional[int] = None):
        self._rng = random.Random(seed)
        self.step_counter: Dict[str, int] = {}
        self.active_anomalies: Dict[str, str] = {}

    def set_anomaly(self, equipment_id: str, anomaly_type: Optional[str]) -> None:
        if anomaly_type is None:
            self.active_anomalies.pop(equipment_id, None)
        else:
            self.active_anomalies[equipment_id] = anomaly_type

    def generate_step(self, equipment_id: str, timestamp: Optional[datetime] = None) -> List[TelemetryPoint]:
        if timestamp is None:
            timestamp = datetime.now(timezone.utc)

        step = self.step_counter.get(equipment_id, 0)
        self.step_counter[equipment_id] = step + 1

        anomaly = self.active_anomalies.get(equipment_id)
        points: List[TelemetryPoint] = []

        if equipment_id == "PUMP-101":
            vib = 1.8 + 0.2 * math.sin(step * 0.1) + self._rng.gauss(0, 0.05)
            temp = 45.0 + 0.5 * math.sin(step * 0.05) + self._rng.gauss(0, 0.1)
            press = 4.2 + 0.1 * math.sin(step * 0.2) + self._rng.gauss(0, 0.02)
            flow = 120.0 + 1.0 * math.sin(step * 0.15) + self._rng.gauss(0, 0.3)
            current = 18.0 + 0.3 * math.sin(step * 0.1) + self._rng.gauss(0, 0.05)

            if anomaly == "BEARING_DEGRADATION":
                multiplier = 1.0 + (step % 50) * 0.08
                vib *= multiplier
                temp += (step % 50) * 0.7
            elif anomaly == "CAVITATION":
                press += self._rng.uniform(-1.5, 1.5)
                flow *= 0.65
                vib *= 1.8
            elif anomaly == "THERMAL_RUNAWAY":
                temp += (step % 50) * 1.5
                current += (step % 50) * 0.4

            points.extend(
                [
                    TelemetryPoint(
                        equipment_id=equipment_id,
                        timestamp=timestamp,
                        metric_name="vibration_rms",
                        value=round(max(0.0, vib), 3),
                        unit="mm/s",
                    ),
                    TelemetryPoint(
                        equipment_id=equipment_id,
                        timestamp=timestamp,
                        metric_name="bearing_temperature",
                        value=round(max(0.0, temp), 2),
                        unit="°C",
                    ),
                    TelemetryPoint(
                        equipment_id=equipment_id,
                        timestamp=timestamp,
                        metric_name="discharge_pressure",
                        value=round(max(0.0, press), 3),
                        unit="bar",
                    ),
                    TelemetryPoint(
                        equipment_id=equipment_id,
                        timestamp=timestamp,
                        metric_name="flow_rate",
                        value=round(max(0.0, flow), 2),
                        unit="L/min",
                    ),
                    TelemetryPoint(
                        equipment_id=equipment_id,
                        timestamp=timestamp,
                        metric_name="motor_current",
                        value=round(max(0.0, current), 2),
                        unit="A",
                    ),
                ]
            )
        else:
            vib = 1.2 + self._rng.gauss(0, 0.05)
            press = 12.0 + self._rng.gauss(0, 0.1)
            points.extend(
                [
                    TelemetryPoint(
                        equipment_id=equipment_id,
                        timestamp=timestamp,
                        metric_name="vibration_rms",
                        value=round(max(0.0, vib), 3),
                        unit="mm/s",
                    ),
                    TelemetryPoint(
                        equipment_id=equipment_id,
                        timestamp=timestamp,
                        metric_name="discharge_pressure",
                        value=round(max(0.0, press), 3),
                        unit="bar",
                    ),
                ]
            )

        return points
