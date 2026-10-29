.PHONY: help install dev test docker-up docker-down deploy-agent-engine deploy-cloudrun tf-init tf-plan tf-apply

PROJECT_ID ?= $(shell gcloud config get-value project 2>/dev/null)
REGION ?= us-central1

help:
	@echo "Option 3 Custom Agent Backend — Local Dev & Production Deployment Commands:"
	@echo "  make install              Install Python dependencies locally"
	@echo "  make dev                  Run FastAPI + ADK Runner locally on http://127.0.0.1:8080"
	@echo "  make test                 Run unit tests and compile verification"
	@echo "  make docker-up            Start local Docker Compose stack (FastAPI + MCP Toolbox + Redis)"
	@echo "  make docker-down          Stop local Docker Compose stack"
	@echo "  make deploy-agent-engine  Deploy ADK Root Agent to Vertex AI Agent Engine + Memory Bank"
	@echo "  make deploy-cloudrun      Build & deploy Multi-Container Cloud Run service via Cloud Build"
	@echo "  make tf-init              Initialize Terraform in infra/terraform"
	@echo "  make tf-plan              Preview Terraform infrastructure changes"
	@echo "  make tf-apply             Apply Terraform infrastructure (IAM, Secret Manager, BQ, Cloud Run)"

VENV ?= .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
UVICORN := $(VENV)/bin/uvicorn
PYTEST := $(VENV)/bin/pytest

install:
	@test -d $(VENV) || python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

dev:
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")
	@test -x $(UVICORN) || $(MAKE) install
	$(UVICORN) app.main:app --host 0.0.0.0 --port 8080 --reload

test:
	@test -x $(PYTEST) || $(MAKE) install
	$(PYTHON) -m py_compile app/*.py app/agents/*.py app/core/*.py app/guardrails/*.py app/memory/*.py app/observability/*.py app/security/*.py tests/*.py
	PYTHONPATH=. $(PYTEST) -q

docker-up:
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")
	docker compose up --build -d

docker-down:
	docker compose down

deploy-agent-engine:
	@test -x $(PYTHON) || $(MAKE) install
	$(PYTHON) deploy_agent_engine.py

deploy-cloudrun:
	gcloud builds submit --config=deploy/cloudbuild.yaml --project=$(PROJECT_ID) .

tf-init:
	terraform -chdir=infra/terraform init

tf-plan:
	terraform -chdir=infra/terraform plan -var="project_id=$(PROJECT_ID)" -var="region=$(REGION)"

tf-apply:
	terraform -chdir=infra/terraform apply -var="project_id=$(PROJECT_ID)" -var="region=$(REGION)"
