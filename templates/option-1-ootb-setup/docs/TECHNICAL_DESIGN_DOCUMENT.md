# Technical Design Document: Enterprise Out-of-the-Box (OOTB) Conversational Analytics (Option 1 — Track A)

**Document Status:** Production Reference Blueprint (Track A)  
**Target Architecture:** Option 1 — Native Conversational Analytics in Looker (Google Cloud Core), BigQuery Studio & Gemini Enterprise  
**Reference Template:** `templates/option-1-ootb-setup/`  

---

## Chapter 1: Executive Summary & OOTB Persona Mapping

### 1.1 Architectural Objective
**Option 1** delivers self-service natural language exploration, verified chart generation, and Python code interpreter analysis directly inside **Looker (Google Cloud Core)**, **BigQuery Studio**, **Gemini Enterprise**, or a **Looker Signed/Private Iframe Embed** with **zero custom backend code**.

Because Google Cloud manages 100% of the conversational UI, reasoning loop, and thread persistence, enterprise engineering effort is dedicated entirely to:
1. **LookML Semantic Layer Curation** (`scripts/audit_semantic_readiness.py`)
2. **BigQuery Metadata, Data Insights & Knowledge Catalog Enrichment** (`scripts/bootstrap_knowledge_catalog.py`)
3. **Two-Tier Business Glossaries & Knowledge Studio Context Sets** (`config/knowledge_catalog_seed.yaml`)
4. **Domain Agent Instructions & Golden Verified Queries** (`config/agent_definition.yaml`)
5. **Least-Privilege IAM, Row/Column-Level Security & FinOps Telemetry** (`infra/terraform/main.tf`)

```mermaid
flowchart LR
    subgraph Users["Enterprise Personas"]
        BU["Business Users\n(Looker UI / Iframe Embed)"]
        DA["Data Analysts\n(BigQuery Studio / Gemini Enterprise)"]
    end

    subgraph OOTB["Google-Managed OOTB Surfaces (Zero Custom Backend)"]
        LCA["Looker Conversational Analytics\n(Domain Agents + Golden Queries)"]
        BQCA["BigQuery Conversational Analytics\n(Published DataAgents)"]
    end

    subgraph Semantic["Governed Semantic & Active Context Layer"]
        LML["Curated LookML Spoke Explores\n(<=5 Explores/Agent, always_filter, Aggregate Tables)"]
        KC["Google Cloud Knowledge Catalog\n(Two-Tier Glossaries, Data Insights, Context Sets)"]
        BQ["BigQuery Warehouse\n(RLS Policies, Policy Tags, Partitioned Tables)"]
    end

    BU -->|"Looker Session + OAuth"| LCA
    DA -->|"Google OAuth (SESSION_USER)"| BQCA
    LCA --> LML
    LML --> BQ
    BQCA --> KC
    BQCA --> BQ
```

---

## Chapter 2: Platform Enablement & Least-Privilege IAM Architecture

Provisioned declaratively via `infra/terraform/main.tf`:

### 2.1 Required Google Cloud APIs
- `geminidataanalytics.googleapis.com` (Conversational Analytics & Data Agent Catalog)
- `dataplex.googleapis.com` (Google Cloud Knowledge Catalog, Glossaries & Context Sets)
- `datalineage.googleapis.com` (Automated BigQuery Lineage Graph)
- `bigquery.googleapis.com` (Warehouse Execution & `INFORMATION_SCHEMA` Telemetry)
- `monitoring.googleapis.com`, `cloudtrace.googleapis.com`, `logging.googleapis.com` (Conversational Analytics AgentOps GA — Monitoring Dashboard, Cloud Trace Explorer & Telemetry)

### 2.2 Persona-Based IAM Role Matrix

