from typing import Dict, List

from pydantic import BaseModel


class AssetTopology(BaseModel):
    asset_id: str
    name: str
    asset_type: str  # "motor", "compressor", "pump", "fan"
    zone_id: str
    metrics: List[str]
    nominal_values: Dict[str, float]
    units: Dict[str, str]


PLANT_ZONES = [
    {"zone_id": "ZONE-BAY1", "name": "Primary Pumping & Motor Zone"},
    {"zone_id": "ZONE-BAY2", "name": "Compression & Turbine Zone"},
    {"zone_id": "ZONE-BAY3", "name": "HVAC & Rotating Fan Zone"},
]

SIMULATED_ASSETS: List[AssetTopology] = [
    # ZONE-BAY1: PUMP & MOTOR ASSETS
    AssetTopology(
        asset_id="PUMP-101",
        name="Main Feedwater Centrifugal Pump P-101",
        asset_type="pump",
        zone_id="ZONE-BAY1",
        metrics=["vibration_rms", "bearing_temperature", "discharge_pressure", "flow_rate", "motor_current"],
        nominal_values={
            "vibration_rms": 1.8,
            "bearing_temperature": 45.0,
            "discharge_pressure": 4.2,
            "flow_rate": 120.0,
            "motor_current": 18.0,
        },
        units={
            "vibration_rms": "mm/s",
            "bearing_temperature": "°C",
            "discharge_pressure": "bar",
            "flow_rate": "L/min",
            "motor_current": "A",
        },
    ),
    AssetTopology(
        asset_id="PUMP-102",
        name="Secondary Cooling Water Pump P-102",
        asset_type="pump",
        zone_id="ZONE-BAY1",
        metrics=["vibration_rms", "bearing_temperature", "discharge_pressure", "flow_rate", "motor_current"],
        nominal_values={
            "vibration_rms": 1.5,
            "bearing_temperature": 42.0,
            "discharge_pressure": 3.8,
            "flow_rate": 95.0,
            "motor_current": 15.0,
        },
        units={
            "vibration_rms": "mm/s",
            "bearing_temperature": "°C",
            "discharge_pressure": "bar",
            "flow_rate": "L/min",
            "motor_current": "A",
        },
    ),
    AssetTopology(
        asset_id="PUMP-103",
        name="Auxiliary Chemical Dosing Pump P-103",
        asset_type="pump",
        zone_id="ZONE-BAY1",
        metrics=["vibration_rms", "bearing_temperature", "discharge_pressure", "motor_current"],
        nominal_values={
            "vibration_rms": 0.9,
            "bearing_temperature": 38.0,
            "discharge_pressure": 1.8,
            "motor_current": 5.5,
        },
        units={"vibration_rms": "mm/s", "bearing_temperature": "°C", "discharge_pressure": "bar", "motor_current": "A"},
    ),
    AssetTopology(
        asset_id="MOTOR-01",
        name="High-Voltage Drive Motor M-01",
        asset_type="motor",
        zone_id="ZONE-BAY1",
        metrics=["vibration_rms", "bearing_temperature", "rotational_speed", "motor_current"],
        nominal_values={
            "vibration_rms": 1.2,
            "bearing_temperature": 52.0,
            "rotational_speed": 1480.0,
            "motor_current": 85.0,
        },
        units={"vibration_rms": "mm/s", "bearing_temperature": "°C", "rotational_speed": "RPM", "motor_current": "A"},
    ),
    # ZONE-BAY2: COMPRESSORS & TURBINES
    AssetTopology(
        asset_id="COMPRESSOR-01",
        name="Reciprocating Gas Compressor C-01",
        asset_type="compressor",
        zone_id="ZONE-BAY2",
        metrics=["vibration_rms", "bearing_temperature", "discharge_pressure", "rotational_speed", "motor_current"],
        nominal_values={
            "vibration_rms": 2.2,
            "bearing_temperature": 68.0,
            "discharge_pressure": 12.5,
            "rotational_speed": 2950.0,
            "motor_current": 110.0,
        },
        units={
            "vibration_rms": "mm/s",
            "bearing_temperature": "°C",
            "discharge_pressure": "bar",
            "rotational_speed": "RPM",
            "motor_current": "A",
        },
    ),
    AssetTopology(
        asset_id="COMPRESSOR-02",
        name="Screw Instrument Air Compressor C-02",
        asset_type="compressor",
        zone_id="ZONE-BAY2",
        metrics=["vibration_rms", "bearing_temperature", "discharge_pressure", "motor_current"],
        nominal_values={
            "vibration_rms": 1.6,
            "bearing_temperature": 62.0,
            "discharge_pressure": 8.0,
            "motor_current": 45.0,
        },
        units={"vibration_rms": "mm/s", "bearing_temperature": "°C", "discharge_pressure": "bar", "motor_current": "A"},
    ),
    AssetTopology(
        asset_id="COMPRESSOR-03",
        name="High-Pressure Booster Compressor C-03",
        asset_type="compressor",
        zone_id="ZONE-BAY2",
        metrics=["vibration_rms", "bearing_temperature", "discharge_pressure", "rotational_speed", "motor_current"],
        nominal_values={
            "vibration_rms": 2.5,
            "bearing_temperature": 75.0,
            "discharge_pressure": 25.0,
            "rotational_speed": 3500.0,
            "motor_current": 140.0,
        },
        units={
            "vibration_rms": "mm/s",
            "bearing_temperature": "°C",
            "discharge_pressure": "bar",
            "rotational_speed": "RPM",
            "motor_current": "A",
        },
    ),
    # ZONE-BAY3: FANS & ROTATING EQUIPMENT
    AssetTopology(
        asset_id="FAN-01",
        name="Forced Draft Cooling Fan F-01",
        asset_type="fan",
        zone_id="ZONE-BAY3",
        metrics=["vibration_rms", "bearing_temperature", "rotational_speed", "motor_current"],
        nominal_values={
            "vibration_rms": 1.1,
            "bearing_temperature": 40.0,
            "rotational_speed": 960.0,
            "motor_current": 22.0,
        },
        units={"vibration_rms": "mm/s", "bearing_temperature": "°C", "rotational_speed": "RPM", "motor_current": "A"},
    ),
    AssetTopology(
        asset_id="FAN-02",
        name="Induced Draft Exhaust Blower F-02",
        asset_type="fan",
        zone_id="ZONE-BAY3",
        metrics=["vibration_rms", "bearing_temperature", "rotational_speed", "motor_current"],
        nominal_values={
            "vibration_rms": 1.4,
            "bearing_temperature": 48.0,
            "rotational_speed": 1150.0,
            "motor_current": 30.0,
        },
        units={"vibration_rms": "mm/s", "bearing_temperature": "°C", "rotational_speed": "RPM", "motor_current": "A"},
    ),
    AssetTopology(
        asset_id="MOTOR-02",
        name="HVAC Exhaust Drive Motor M-02",
        asset_type="motor",
        zone_id="ZONE-BAY3",
        metrics=["vibration_rms", "bearing_temperature", "rotational_speed", "motor_current"],
        nominal_values={
            "vibration_rms": 0.8,
            "bearing_temperature": 36.0,
            "rotational_speed": 1440.0,
            "motor_current": 12.0,
        },
        units={"vibration_rms": "mm/s", "bearing_temperature": "°C", "rotational_speed": "RPM", "motor_current": "A"},
    ),
]
