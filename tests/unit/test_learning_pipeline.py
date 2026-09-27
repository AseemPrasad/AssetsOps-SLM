import asyncio
import pytest
from packages.learning.curation import CuratedExample, DataCurationPipeline
from training.configs.training_config import TrainingConfig
from training.dpo.train_dpo import train_dpo
from training.sft.train_lora import export_deployable_model_manifest, train_peft_lora


def test_data_curation_redaction_and_deduplication():
    pipeline = DataCurationPipeline()
    examples = [
        CuratedExample(
            example_id="EX-1",
            user_query="Check pump status at 192.168.1.50 with secret=my_key_123",
            model_version="1.0.0",
            prompt_version="1.0.0",
            initial_response="Server host internal-db.local is operational.",
            feedback_rating=5,
            thumbs_up=True,
            timestamp="2026-09-27T12:00:00Z",
        ),
        # Duplicate example
        CuratedExample(
            example_id="EX-2",
            user_query="Check pump status at 192.168.1.50 with secret=my_key_123",
            model_version="1.0.0",
            prompt_version="1.0.0",
            initial_response="Server host internal-db.local is operational.",
            feedback_rating=5,
            thumbs_up=True,
            timestamp="2026-09-27T12:05:00Z",
        ),
    ]

    curated = pipeline.curate_and_deduplicate(examples)
    assert len(curated) == 1
    assert "[REDACTED_IP]" in curated[0].user_query
    assert "192.168.1.50" not in curated[0].user_query
    assert "[REDACTED_SECRET]" in curated[0].user_query


@pytest.mark.asyncio
async def test_training_and_manifest_evaluation_gate():
    config = TrainingConfig()
    metrics = train_peft_lora(config)
    assert "final_loss" in metrics

    dpo_res = train_dpo(config)
    assert dpo_res["status"] == "COMPLETED"

    # Quality gate rejection test
    with pytest.raises(RuntimeError, match="Model Deployment Rejected"):
        await export_deployable_model_manifest(config, metrics, require_gates_pass=True)

    # Manifest creation when gates pass or bypassed
    manifest = await export_deployable_model_manifest(config, metrics, require_gates_pass=False)
    assert manifest.checksum != ""
    assert manifest.quantization_type == "INT8"
