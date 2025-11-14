.PHONY: help install test lint format clean docker-build docker-run docker-stop docker-logs dev

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-20s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dependencies
	pip install -r requirements.txt

test: ## Run tests
	pytest tests/ -v

test-cov: ## Run tests with coverage
	pytest tests/ -v --cov=src --cov-report=html --cov-report=term

lint: ## Run linting
	flake8 src/ tests/ --max-line-length=120 --extend-ignore=E203,W503
	mypy src/ --ignore-missing-imports

format: ## Format code with black
	black src/ tests/ --line-length=100
	isort src/ tests/

clean: ## Clean up cache and build files
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	rm -rf htmlcov/
	rm -rf dist/
	rm -rf build/

docker-build: ## Build Docker image
	docker-compose build

docker-run: ## Run Docker container
	docker-compose up -d

docker-stop: ## Stop Docker container
	docker-compose down

docker-logs: ## View Docker logs
	docker-compose logs -f

docker-shell: ## Open shell in running container
	docker-compose exec recipe-enrichment /bin/bash

# Batch enrichment Docker commands
docker-batch-build: ## Build batch enrichment Docker image
	docker build -f Dockerfile.batch -t recipe-batch-enrichment:latest .

docker-batch-run: ## Run batch enrichment (process all recipes)
	docker-compose -f docker-compose.batch.yml run --rm batch-enrichment

docker-batch-test: ## Run batch enrichment with 50 recipes (test)
	docker-compose -f docker-compose.batch.yml run --rm batch-enrichment --top 50

docker-batch-push: ## Push batch enrichment image to Docker Hub (set DOCKERHUB_USERNAME)
	@if [ -z "$(DOCKERHUB_USERNAME)" ]; then \
		echo "Error: DOCKERHUB_USERNAME not set. Usage: make docker-batch-push DOCKERHUB_USERNAME=your-username"; \
		exit 1; \
	fi
	docker tag recipe-batch-enrichment:latest $(DOCKERHUB_USERNAME)/recipe-batch-enrichment:latest
	docker push $(DOCKERHUB_USERNAME)/recipe-batch-enrichment:latest
	@echo "Pushed to Docker Hub: $(DOCKERHUB_USERNAME)/recipe-batch-enrichment:latest"

dev: ## Run service locally for development
	python -m src.main

setup-dev: ## Setup development environment
	python -m venv venv
	@echo "Virtual environment created. Activate with: source venv/bin/activate"
	@echo "Then run: make install"

check: lint test ## Run all checks (lint and test)

