import os
import shutil
import pytest
from packages.model_lifecycle.state_manager import EdgeModelStateManager, ModelManifest


@pytest.mark.asyncio
async def test_edge_model_state_manager_promotion_and_rollback(tmp_path):
    manager = EdgeModelStateManager(base_dir=str(tmp_path))

    # 1. Create candidate dummy model file
    candidate_path = os.path.join(str(tmp_path), "candidate.bin")
    with open(candidate_path, "wb") as f:
        f.write(b"MOCK_CANDIDATE_MODEL_WEIGHTS_2026")

    import hashlib
    checksum = hashlib.sha256(b"MOCK_CANDIDATE_MODEL_WEIGHTS_2026").hexdigest()

    manifest = ModelManifest(
        model_id="MOD-QWEN-2.5-CODER",
        version="2.0.0",
        checksum=checksum,
    )

    # 2. Test Checksum & Promotion
    res = await manager.update_model_sequence(candidate_path, manifest)
    assert res["status"] == "PROMOTED"
    assert os.path.exists(os.path.join(manager.active_dir, "manifest.json"))

    # 3. Test Automatic Rollback Execution
    rollback_res = manager.rollback_to_fallback()
    assert rollback_res["status"] == "ROLLED_BACK"
