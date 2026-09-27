# Authentication & RBAC Specification

## 1. Authentication Mechanisms

- **Edge Workspace**: Local JWT (JSON Web Token) authentication with RSA-256 signatures.
- **Service-to-Service**: Mutual TLS (mTLS) for edge gateway to control plane communication.

---

## 2. Role-Based Access Control (RBAC) Matrix

| Permission / Action | Operator (`operator`) | Reliability Engineer (`engineer`) | Plant Admin (`admin`) | SLM Service (`service`) |
| :--- | :---: | :---: | :---: | :---: |
| **View Dashboard** | Yes | Yes | Yes | No |
| **Query Investigation** | Yes | Yes | Yes | No |
| **Execute Tool Functions** | Yes | Yes | Yes | Self (Sandboxed) |
| **Acknowledge Anomaly** | Yes | Yes | Yes | No |
| **Update Model / OTA** | No | Yes | Yes | No |
| **Manage RBAC Users** | No | No | Yes | No |
| **Direct Audit Access** | Read-Only | Read-Only | Read-Only | Append-Only |
