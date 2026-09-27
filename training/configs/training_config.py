import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger("assetops.training.config")


class TrainingConfig(BaseModel):
    base_model: str = "Qwen/Qwen2.5-Coder-1.5B"
    revision: str = "main"
    tokenizer: str = "Qwen/Qwen2.5-Coder-1.5B"
    learning_rate: float = 2e-4
    batch_size: int = 4
    gradient_accumulation_steps: int = 4
    epochs: int = 3
    lora_r: int = 8
    lora_alpha: int = 16
    lora_dropout: float = 0.05
    target_modules: list[str] = Field(default_factory=lambda: ["q_proj", "v_proj", "k_proj", "o_proj"])
    evaluation_dataset: str = "training/data/sft_eval.jsonl"
    output_path: str = "training/export/model_adapter"


class ModelManifestArtifact(BaseModel):
    model_id: str
    base_model: str
    finetune_version: str
    dataset_version: str
    training_timestamp: str
    quantization_type: str = "INT8"
    checksum: str
    evaluation_metrics: Dict[str, Any]
    evaluation_passed: bool = True
