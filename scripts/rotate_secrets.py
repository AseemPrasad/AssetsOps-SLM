"""
Secret Rotation and Cryptographic Key Generator for Edge Industrial Deployments.
Generates cryptographically random 256-bit keys and safely updates or templates .env.
"""

import secrets
from pathlib import Path


def rotate_secrets(env_path: str = ".env") -> None:
    p = Path(env_path)
    new_secret = secrets.token_urlsafe(48)  # 384-bit entropy

    if not p.exists():
        print(f"Creating fresh {env_path} with cryptographically hardened secrets...")
        template = f"""# Edge Production Environment Configuration
ENVIRONMENT=production
DEBUG=false
SECRET_KEY={new_secret}
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480

DATABASE_URL=sqlite+aiosqlite:///./assetops_slm.db

MQTT_BROKER_HOST=localhost
MQTT_BROKER_PORT=1883
MQTT_TLS_ENABLED=false

SLM_PROVIDER=mock
SLM_BASE_URL=http://localhost:11434
SLM_MODEL_NAME=qwen2.5-coder:1.5b

CMMS_ACTIVE_SYSTEM=LOCAL_EDGE_BUFFER
"""
        p.write_text(template, encoding="utf-8")
        print(f"[✔] Initialized {env_path} with production-grade SECRET_KEY.")
        return

    content = p.read_text(encoding="utf-8")
    lines = content.splitlines()
    updated = False
    new_lines = []
    for line in lines:
        if line.startswith("SECRET_KEY="):
            new_lines.append(f"SECRET_KEY={new_secret}")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(f"SECRET_KEY={new_secret}")

    p.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    print(f"[✔] Successfully rotated SECRET_KEY in {env_path}.")


if __name__ == "__main__":
    rotate_secrets()
