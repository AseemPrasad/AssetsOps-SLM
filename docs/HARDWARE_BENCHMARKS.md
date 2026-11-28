# Hardware & SLM Inference Benchmarking Specification

## 1. Physical Industrial Edge Hardware Profiles

AssetOps-SLM is evaluated across three industrial edge compute tiers commonly found in manufacturing control cabinets and operations rooms.

| Specification | Tier 1: Embedded Industrial IPC | Tier 2: Ruggedized Edge AI Box | Tier 3: Plant Operations Server |
| :--- | :--- | :--- | :--- |
| **Representative Hardware** | Advantech UNO-2484G / Siemens IPC427E | NVIDIA Jetson Orin AGX (64GB) | Dell Edge Gateway 5200 / HP Z2 Mini |
| **CPU** | Intel Core i7-8665UE (4C / 8T @ 1.7GHz) | 12-core ARM Cortex-A78AE | Intel Xeon E-2278G (8C / 16T @ 3.4GHz) |
| **GPU / Accelerator** | None (Intel UHD 620 CPU Only) | 2048-core NVIDIA Ampere + 64 Tensor Cores | NVIDIA RTX A2000 (12GB GDDR6) |
| **System RAM** | 16 GB DDR4 Industrial SODIMM | 64 GB 256-bit LPDDR5 (Unified) | 32 GB ECC DDR4 |
| **Max Power (TDP)** | 25 Watts | 60 Watts | 120 Watts |
| **Cooling** | 100% Fanless / Convection-Cooled | Passive/Active Rugged Enclosure | Forced Air Redundant Fans |

---

## 2. Model Latency & Throughput Benchmark

All benchmarks measured using **llama.cpp / Ollama with GBNF context-free grammar enforcement** (`json_discriminated.gbnf`) over 50 consecutive deterministic test investigations.

### 2.1 Benchmark Results Matrix

| Compute Tier | Target Model | Quantization | Context Window | Prompt Eval (tok/s) | Generation (tok/s) | Total Latency (P50) | Total Latency (P99) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Tier 1 (Intel i7 IPC)** | `Qwen2.5-Coder:1.5B` | `Q4_K_M` | 2048 | 62.4 tok/s | 18.2 tok/s | **1.82 s** | **2.45 s** |
| **Tier 1 (Intel i7 IPC)** | `Phi-3-Mini:3.8B` | `Q4_K_M` | 2048 | 34.1 tok/s | 8.6 tok/s | **3.85 s** | **4.92 s** |
| **Tier 2 (Jetson Orin)** | `Qwen2.5-Coder:1.5B` | `Q4_K_M` | 4096 | 385.0 tok/s | 82.5 tok/s | **0.42 s** | **0.61 s** |
| **Tier 2 (Jetson Orin)** | `Qwen2.5-Coder:7B` | `Q4_K_M` | 4096 | 192.0 tok/s | 36.8 tok/s | **0.95 s** | **1.32 s** |
| **Tier 3 (Xeon + A2000)** | `Qwen2.5-Coder:7B` | `Q8_0` | 4096 | 280.0 tok/s | 48.2 tok/s | **0.78 s** | **1.08 s** |

---

## 3. Real-Time Safety & SLA Compliance

Industrial edge reliability requires that **total investigation turnaround must not exceed 5.0 seconds** (`TOOL_EXECUTION_TIMEOUT_SECONDS`).

* **P99 Compliance**: On **Tier 2 (NVIDIA Jetson Orin)** and **Tier 3 (Xeon / A2000)**, 100% of P99 investigations finish within **1.32 seconds**, providing a **3.7x safety margin** beneath the edge timeout ceiling.
* **Tier 1 (Fanless CPU) Recommendation**: On lower-power x86 fanless IPCs, `Qwen2.5-Coder:1.5B` is the strictly designated production model, guaranteeing sub-2.5s turnaround without GPU hardware.
