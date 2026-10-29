PROJECT_ID ?= your-gcp-project-id
REGION ?= us-central1
LOCATION ?= us
LOOKML_DIR ?=

.PHONY: audit-sample audit-lookml bootstrap-catalog-dry-run bootstrap-catalog-apply tf-init tf-apply test

audit-sample:
	python3 scripts/audit_semantic_readiness.py --sample

audit-lookml:
	python3 scripts/audit_semantic_readiness.py --lookml-dir "$(LOOKML_DIR)" --min-score 80

bootstrap-catalog-dry-run:
	python3 scripts/bootstrap_knowledge_catalog.py \
		--config config/knowledge_catalog_seed.yaml \
		--project-id $(PROJECT_ID) \
		--location $(LOCATION) \
		--dry-run

bootstrap-catalog-apply:
	python3 scripts/bootstrap_knowledge_catalog.py \
		--config config/knowledge_catalog_seed.yaml \
		--project-id $(PROJECT_ID) \
		--location $(LOCATION) \
		--apply

tf-init:
	terraform -chdir=infra/terraform init

tf-apply:
	terraform -chdir=infra/terraform apply \
		-var="project_id=$(PROJECT_ID)" \
		-var="region=$(REGION)"

test:
	python3 -m unittest discover -s tests -p "test_*.py" -v
