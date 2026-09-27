# Developer Setup & Contribution Guide

## 1. Prerequisites

- Python 3.10+
- Node.js 18+ and npm
- Docker Desktop or Docker Engine 20.10+
- Git

---

## 2. Local Environment Setup

```bash
# 1. Clone workspace repository
git clone https://github.com/assetops/assetops-slm.git
cd AssetOps-SLM

# 2. Set up Python virtual environment
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Set up Frontend dependencies
cd frontend
npm install
cd ..
```

---

## 3. Running Test Suites

```bash
# Run backend contract and unit tests
pytest tests/ -v

# Run golden evaluation test suite
python -m apps.evaluation.runner --vectors tests/golden_vectors.json
```

---

## 4. Running Local End-to-End Simulation Demo

```bash
# Execute deterministic workflow simulation
python scripts/demo.py
```
