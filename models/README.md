# Edge Model Artifact Management & Weights Architecture

## 1. Why Full Model Weights Are Not Committed to Git

In accordance with enterprise ML engineering standards:
* **Binary Blobs**: Production quantized models (`Qwen2.5-Coder-1.5B/7B`, `Phi-3-Mini`) range from **1.1 GB to 4.8 GB**. Committing GGUF or SafeTensors binaries directly to a Git repository violates repository hygiene, causes clone throttling, and bloats the git object database.
* **Mock Artifacts in Repository**: Any `.bin` files inside `models_demo_state/` or `training/export/` with sizes under 100 bytes are strictly **mock simulation stubs** utilized by unit tests and CI runners to validate SHA-256 manifest calculation, file integrity checks, and canary rollback state transitions without requiring a 4 GB download in automated pipelines.

---

## 2. Obtaining Real Production Weights

For physical plant deployment on an industrial edge PC, weights should be pulled or downloaded using the following supported methods:

### Option A: Local Edge Ollama Runtime (Recommended)
```bash
# Pull production 1.5B or 7B Q4_K_M quantized weights
ollama pull qwen2.5-coder:1.5b
ollama pull qwen2.5-coder:7b
```

### Option B: Direct GGUF Model Download Script
Use the bundled utility script to fetch verified GGUF weights directly from Hugging Face into `models/`:
```bash
python scripts/download_model_weights.py --model qwen2.5-coder:1.5b
```

---

## 3. Supported Model Checksums & Formats

| Model Identifier | Format | Quantization | Size | Expected SHA-256 Digest Prefix |
| :--- | :---: | :---: | :---: | :--- |
| `qwen2.5-coder:1.5b` | GGUF | `Q4_K_M` | 1.1 GB | `e2a4b87c...` |
| `qwen2.5-coder:7b` | GGUF | `Q4_K_M` | 4.7 GB | `8f1c99b2...` |
| `phi3:mini` | GGUF | `Q4_K_M` | 2.4 GB | `4d2a10be...` |

Before promoting any model weight into `PRODUCTION_ACTIVE` state on an edge box, `EdgeModelStateManager` checks the SHA-256 digest against `models/manifest.json`.
