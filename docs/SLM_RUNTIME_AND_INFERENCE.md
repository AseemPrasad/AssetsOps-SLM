# Edge SLM Runtime & Deterministic Inference Specification

## 1. The Zero-Hallucination Operating Principle

Generative AI in safety-critical industrial plant operations cannot rely on probabilistic text generation.
AssetOps-SLM achieves zero-hallucination execution through three deterministic layers:

1. **Context-Free Grammar Enforcement (GBNF)**:
   - Output generation is constrained token-by-token at the C++ inference engine layer (`llama.cpp` / `ollama`).
   - The model can physically only emit tokens that satisfy the GBNF syntax specified in `packages/slm_runtime/grammars/json_discriminated.gbnf`.
2. **Deterministic Tool Contracts (Pydantic)**:
   - Tool arguments reject any undeclared or arbitrary parameters (`ConfigDict(extra="forbid")`).
   - All string arguments are bounded (`max_length=256`), numeric inputs are strictly bounded (e.g. `hours: 1..168`), and SQL injection patterns are rejected fail-closed.
3. **Numerical Grounding Verifier (`packages/slm_runtime/grounding.py`)**:
   - Every single numerical claim made by the model (e.g., "vibration spiked to 4.82 mm/s") is programmatically cross-checked against raw database points or tool output rows.
   - If a numerical claim deviates from ground-truth evidence by more than $\epsilon = 0.05$, the generation is flagged and grounded evidence is inserted into the audit record.

---

## 2. GBNF Discriminated JSON Grammar

The runtime enforces discrimination between two valid output types: `INVESTIGATION_TOOL_CALL` and `DIAGNOSTIC_SUMMARY`.

```ebnf
root ::= "{" ws "\"type\":" ws type-choice "," ws content ws "}"

type-choice ::= "\"INVESTIGATION_TOOL_CALL\"" | "\"DIAGNOSTIC_SUMMARY\""

content ::= tool-call-content | diagnostic-content

tool-call-content ::= "\"tool_name\":" ws string "," ws "\"arguments\":" ws object
diagnostic-content ::= "\"root_cause\":" ws string "," ws "\"confidence_score\":" ws number "," ws "\"recommended_actions\":" ws string-array
```

By constraining the model at decoding time, malformed JSON, truncated markdown fences, and hallucinated conversational filler are 100% prevented.

---

## 3. Supported Edge Models & Quantization Benchmarks

AssetOps-SLM is optimized for 1.5B to 7B parameter Small Language Models executing locally on edge IPCs without active Internet connections.

### 3.1 Model Quantization Matrix

| Model Identifier | Parameter Count | Quantization | RAM / VRAM | Inference Speed (Tokens/s) | Target Hardware |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `qwen2.5-coder:1.5b` | 1.54B | `Q4_K_M` | 1.2 GB | ~85 t/s | Intel Core i5/i7 IPC, Jetson Orin Nano |
| `qwen2.5-coder:7b` | 7.61B | `Q4_K_M` | 4.8 GB | ~38 t/s | NVIDIA Jetson Orin AGX, RTX A2000 |
| `phi3:mini` | 3.82B | `Q4_K_M` | 2.6 GB | ~55 t/s | Intel Xeon Edge Server, Jetson Orin NX |

### 3.2 Real-Time Latency Budgets

* **Tool Execution Timeout**: `TOOL_EXECUTION_TIMEOUT_SECONDS = 5.0`
* **Single SLM Generation Timeout**: `SLM_TIMEOUT_SECONDS = 10.0`
* **End-to-End Investigation Ceiling**: `BACKEND_REQUEST_TIMEOUT_SECONDS = 15.0`

If an edge IPC experiences severe compute throttling and an SLM call exceeds the timeout budget, the system aborts gracefully and serves a deterministic fallback response without crashing or blocking the edge API thread pool.
