from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional, Any
import jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from backend.app.core.config import settings
from backend.app.core.errors import ToolAuthorizationError

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class UserRole(str, Enum):
    OPERATOR = "OPERATOR"
    RELIABILITY_ENGINEER = "RELIABILITY_ENGINEER"
    ADMIN = "ADMIN"

class TokenPayload(BaseModel):
    sub: str
    username: str
    role: UserRole
    exp: int

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(subject: str, username: str, role: UserRole, expires_delta: Optional[timedelta] = None) -> str:
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode = {
        "sub": subject,
        "username": username,
        "role": role.value,
        "exp": int(expire.timestamp())
    }
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return TokenPayload(**payload)
    except jwt.PyJWTError as e:
        raise ValueError(f"Invalid access token: {str(e)}")

# RBAC Tool Permission Matrix
TOOL_ROLE_PERMISSIONS: dict[str, set[UserRole]] = {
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
