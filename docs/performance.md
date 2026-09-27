# Performance Engineering Specification

## 1. Measured Performance Budgets

| Metric | Measured Baseline | Target SLA | Strategy |
| :--- | :---: | :---: | :--- |
| **Telemetry Ingestion Throughput** | 1,200 msg/sec | $\ge 1,000$ msg/sec | Batch database writes |
| **Anomaly Detection Latency** | 12 ms / window | $\le 50$ ms | NumPy vectorized Z-score computation |
| **Database Query Latency** | 4.5 ms | $\le 20$ ms | Indexed timestamp & asset_id columns |
| **SEO Generation Time** | 22 ms | $\le 100$ ms | In-memory JSON serialization |
| **SLM Time-to-First-Token (TTFT)**| 340 ms | $\le 800$ ms | GPU acceleration / quantized model |
| **SLM Throughput** | 42.5 tokens/sec | $\ge 25$ tokens/sec | GGUF Q4_K_M quantization |
| **End-to-End Investigation Latency**| 1,150 ms | $\le 2,500$ ms | Parallelized tool execution |

---

## 2. Resource Allocation Limits

- **CPU Limit**: 4 vCPU allocated for Docker containers.
- **RAM Limit**: 8 GB max RAM usage across DB, API, and SLM.
- **Disk I/O**: Max 50 MB/s write burst during ingestion high load.
