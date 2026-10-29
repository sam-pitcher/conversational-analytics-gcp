# Option 1: Out-of-the-Box (OOTB) Conversational Analytics Enterprise Setup (`option-1-ootb-setup`)

Enterprise production setup, semantic readiness auditor, Knowledge Catalog bootstrapper, and Terraform IaC for **Option 1 (Out-of-the-Box Conversational Analytics in Looker & BigQuery Studio)** — requiring **zero custom backend code**:
1. **Automated LookML & BigQuery Semantic Readiness Auditor (`scripts/audit_semantic_readiness.py`):** Audits LookML `.view.lkml` / `.model.lkml` files and BigQuery table metadata against the 6-pillar **0–100 Enterprise Conversational Analytics Readiness Rubric** (Primary Key Integrity, Business Descriptions, Synonym/Tag Enrichment, Partition Pruning `always_filter`/`sql_always_where`, Aggregate Awareness `aggregate_table`, and Technical Key Hiding).
2. **Knowledge Catalog (Dataplex) Bootstrapper (`scripts/bootstrap_knowledge_catalog.py`):** Validates and seeds **Two-Tier Business Glossaries** (with mandatory 4-part `[SQL MAPPING RULE]` blocks) and **3-Tier Knowledge Studio Context Sets** (`EntryGroup.type = "context-set"`) from `config/knowledge_catalog_seed.yaml`. *(Also reusable as the Phase 0 prerequisite for Option 2 and Option 3!)*
3. **Declarative OOTB Agent & Golden Verified Queries (`config/agent_definition.yaml`):** Version-controlled system instructions, guardrails, and 10+ curated Golden Queries for Looker and BigQuery Studio Data Agents.
4. **Production Terraform IaC & FinOps Audit View (`infra/terraform/main.tf`):** Enables required Google Cloud APIs (`geminidataanalytics`, `dataplex`, `datalineage`, `bigquery`), binds least-privilege OOTB IAM roles (`roles/geminidataanalytics.dataAgentCreator`, `roles/geminidataanalytics.dataAgentUser`, `roles/dataplex.catalogViewer`), and provisions the `conversation_logs.v_bq_ca_cost_and_job_audit` FinOps view.

> **Technical Design Document (TDD):** See [docs/TECHNICAL_DESIGN_DOCUMENT.md](docs/TECHNICAL_DESIGN_DOCUMENT.md) for the complete 7-Chapter Option 1 (Track A) Architecture & Governance Specification.

---

## Enterprise Production Folder Structure

```text
option-1-ootb-setup/
├── Makefile                                  # Readiness audit, Knowledge Catalog bootstrap, Terraform & test targets
├── README.md                                 # Enterprise setup & governance guide for Option 1 (OOTB)
├── config/
│   ├── agent_definition.yaml                 # Declarative OOTB Agent instructions & Golden Verified Queries
│   └── knowledge_catalog_seed.yaml           # Two-Tier Business Glossaries ([SQL MAPPING RULE]) & Context Sets
├── docs/
│   └── TECHNICAL_DESIGN_DOCUMENT.md          # Complete 7-Chapter Option 1 (Track A) Technical Design Document
├── infra/
│   └── terraform/                            # Terraform IaC (APIs, OOTB IAM bindings, BigQuery FinOps audit view)
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── scripts/
│   ├── audit_semantic_readiness.py           # 0-100 LookML & BigQuery Semantic Readiness Auditor CLI
│   └── bootstrap_knowledge_catalog.py        # Two-Tier Business Glossary & Context Set Validator / Provisioner
└── tests/
    └── test_readiness_and_bootstrap.py       # Automated unit tests for readiness scoring & catalog validation
```

---

## Step-by-Step Enterprise Setup Runbook

### Step 1: Audit LookML & BigQuery Semantic Readiness (Gate >= 80/100)
```bash
# Run against built-in reference LookML & BigQuery schemas:
make audit-sample

# Or audit your own LookML project directory and/or BigQuery schema JSON:
python3 scripts/audit_semantic_readiness.py \
  --lookml-dir /path/to/your/lookml/project \
  --min-score 80
```

### Step 2: Validate & Bootstrap Google Cloud Knowledge Catalog (Dataplex)
```bash
# Dry-run: validate [SQL MAPPING RULE] blocks and preview Dataplex API payloads:
make bootstrap-catalog-dry-run

# Apply to Google Cloud Knowledge Catalog:
make bootstrap-catalog-apply PROJECT_ID=your-gcp-project-id LOCATION=us
```

### Step 3: Provision APIs, Least-Privilege IAM & FinOps Audit Views via Terraform
```bash
make tf-init
make tf-apply PROJECT_ID=your-gcp-project-id REGION=us-central1
```

### Step 4: Configure OOTB Data Agents in Looker & BigQuery Studio
Apply the version-controlled `system_instruction` and `golden_queries` defined in [config/agent_definition.yaml](config/agent_definition.yaml) inside Looker Conversational Analytics or BigQuery Studio Agent Catalog.
