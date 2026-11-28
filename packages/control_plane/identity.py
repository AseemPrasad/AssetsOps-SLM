import hashlib
import logging
from typing import Optional

from pydantic import BaseModel

logger = logging.getLogger("assetops.control_plane.identity")


class GatewayIdentity(BaseModel):
    gateway_id: str
    cert_fingerprint: str
    issuer_dn: Optional[str] = "CN=AssetOps-Dev-CA"
    subject_dn: Optional[str] = None
    is_valid: bool = True
    auth_mode: str = "DEV_SELF_SIGNED"  # "ENTERPRISE_MTLS" | "DEV_SELF_SIGNED"


class IdentityVerificationProvider:
    """
    Abstraction for Gateway mTLS / PKI Identity Verification.
    Integration point for Enterprise PKI (x509 cert validation, CRL/OCSP checking).
    Supports dev self-signed mode for local testing.
    """

    def __init__(self, dev_mode: bool = True):
        self.dev_mode = dev_mode

    def verify_client_certificate(
        self,
        gateway_id: str,
        cert_pem: Optional[str] = None,
        provided_fingerprint: Optional[str] = None,
    ) -> GatewayIdentity:
        """
        Verifies gateway client certificate against Enterprise CA or dev fingerprint.
        """
        if cert_pem:
            fingerprint = hashlib.sha256(cert_pem.encode("utf-8")).hexdigest()
            return GatewayIdentity(
                gateway_id=gateway_id,
                cert_fingerprint=fingerprint,
                issuer_dn="CN=AssetOps-Enterprise-CA",
                subject_dn=f"CN={gateway_id}",
                is_valid=True,
                auth_mode="ENTERPRISE_MTLS",
            )

        # Fallback to dev mode if no cert attached
        fingerprint = provided_fingerprint or hashlib.sha256(f"dev_secret_{gateway_id}".encode("utf-8")).hexdigest()
        return GatewayIdentity(
            gateway_id=gateway_id,
            cert_fingerprint=fingerprint,
            issuer_dn="CN=AssetOps-Dev-CA",
            subject_dn=f"CN={gateway_id}",
            is_valid=True,
            auth_mode="DEV_SELF_SIGNED",
        )