| Enterprise Persona | Required GCP IAM Roles | Looker Permissions (When Using Looker OOTB) |
| :--- | :--- | :--- |
| **Domain Data Stewards / Analytics Engineers** | `roles/geminidataanalytics.dataAgentCreator`<br>`roles/dataplex.catalogEditor`<br>`roles/dataplex.dataScanAdmin` | `access_data`, `explore`, `manage_agents`, `develop` (LookML curation) |
| **Self-Service Business Consumers** | `roles/geminidataanalytics.dataAgentUser`<br>`roles/dataplex.catalogViewer`<br>`roles/bigquery.jobUser` | `access_data`, `explore`, `use_conversational_analytics` (scoped via `Model Sets`) |
| **Agent Owners, Platform Engineers & FinOps Auditors (CA AgentOps GA)** | `roles/geminidataanalytics.viewer`<br>`roles/monitoring.viewer`<br>`roles/cloudtrace.user`<br>`roles/logging.viewer`<br>`roles/cloudaicompanion.user`<br>`roles/bigquery.resourceViewer` | `system_activity` model access & Looker Conversational Analytics Monitoring (Looker 26.12+) |

---

## Chapter 3: Looker Semantic Layer Readiness (LookML 0–100 Rubric)

All Looker Explores exposed to Conversational Analytics must pass `scripts/audit_semantic_readiness.py` with a score of **$\ge 80 / 100$** across six mandatory checks:

1. **Explore Scoping ($\le 5$ Explores per Agent):** Expose dedicated, business-domain Spoke Explores using `fields: [...]` arrays rather than monolithic 500-field Explores.
2. **Primary Key Integrity (20 pts):** Every view must declare an explicit `primary_key: yes` dimension so Looker symmetric aggregates (`SUM_DISTINCT`) never silently fan out metrics.
3. **Business Descriptions (25 pts):** At least 85% of visible dimensions and measures must define a clear business `description:` including units, exclusions, and grain.
4. **Field Synonym Enrichment (15 pts):** Key business metrics, dimensions, and dimension groups must include `synonyms: ["synonym_1", "synonym_2"]` (with *Use Legacy LookML Runtime* disabled) so business acronyms (e.g., `GMV`, `AOV`, `NRR`) are exposed via `lookml_model_explore` metadata and resolve deterministically.
5. **Mandatory Partition Pruning (20 pts):** Fact Explores backed by partitioned BigQuery tables must enforce `always_filter` or `sql_always_where` on the partition date column.
6. **Aggregate Awareness & Key Hiding (20 pts):** High-traffic date/category rollups must define `aggregate_table` blocks, and raw surrogate/foreign keys must set `hidden: yes`.

---

## Chapter 4: BigQuery & Google Cloud Knowledge Catalog Readiness

For BigQuery Conversational Analytics (and Looker Core live sync), active context is governed in **Google Cloud Knowledge Catalog (Dataplex)**:

1. **BigQuery Data Insights & Automated Enrichment:** Run automated schema description and Data Insights scans across all target datasets, followed by human steward review and publication.
2. **Two-Tier Federated Business Glossaries (`config/knowledge_catalog_seed.yaml`):**
   - **Tier 1 — Enterprise Global Glossary:** Organization-wide financial and operational KPIs (`Net Recognized Revenue`, `Active Enterprise Customer`).
   - **Tier 2 — Departmental Domain Glossary:** Domain-specific metrics (`Average Order Value`, `Cart Abandonment Rate`).
   - Every glossary term embeds a structured 4-part **`[SQL MAPPING RULE]`** (`1. Formula`, `2. Mandatory Filter`, `3. Grouping`, `4. Disambiguation`).
3. **Knowledge Studio Context Sets (`EntryGroup.type = "context-set"`):** Bundles certified BigQuery tables, Golden Query templates (`query-templates_*`), semantic models (`semantic-models_*`), and business concepts (`concepts_*`) into a single governed unit attached to the OOTB Data Agent.

---

## Chapter 5: Agent Authoring & Golden Verified Queries

