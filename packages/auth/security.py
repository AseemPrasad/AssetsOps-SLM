import hashlib
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Dict, List, Optional, Set

import jwt
from pydantic import BaseModel

from packages.config import ToolAuthorizationError, settings


class UserRole(str, Enum):
    TECHNICIAN = "TECHNICIAN"
    ENGINEER = "ENGINEER"
    ADMIN = "ADMIN"
    # Backward-compatibility aliases
    OPERATOR = "TECHNICIAN"
    RELIABILITY_ENGINEER = "ENGINEER"


class Permission(str, Enum):
    # Technician permissions
    GET_ASSET_HISTORY = "get_asset_history"
    COMPARE_BASELINE_METRICS = "compare_baseline_metrics"
    # Engineer permissions
    QUERY_CMMS_MAINTENANCE_LOGS = "query_cmms_maintenance_logs"
    LIST_CORRELATED_ASSETS = "list_correlated_assets"
    # Admin permissions
    ADMIN_FUNCTIONS = "admin_functions"
    FLEET_CONFIG_OPERATIONS = "fleet_config_operations"


# Permissions mapped per role (Independent permission design)
ROLE_PERMISSIONS: Dict[UserRole, Set[Permission]] = {
    UserRole.TECHNICIAN: {
        Permission.GET_ASSET_HISTORY,
        Permission.COMPARE_BASELINE_METRICS,
    },
    UserRole.ENGINEER: {
        Permission.GET_ASSET_HISTORY,
        Permission.COMPARE_BASELINE_METRICS,
        Permission.QUERY_CMMS_MAINTENANCE_LOGS,
        Permission.LIST_CORRELATED_ASSETS,
    },
    UserRole.ADMIN: {
        Permission.GET_ASSET_HISTORY,
        Permission.COMPARE_BASELINE_METRICS,
        Permission.QUERY_CMMS_MAINTENANCE_LOGS,
        Permission.LIST_CORRELATED_ASSETS,
        Permission.ADMIN_FUNCTIONS,
        Permission.FLEET_CONFIG_OPERATIONS,
    },
}

# Mapping tools to explicit permissions
TOOL_PERMISSIONS: Dict[str, Permission] = {
    "get_asset_history": Permission.GET_ASSET_HISTORY,
    "compare_baseline_metrics": Permission.COMPARE_BASELINE_METRICS,
    "query_cmms_maintenance_logs": Permission.QUERY_CMMS_MAINTENANCE_LOGS,
    "list_correlated_assets": Permission.LIST_CORRELATED_ASSETS,
    # Legacy aliases
    "get_equipment_telemetry": Permission.GET_ASSET_HISTORY,
    "get_anomaly_details": Permission.GET_ASSET_HISTORY,
    "get_sensor_specs": Permission.GET_ASSET_HISTORY,
    "get_maintenance_history": Permission.QUERY_CMMS_MAINTENANCE_LOGS,
    "get_similar_past_incidents": Permission.QUERY_CMMS_MAINTENANCE_LOGS,
}


class TokenPayload(BaseModel):
    sub: str
    username: str
    role: UserRole
    exp: int
    allowed_zones: Optional[List[str]] = None


def get_password_hash(password: str) -> str:
    """Deterministic PBKDF2-HMAC-SHA256 password hashing."""
    salt = settings.SECRET_KEY.encode("utf-8")[:16]
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100000)
    return derived.hex()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return get_password_hash(plain_password) == hashed_password


def create_access_token(
    subject: str,
    username: str,
    role: UserRole,
    expires_delta: Optional[timedelta] = None,
    allowed_zones: Optional[List[str]] = None,
) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode = {
        "sub": subject,
        "username": username,
        "role": role.value,
        "exp": int(expire.timestamp()),
        "allowed_zones": allowed_zones,
    }
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        role_str = payload.get("role")
        # Normalize legacy roles
        if role_str == "OPERATOR":
            role_val = UserRole.TECHNICIAN
        elif role_str == "RELIABILITY_ENGINEER":
            role_val = UserRole.ENGINEER
        else:
            role_val = UserRole(role_str)
        
        payload["role"] = role_val
        return TokenPayload(**payload)
    except jwt.PyJWTError as e:
        raise ValueError(f"Invalid access token: {str(e)}")


def verify_tool_authorization(tool_name: str, user_role: UserRole) -> None:
    required_permission = TOOL_PERMISSIONS.get(tool_name)
    if required_permission is None:
        raise ToolAuthorizationError(f"Tool '{tool_name}' has no defined permission mapping.")
    
    user_perms = ROLE_PERMISSIONS.get(user_role, set())
    if required_permission not in user_perms:
        raise ToolAuthorizationError(
            f"Role '{user_role.value}' lacks required permission '{required_permission.value}' to execute tool '{tool_name}'."
        )
