class AssetOpsBaseError(Exception):
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class SLMValidationError(AssetOpsBaseError):
    pass


class UnknownToolError(AssetOpsBaseError):
    pass


class InvalidToolArgumentsError(AssetOpsBaseError):
    pass


class ToolAuthorizationError(AssetOpsBaseError):
    pass


class ToolExecutionTimeoutError(AssetOpsBaseError):
    pass


class DatabaseAccessError(AssetOpsBaseError):
    pass


class SLMLatencyExceededError(AssetOpsBaseError):
    pass


class ModelHealthCheckError(AssetOpsBaseError):
    pass


class AuditIntegrityError(AssetOpsBaseError):
    pass


class ProtocolAccessDeniedError(AssetOpsBaseError):
    pass
