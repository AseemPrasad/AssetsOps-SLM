"""
Fail-closed error classes and domain exceptions for AssetOps-SLM.
When any exception occurs during SLM parsing, tool resolution, schema validation,
or execution, the system must fail safely and fallback to deterministic evidence.
"""

class AssetOpsBaseError(Exception):
    """Base exception for AssetOps-SLM system errors."""
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

class SLMValidationError(AssetOpsBaseError):
    """Raised when SLM output fails schema validation or produces invalid structure."""
    pass

class UnknownToolError(AssetOpsBaseError):
    """Raised when SLM attempts to invoke a non-existent or disallowed tool."""
    pass

class InvalidToolArgumentsError(AssetOpsBaseError):
    """Raised when tool arguments fail Pydantic validation or exceed length bounds."""
    pass

class ToolAuthorizationError(AssetOpsBaseError):
    """Raised when the current user role lacks RBAC permission for a tool."""
    pass

class ToolExecutionTimeoutError(AssetOpsBaseError):
    """Raised when tool execution exceeds configured timeout budget."""
    pass

class DatabaseAccessError(AssetOpsBaseError):
    """Raised when database query or persistence fails."""
    pass

class SLMLatencyExceededError(AssetOpsBaseError):
    """Raised when SLM generation exceeds configured latency budget."""
    pass

class ModelHealthCheckError(AssetOpsBaseError):
    """Raised when SLM health check fails or model endpoint is unreachable."""
    pass

class AuditIntegrityError(AssetOpsBaseError):
    """Raised when audit log hash chain verification fails (tampering detected)."""
    pass

class ProtocolAccessDeniedError(AssetOpsBaseError):
    """Raised when any SCADA/PLC write attempt is made."""
    pass
