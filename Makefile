.PHONY: help install test lint format docker-up docker-down seed

help:
	@echo "AssetOps-SLM Command Tasks:"
	@echo "  make install     - Install backend and frontend dependencies"
	@echo "  make test        - Run backend pytest test suite"
	@echo "  make lint        - Run ruff check and formatting checks"
	@echo "  make format      - Format code with ruff"
	@echo "  make docker-up   - Start Docker Compose dev environment"
	@echo "  make docker-down - Stop Docker Compose environment"
	@echo "  make seed        - Run database seed script"

install:
	pip install -e .[dev]
	cd apps/web && npm install

test:
	python -m pytest tests/

lint:
	ruff check .

format:
	ruff format .

docker-up:
	docker-compose -f deployment/docker/docker-compose.yml up -d --build

docker-down:
	docker-compose -f deployment/docker/docker-compose.yml down

seed:
	python database/seeds/seed.py
