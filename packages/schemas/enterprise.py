from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class ISA95AssetLocation(BaseModel):
    """
    ISA-95 / Enterprise Physical Hierarchy Mapping.
    Enterprise -> Site -> Area -> Work Center -> Equipment
    """

    enterprise_id: str = "GLOBAL-ENERGY-CORP"
    site_id: str = "SITE-BAYTOWN-TX"
    area_id: str = "AREA-HYDROCRACKER-02"
    work_center_id: str = "BAY-04-PUMP-SKID"
    equipment_id: str  # Maps to Asset.asset_id
    equipment_name: str
    criticality_tier: str = "TIER_1_CRITICAL"  # TIER_1_CRITICAL, TIER_2_ESSENTIAL, TIER_3_BALANCE_OF_PLANT

    @property
    def full_hierarchical_path(self) -> str:
        return f"{self.enterprise_id}/{self.site_id}/{self.area_id}/{self.work_center_id}/{self.equipment_id}"


# Seed plant hierarchy lookup table for instant zero-DB-lookup speed
KNOWN_PLANT_TOPOLOGY: Dict[str, ISA95AssetLocation] = {
    "PUMP-101": ISA95AssetLocation(
        equipment_id="PUMP-101",
        equipment_name="Hydrocracker Feed Pump 101",
        criticality_tier="TIER_1_CRITICAL",
    ),
    "TURBINE-202": ISA95AssetLocation(
        equipment_id="TURBINE-202",
        equipment_name="Steam Expander Turbine 202",
        criticality_tier="TIER_1_CRITICAL",
    ),
    "COMPRESSOR-303": ISA95AssetLocation(
        equipment_id="COMPRESSOR-303",
        equipment_name="Hydrogen Recycle Compressor 303",
        criticality_tier="TIER_1_CRITICAL",
    ),
}


def resolve_asset_topology(asset_id: str) -> ISA95AssetLocation:
    if asset_id in KNOWN_PLANT_TOPOLOGY:
        return KNOWN_PLANT_TOPOLOGY[asset_id]
    return ISA95AssetLocation(
        equipment_id=asset_id,
        equipment_name=f"Plant Asset {asset_id}",
        criticality_tier="TIER_2_ESSENTIAL",
    )
