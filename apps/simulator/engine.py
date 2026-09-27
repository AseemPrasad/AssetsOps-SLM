import math
import random
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel

from apps.simulator.plant_topology import SIMULATED_ASSETS, AssetTopology


class OperatingState(str, Enum):
    NORMAL = "NORMAL"
    STARTUP = "STARTUP"
    SHUTDOWN = "SHUTDOWN"
    HIGH_LOAD = "HIGH_LOAD"
    IDLE = "IDLE"
    DEGRADED = "DEGRADED"


class ActiveScenario(BaseModel):
    scenario_type: str
    target_asset: str
    target_metric: Optional[str] = None
    start_step: int
    duration_steps: int
    intensity: float = 1.0


class SimulatedTelemetryPoint(BaseModel):
    sensor_id: str
    asset_id: str
    zone_id: str
    timestamp: datetime
    metric_name: str
    value: float
    unit: str
    operating_state: OperatingState
    is_anomaly: bool = False
    anomaly_scenario: Optional[str] = None


class DeterministicPlantSimulator:
    """
    Deterministic Industrial Plant Telemetry Simulator.
    Simulates 3 zones, 10+ rotating equipment assets, 6 operating states, and 10 anomaly scenarios.
    """

    def __init__(self, seed: int = 42):
        self.seed = seed
        self._rng = random.Random(seed)
        self.assets: Dict[str, AssetTopology] = {a.asset_id: a for a in SIMULATED_ASSETS}
        self.operating_states: Dict[str, OperatingState] = {a_id: OperatingState.NORMAL for a_id in self.assets}
        self.step_counters: Dict[str, int] = {a_id: 0 for a_id in self.assets}
        self.stale_cache: Dict[str, Dict[str, float]] = {}
        self.active_scenarios: List[ActiveScenario] = []

    def set_operating_state(self, asset_id: str, state: OperatingState) -> None:
        if asset_id in self.operating_states:
            self.operating_states[asset_id] = state

    def inject_scenario(
        self,
        scenario_type: str,
        target_asset: str,
        target_metric: Optional[str] = None,
        duration_steps: int = 50,
        intensity: float = 1.0,
    ) -> None:
        current_step = self.step_counters.get(target_asset, 0)
        self.active_scenarios.append(
            ActiveScenario(
                scenario_type=scenario_type,
                target_asset=target_asset,
                target_metric=target_metric,
                start_step=current_step,
                duration_steps=duration_steps,
                intensity=intensity,
            )
        )

    def generate_asset_step(self, asset_id: str, timestamp: Optional[datetime] = None) -> List[SimulatedTelemetryPoint]:
        if asset_id not in self.assets:
            return []

        asset = self.assets[asset_id]
        if timestamp is None:
            timestamp = datetime.now(timezone.utc)

        step = self.step_counters[asset_id]
        self.step_counters[asset_id] = step + 1
        state = self.operating_states[asset_id]

        points: List[SimulatedTelemetryPoint] = []

        for metric in asset.metrics:
            nominal = asset.nominal_values[metric]
            unit = asset.units[metric]

            # 1. Base State Multipliers
            val = nominal
            noise_std = nominal * 0.02

            if state == OperatingState.HIGH_LOAD:
                val *= 1.3
            elif state == OperatingState.IDLE:
                val *= 0.4 if metric != "bearing_temperature" else 0.8
            elif state == OperatingState.DEGRADED:
                val *= 1.4 if metric in ["vibration_rms", "bearing_temperature"] else 1.1
                noise_std *= 2.5
            elif state == OperatingState.STARTUP:
                progress = min(1.0, (step % 20) / 20.0)
                if metric == "rotational_speed":
                    val = nominal * progress
                elif metric == "motor_current":
                    val = nominal * (2.2 if progress < 0.3 else 1.0)
            elif state == OperatingState.SHUTDOWN:
                progress = max(0.0, 1.0 - (step % 20) / 20.0)
                if metric in ["rotational_speed", "motor_current", "flow_rate"]:
                    val = nominal * progress

            # Harmonic sinusoidal wave + Gaussian noise
            harmonic = 0.03 * nominal * math.sin(step * 0.15)
            noise = self._rng.gauss(0, noise_std)
            val += harmonic + noise

            is_anom = False
            scenario_name = None
            point_timestamp = timestamp

            # 2. Evaluate Active Scenarios
            for sc in self.active_scenarios:
                elapsed = step - sc.start_step
                if elapsed < 0 or elapsed > sc.duration_steps:
                    continue

                # Zone cascading logic
                target_match = False
                if sc.target_asset == asset_id:
                    target_match = True
                elif sc.scenario_type == "cascading_zone_disturbance":
                    target_asset_obj = self.assets.get(sc.target_asset)
                    if target_asset_obj and target_asset_obj.zone_id == asset.zone_id:
                        target_match = True

                if not target_match:
                    continue

                if (
                    sc.target_metric
                    and sc.target_metric != metric
                    and sc.scenario_type not in ["multi_signal_correlated_anomaly", "cascading_zone_disturbance"]
                ):
                    continue

                is_anom = True
                scenario_name = sc.scenario_type

                # Implement 10 Anomaly Scenarios
                if sc.scenario_type == "gradual_vibration_degradation" and metric == "vibration_rms":
                    val += nominal * (elapsed / sc.duration_steps) * 3.5 * sc.intensity

                elif sc.scenario_type == "temperature_drift" and metric == "bearing_temperature":
                    val += (elapsed * 0.8) * sc.intensity

                elif sc.scenario_type == "current_increase" and metric == "motor_current":
                    val += nominal * (elapsed / sc.duration_steps) * 1.5 * sc.intensity

                elif sc.scenario_type == "sudden_spike":
                    if elapsed == 5 or elapsed == 15:
                        val *= 4.0 * sc.intensity

                elif sc.scenario_type == "sensor_dropout":
                    val = 0.0

                elif sc.scenario_type == "stale_sensor":
                    if asset_id not in self.stale_cache:
                        self.stale_cache[asset_id] = {}
                    if metric not in self.stale_cache[asset_id]:
                        self.stale_cache[asset_id][metric] = round(val, 3)
                    val = self.stale_cache[asset_id][metric]

                elif sc.scenario_type == "timestamp_delay":
                    point_timestamp = timestamp - timedelta(seconds=120)

                elif sc.scenario_type == "multi_signal_correlated_anomaly":
                    if metric in ["vibration_rms", "bearing_temperature", "motor_current"]:
                        val += nominal * (elapsed / sc.duration_steps) * 2.0 * sc.intensity

                elif sc.scenario_type == "cascading_zone_disturbance":
                    val += nominal * (elapsed / sc.duration_steps) * 1.8 * sc.intensity

                elif sc.scenario_type == "recurring_anomaly":
                    if (elapsed % 10) == 0:
                        val *= 3.0 * sc.intensity

            val = max(0.0, round(val, 3))
            sensor_id = f"SENS-{metric[:3].upper()}-{asset_id}"

            points.append(
                SimulatedTelemetryPoint(
                    sensor_id=sensor_id,
                    asset_id=asset_id,
                    zone_id=asset.zone_id,
                    timestamp=point_timestamp,
                    metric_name=metric,
                    value=val,
                    unit=unit,
                    operating_state=state,
                    is_anomaly=is_anom,
                    anomaly_scenario=scenario_name,
                )
            )

        return points

    def step_entire_plant(self, timestamp: Optional[datetime] = None) -> List[SimulatedTelemetryPoint]:
        all_points: List[SimulatedTelemetryPoint] = []
        for asset_id in self.assets:
            all_points.extend(self.generate_asset_step(asset_id, timestamp=timestamp))
        return all_points
