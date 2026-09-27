import hashlib
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional

import jwt
from pydantic import BaseModel

from packages.config import ToolAuthorizationError, settings


class UserRole(str, Enum):
    OPERATOR = "OPERATOR"
    RELIABILITY_ENGINEER = "RELIABILITY_ENGINEER"
    ADMIN = "ADMIN"


class TokenPayload(BaseModel):
    sub: str
    username: str
    role: UserRole
    exp: int


def get_password_hash(password: str) -> str:
    """Deterministic PBKDF2-HMAC-SHA256 password hashing (100% Python 3.14 compatible)."""
    salt = settings.SECRET_KEY.encode("utf-8")[:16]
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100000)
    return derived.hex()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return get_password_hash(plain_password) == hashed_password


def create_access_token(subject: str, username: str, role: UserRole, expires_delta: Optional[timedelta] = None) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode = {"sub": subject, "username": username, "role": role.value, "exp": int(expire.timestamp())}
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return TokenPayload(**payload)
    except jwt.PyJWTError as e:
        raise ValueError(f"Invalid access token: {str(e)}")


TOOL_ROLE_PERMISSIONS: dict[str, set[UserRole]] = {
    "get_asset_history": {UserRole.OPERATOR, UserRole.RELIABILITY_ENGINEER, UserRole.ADMIN},
    "query_cmms_maintenance_logs": {UserRole.RELIABILITY_ENGINEER, UserRole.ADMIN},
    "compare_baseline_metrics": {UserRole.OPERATOR, UserRole.RELIABILITY_ENGINEER, UserRole.ADMIN},
    "list_correlated_assets": {UserRole.OPERATOR, UserRole.RELIABILITY_ENGINEER, UserRole.ADMIN},
    # Backward compatibility mappings
    "get_equipment_telemetry": {UserRole.OPERATOR, UserRole.RELIABILITY_ENGINEER, UserRole.ADMIN},
    "get_anomaly_details": {UserRole.OPERATOR, UserRole.RELIABILITY_ENGINEER, UserRole.ADMIN},
    "get_sensor_specs": {UserRole.OPERATOR, UserRole.RELIABILITY_ENGINEER, UserRole.ADMIN},
    "get_maintenance_history": {UserRole.RELIABILITY_ENGINEER, UserRole.ADMIN},
    "get_similar_past_incidents": {UserRole.RELIABILITY_ENGINEER, UserRole.ADMIN},
}


def verify_tool_authorization(tool_name: str, user_role: UserRole) -> None:
    allowed_roles = TOOL_ROLE_PERMISSIONS.get(tool_name)
    if allowed_roles is None:
        raise ToolAuthorizationError(f"Tool '{tool_name}' has no defined permission mapping.")
    if user_role not in allowed_roles:
        raise ToolAuthorizationError(
            f"Role '{user_role.value}' is not authorized to execute tool '{tool_name}'. Allowed: {[r.value for r in allowed_roles]}"
        )
