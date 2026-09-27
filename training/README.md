# AssetOps-SLM Local Learning & Fine-Tuning Training Documentation

## Overview

The AssetOps-SLM local improvement pipeline captures operational engineering feedback, redacts sensitive data, curates SFT/DPO datasets, and trains PEFT/LoRA adapters without breaking CPU-only development environments.

## Directory Layout

```text
training/
├── data/          # Exported SFT & DPO JSONL datasets
├── sft/           # Supervised Fine-Tuning (PEFT/LoRA) modules
├── dpo/           # Direct Preference Optimization alignment
├── configs/       # Training hyperparameters & model manifests
├── evaluation/    # Mandatory pre-deployment quality gate evaluation
└── export/        # Deployable model adapters & checksum manifests
```

## Workflow & Commands

### 1. Data Curation & Privacy Redaction
Curate raw feedback logs, redact sensitive IP/tokens/emails, deduplicate, and export SFT/DPO JSONL datasets:
```bash
python -c "from packages.learning.curation import DataCurationPipeline, CuratedExample; p = DataCurationPipeline(); p.export_sft_jsonl([], 'training/data/sft.jsonl')"
```

### 2. PEFT/LoRA Fine-Tuning & Deployable Manifest Generation
Execute CPU-safe SFT training and generate an evaluated model manifest artifact:
```bash
python -c "import asyncio; from training.configs.training_config import TrainingConfig; from training.sft.train_lora import train_peft_lora, export_deployable_model_manifest; cfg = TrainingConfig(); m = train_peft_lora(cfg); asyncio.run(export_deployable_model_manifest(cfg, m))"
```

### 3. DPO Alignment
Train preference alignment adapter from engineer feedback corrections:
```bash
python -c "from training.configs.training_config import TrainingConfig; from training.dpo.train_dpo import train_dpo; train_dpo(TrainingConfig())"
```