Defined declaratively in `config/agent_definition.yaml`:
- **Structured YAML `system_instruction`:** Defines agent role, persona tone, mandatory fiscal calendar rules, default currency formatting, and out-of-scope refusal policies.
- **10–25 Golden Verified Queries per Domain Agent:** Maps canonical business questions to human-verified Looker Explore URLs (`answer_explore_url`) or parameterized BigQuery SQL queries so recurring executive questions execute with 100% deterministic accuracy.

---

## Chapter 6: Data Security (RLS, CLS & Looker Access Filters)

Option 1 enforces zero-trust data governance without custom middleware:
- **Looker Row & Column Security:** OOTB Looker agents execute inside the authenticated user's Looker session, automatically enforcing `Model Sets`, `access_filter` (row-level tenant isolation), and `access_grant` (column/field-level restriction).
- **BigQuery Row-Level Security (RLS) & Policy Tags (CLS):** OOTB BigQuery agents execute queries using the logged-in user's Google OAuth 2.0 identity (`SESSION_USER()`), ensuring all `CREATE ROW ACCESS POLICY` rules and Dataplex DataCatalog Policy Tags (dynamic data masking) are enforced by the BigQuery storage engine.

---

## Chapter 7: Conversational Analytics AgentOps (GA), FinOps & Telemetry Auditing

With **Conversational Analytics Monitoring & Observability (CA AgentOps)** in **General Availability (GA)** (`https://docs.cloud.google.com/bigquery/docs/create-data-agents#monitor_agents_and_conversations`), all Option 1 surfaces—**BigQuery Studio (`Agents > Monitoring`)**, **Scoped BigQuery CA Agents published to Gemini Enterprise**, and **Looker Conversational Analytics (Looker 26.12+)**—are supported on a unified, zero-instrumentation observability foundation:

1. **Agent Owners — Out-of-the-Box Monitoring Dashboard (`BigQuery Studio > Agents > Monitoring`):**
   - Tracks active agents, unique/weekly active users, conversation volume, top agents, top knowledge sources, top users by question volume, daily estimated token usage, BigQuery bytes/slots billed, answer success rates, and turn latency trends without writing SQL.
2. **Platform Engineers & Admins — Cloud Trace Explorer & Cloud Monitoring Alerting:**
   - Step-by-step execution traces in **Cloud Trace Explorer** break down turn latency across metadata resolution, LLM reasoning, and SQL execution, while **Cloud Monitoring** metrics enable proactive alerting on latency spikes, error rates, and quota utilization.
3. **FinOps Teams — BigQuery Linked Datasets, `INFORMATION_SCHEMA` & Token Billing Readiness (Jan 1, 2027):**
   - Creating a **BigQuery Linked Dataset** on the Cloud Trace bucket enables $>30$-day retention and direct SQL joins with `region-us.INFORMATION_SCHEMA.JOBS_BY_PROJECT` (`conversation_logs.v_bq_ca_cost_and_job_audit`) to attribute token consumption and BigQuery compute spend across business units, users, and custom labels ahead of commercial Conversational Analytics token billing (**effective January 1, 2027**; Trial SKUs carry a 100% promotional discount until then).
4. **Enterprise Privacy-by-Design Guarantee vs. Opt-In Conversation Logging:**
   - Managed CA AgentOps strips all Customer Core Content—raw user prompts, LLM thoughts, generated SQL, and query results are never written to Cloud Monitoring or Cloud Trace—and enforces VPC-SC, least-privilege IAM, and fail-closed Organization Policy checks. Teams requiring turn-level prompt/SQL history can enable opt-in **Conversational Analytics Conversation Logging** into their own BigQuery tables.
5. **Looker System Activity & Looker 26.12+ Monitoring:**
   - Audits the `system__activity` `history` Explore (`history.source = 'conversational_analytics'`) alongside native Looker Conversational Analytics Monitoring (GA in Looker 26.12+) to track P50/P95 runtime, Explore usage, and unanswered question patterns.

