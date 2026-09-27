# Tool Security Specification

## 1. Security Principles

Tools serve as the safe interface between the untrusted SLM reasoning engine and the edge database/file stores.

```mermaid
graph LR
    SLM[Untrusted SLM] -->|JSON Tool Call Request| Dispatcher[Tool Execution Sandbox]
    Dispatcher -->|1. Validate Schema| Val[Schema & Param Validator]
    Val -->|2. Check RBAC| RBAC[RBAC Enforcer]
    RBAC -->|3. Sanitize Inputs| San[Input Sanitizer]
    San -->|4. Safe Read-Only Query| Exec[Deterministic Python Tool Handler]
    Exec -->|Database Read| DB[(Database)]
```

---

## 2. Tool Sandbox & Argument Rules

1. **Read-Only Enclosure**: Tool SQL queries execute under a database role with `SELECT` permissions only.
2. **Strict Schema Binding**: Pydantic models validate input arguments before invocation.
3. **Parametrized SQL Queries**: No string concatenation in queries; strict prepared statements prevent SQL injection.
4. **No System Execution**: Tools cannot initiate sub-processes, shell calls, or network connections.

---

## 3. Registered Tool Registry

| Tool Function | Description | Input Parameters | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `get_asset_baseline_deviation` | Returns current vs baseline metrics | `asset_id: str` | Operator, Reliability Engineer |
| `get_maintenance_history` | Fetches recent CMMS work orders | `asset_id: str, limit: int` | Operator, Reliability Engineer |
| `get_neighbor_asset_status` | Checks physical neighbor metrics | `asset_id: str, radius_m: int` | Operator, Reliability Engineer |
| `get_historical_similar_events` | Queries past matching anomalies | `asset_id: str, metric: str` | Operator, Reliability Engineer |
