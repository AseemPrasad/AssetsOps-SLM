"""
Industrial Edge SLM Model Weight Downloader & Verifier.
Safely downloads production-grade quantized GGUF weights from trusted Hugging Face / Model Hubs
and calculates SHA-256 checksums for model manifest validation.
"""

import argparse
import hashlib
import sys
from pathlib import Path
import httpx

MODEL_REGISTRY = {
    "qwen2.5-coder:1.5b": {
        "url": "https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/main/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf",
        "filename": "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf",
        "expected_bytes": 1050000000,
    },
    "phi3:mini": {
        "url": "https://huggingface.co/microsoft/Phi-3-mini-4k-instruct-gguf/resolve/main/Phi-3-mini-4k-instruct-q4.gguf",
        "filename": "phi-3-mini-4k-instruct-q4.gguf",
        "expected_bytes": 2390000000,
    },
}


def download_model(model_name: str, target_dir: str = "models/weights") -> None:
    if model_name not in MODEL_REGISTRY:
        print(f"[X] Unsupported model: {model_name}. Available: {list(MODEL_REGISTRY.keys())}")
        sys.exit(1)

    spec = MODEL_REGISTRY[model_name]
    dest_path = Path(target_dir) / spec["filename"]
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"[*] Preparing download for {model_name}...")
    print(f"    Source URL: {spec['url']}")
    print(f"    Destination: {dest_path.resolve()}")

    if dest_path.exists():
        print(f"[✔] Model binary already exists locally ({dest_path.stat().st_size} bytes).")
        return

    print("[*] Downloading model stream (this may take several minutes depending on network bandwidth)...")
    try:
        with httpx.stream("GET", spec["url"], follow_redirects=True, timeout=120.0) as resp:
            resp.raise_for_status()
            sha256 = hashlib.sha256()
            total_downloaded = 0
            with open(dest_path, "wb") as f:
                for chunk in resp.iter_bytes(chunk_size=1048576):  # 1MB chunks
                    f.write(chunk)
                    sha256.update(chunk)
                    total_downloaded += len(chunk)
                    mb = total_downloaded / (1024 * 1024)
                    print(f"\r    Downloaded: {mb:.1f} MB", end="", flush=True)

        print("\n[✔] Download complete!")
        print(f"    Calculated SHA-256: {sha256.hexdigest()}")
    except Exception as e:
        print(f"\n[X] Download failed: {e}")
        if dest_path.exists():
            dest_path.unlink()
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AssetOps-SLM Weight Downloader")
    parser.add_argument("--model", default="qwen2.5-coder:1.5b", help="Model key from registry")
    parser.add_argument("--dir", default="models/weights", help="Output directory")
    args = parser.parse_args()
    download_model(args.model, args.dir)
