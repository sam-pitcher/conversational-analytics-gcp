# Conversational Analytics Development Platform (CADP) — Technical Design Document

**Subtitle:** Conversational Analytics  
**Date:** 2026-10-27  
**Version:** 1.0 - DRAFT  
**Author:** Enterprise Architecture Team  
**Prepared for:** Enterprise Stakeholders  

## Contents

- [About this Technical Design Document](#about-this-technical-design-document)
- [Executive Summary](#executive-summary)
- [1. Introduction](#1-introduction)
- [2. Architecture Overview](#2-architecture-overview)
- [3. Operational Model & Team Interaction](#3-operational-model--team-interaction)
- [4. Orchestrator Framework - Google ADK](#4-orchestrator-framework---google-adk)
- [5. Deploying & Running the Platform Backend](#5-deploying--running-the-platform-backend)
- [6. Semantic Layer](#6-semantic-layer)
- [7. Memory Architecture](#7-memory-architecture)
- [8. AgentOps](#8-agentops)
- [9. Authentication & Authorization](#9-authentication--authorization)
- [10. Summary and Recommendations](#10-summary-and-recommendations)

## About this Technical Design Document

This document defines the technical design and architectural standards for transitioning existing conversational analytical solutions into a scalable and standardized platform, which can be used across multiple business use cases while standardizing the technology stack for engineering teams.

| Highlights | Description |
| :--- | :--- |
| **Purpose** | The purpose of this document is to define the technical design and architectural standards for the Conversational Analytics Development Platform (CADP). It captures the key components of the agentic AI platform and its use cases, identifying the key GCP services that underpin the architecture, including GCP service and component designs, technical trade-offs, and decisions made. |
| **Intended audience** | The intended audience includes enterprise engineering teams, data scientists, and technical leads who are responsible for designing and building conversational analytics applications. Readers should have a baseline familiarity with development pipelines and architectures for the software development lifecycle. |
| **Key assumptions** | It is assumed that readers have a basic understanding of deployment pipelines, GCP basics, and cloud or hybrid cloud architectures. They should also be familiar with the foundational concepts of conversational analytics and the background of the enterprise platform initiative. |
| **Delivery note** | This Technical Design Document is delivered as a reference architecture blueprint as an enterprise reference architecture blueprint for Conversational Analytics engagements. |

## Executive Summary

The Conversational Analytics Development Platform (CADP) represents a transformative strategic initiative designed to democratize data access across the enterprise. Currently, individual business units often rely on fragmented, custom-built conversational utilities that lead to redundant infrastructure costs, inconsistent data definitions, and varied security postures. CADP resolves these operational inefficiencies by establishing a centralized, configuration-driven "Platform-as-a-Service" model. This approach empowers departmental data teams to seamlessly deploy secure, domain-specific AI assistants without managing underlying cloud infrastructure, shifting the focus from technical enablement to business value creation.

### Objectives

- **Standardization of Enterprise AI**: Establish a single, unified development standard across the organization to eliminate redundant engineering efforts and align disparate analytical products under a cohesive architectural blueprint.
- **Democratization of Insights**: Enable non-technical business leaders and operational staff to extract high-value insights from the corporate data warehouse using natural language, removing traditional reporting bottlenecks.
- **Organizational Efficiency**: Minimize time-to-market for new analytical applications by providing modular, reusable templates, thereby reducing onboarding and integration cycles from months to days.

### Constraints

- **Data Privacy and Compliance**: The platform must operate under a strict zero-trust security framework, ensuring that AI-driven queries adhere to regional compliance laws and corporate data access policies.
- **Initial Sandbox Isolation**: The pilot phases must remain completely decoupled from live production operations, executing solely against vetted, non-sensitive, and anonymized datasets to prevent accidental data exposure.

### Outcomes

- **Unified Analytical Ecosystem**: A centralized operational dashboard that provides full visibility into conversational usage, licensing costs, accuracy metrics, and response latencies across all business domains.
- **Zero-Trust Data Governance**: Dynamic delegation mechanisms that guarantee users can only query and visualize data they are explicitly authorized to see, eliminating the risk of internal data leakage.
- **Scalable Self-Service Onboarding**: A highly reusable "Clone-Configure-Deploy" framework that enables departmental teams to independently manage their agent configurations with minimal central support.

### Recommendations

- **Establish a Centralized Platform Team**: Form a dedicated core engineering team responsible for the governance, security, and continuous modernization of the underlying CADP codebase.
- **Consolidate Existing Legacy Solutions**: Define a structured migration roadmap to transition all existing isolated conversational applications onto the standardized CADP framework.
- **Accelerate Front-End Portal Integration**: Prioritize the deep integration of CADP's backend streaming endpoints with the central corporate AI Portal to deliver a unified and intuitive user experience.
- **Implement Continuous Quality Auditing**: Standardize the use of stakeholder-vetted golden query datasets to run routine, automated accuracy evaluations, ensuring prompt drift is identified and resolved proactively.

## 1. Introduction

This technical design document establishes the architectural framework to industrialize generative AI capabilities across the enterprise. It outlines the transition of existing conversational analytics solutions into a standardized, enterprise-ready platform designed for scalability and broad organizational adoption.

### 1.1 Background

The organization has engaged the Enterprise Cloud Architecture Team to transition initial MVP agentic solutions into a robust, enterprise-ready conversational analytics development platform. This collaboration focuses on hardening and scaling the existing architecture to move beyond isolated experiments toward a modular, scalable ecosystem that enables diverse internal teams to extract complex business insights using natural language. The objective is to establish a pilot solution as a replicable standard while designing a future-proof, reusable platform architecture that incorporates enterprise-grade technology.

#### 1.1.1 Conversational analytics platform

Over the past year, multiple development teams have investigated methods for presenting data via conversational analytics. These efforts address both legacy business intelligence reports and dashboards that are becoming obsolete, as well as novel use cases designed to make previously inaccessible data consumable for business users.

Consequently, several independent solutions have been developed, with a subset currently deployed in production environments delivering business value. Additional projects are presently in the requirements gathering phase, while an increasing number of teams are exploring opportunities for future implementation.

Due to the rapid evolution of this technology space and the differing requirements, skillsets, and technical stacks among existing teams, a variety of distinct approaches to these solutions have been implemented. While certain similarities exist, the broader organization has lacked a unified standard for developing conversational analytics systems. To address this, the organization has launched an initiative to create a centralized conversational analytics platform. This project aims to standardize the architecture and tooling for such solutions, while offering foundational examples and collateral to simplify the onboarding process for teams without deep AI expertise.

### 1.2 Preconditions

To establish the necessary preconditions for the project, the organization must provision a dedicated sandbox environment for constructing and testing the agentic solution. Concurrently, essential data sources must be made available, ensuring that only compliant, non-production datasets are integrated to prevent any exposure of live personal data.

To ensure operational readiness, active collaboration and dedicated resource allocation from the organization are mandatory prerequisites. This requires the assignment of technical and business subject matter experts, such as data scientists and system engineers, to assist with mapping database schemas and guiding the overall architecture.

In alignment with the Statement of Work, the hands-on implementation is strictly scoped to a single use case and executed as a limited proof of concept. The containerized services and architectural blueprints provided serve exclusively as a foundational starting point; consequently, full-scale development, expansion to additional use cases, production rollout, and long-term platform maintenance remain entirely under the ownership of the internal operations team.

Integration or support for third-party components and software providers is excluded from the project scope and remains the sole responsibility of the customer organization. Furthermore, no direct work will be conducted on live production systems.

## 2. Architecture Overview

The Conversational Analytics Development Platform (CADP) architecture consists of several modular components designed to transition MVP solutions into a scalable, enterprise-ready ecosystem. It utilizes an event-driven architecture designed to process continuous streams of information between the user, Gemini models, and external tools.

*Platform Architecture*

```mermaid
flowchart TB
  subgraph Infra["Dedicated GCP Project & Infrastructure (Terraform & Git)"]
    Auth["Authentication (OAuth 2.0 / Service Account)"]
    CR["Google Cloud Run (Serverless Host)"]
    SA["Runtime Service Account (ca-agent-runtime)"]
  end

  subgraph Memory["Two-Tier Persistent Memory"]
    ST["Short-Term Memory (Firestore adk_sessions)"]
    LT["Long-Term Vector Memory (Firestore users/memories)"]
    GCS["Artifacts Store (Google Cloud Storage)"]
  end

  subgraph ADK["Orchestrator Framework (Google ADK)"]
    Core["Google ADK Core & Model API (Gemini)"]
    Agents["Multi-Agent Hierarchy (Root, Query, Visualization)"]
    Prompts["System Instruction Prompt Templates"]
    Tools["Standardized Tool Templates"]
    Skills["Domain Skill Templates"]
  end

  subgraph Semantic["Enterprise Semantic Layer & Data Warehouse"]
    Cat["Dataplex Knowledge Catalog & Governed Metrics"]
    BQR["BigQuery Raw Layer"]
    BQC["BigQuery Curated Layer"]
    BQG["BigQuery Gold Layer"]
  end

  subgraph AgentOps["AgentOps & Observability"]
    Eval["Automated Evaluation & User Feedback Loop"]
    Trace["Distributed Tracing (Google Cloud Trace)"]
    Logs["BigQuery Telemetry Logs (adk_logs + RLS Views)"]
    Dash["Executive Performance Dashboard"]
  end

  Auth --> CR
  SA --> CR
  CR --> Core
  Core --> Agents
  Agents --> Prompts
  Agents --> Tools
  Agents --> Skills
  Core <--> ST
  Core <--> LT
  Core --> GCS
  Tools --> Cat
  BQR --> BQC --> BQG
  Cat --> BQG
  Core --> Eval
  Core --> Trace
  Eval --> Logs
  Trace --> Logs
  Logs --> Dash
```

### 2.1 Key Architectural Components

The following section outlines the architectural components integrated into the system. While this provides a high-level overview, the primary elements will be explored with greater technical specificity in the subsequent chapters of this Technical Design Document.

#### 2.1.1. Serverless Event-Driven Streaming Engine

- **FastAPI Serverless Host**: Hosted on serverless Google Cloud Run, serving Server-Sent Events (SSE) at `/chat`.
- **Real-Time Token & Event Yielding**: Streams incremental reasoning deltas (`thought`), conversational responses (`content`), tool execution announcements (`tool_call`), and tool output payloads (`tool_response`) with automatic deduplication.

#### 2.1.2. Multi-Agent Specialist Delegation

- **Root Router Agent**: Intercepts user requests, coordinates conversation state, and manages long-term memory retrieval and persistence.
- **SQL Formulation Specialist (`query_agent`)**: Dynamically discovers schema metadata, corroborates against domain golden queries, and executes analytical SQL queries against BigQuery with strict timeout and data governance guardrails.
- **Visualization Specialist (`visualization_agent`)**: Translates structured BigQuery tabular result rows into rich Apache ECharts JSON configuration strings for interactive frontend rendering.

#### 2.1.3. Two-Tier Firestore Memory Architecture

- **Short-Term Session History**: Stored natively in Google Cloud Firestore under the `adk_sessions` collection. Maintains rolling, chronological multi-turn dialogue transcripts across serverless container cold starts and deployments.
- **Long-Term Subcollection Vector Memory**:
  - Implements a NoSQL document-subcollection hierarchy: **`users/{user_id}/memories/{memory_doc_id}`**.
  - **Dynamic Identity Routing**: An asynchronous `current_user_id` ContextVar intercepts the authenticated user's email from request headers, binding memory tool operations exclusively to their profile subcollection.
  - **Vector Similarity Search**: Generates 768-dimensional coordinate vectors via Vertex AI's `text-embedding-005` model and executes `.find_nearest(...)` KNN cosine similarity searches directly on the user's isolated subcollection without needing global composite `userId` indexing.

#### 2.1.4. Zero-Trust Enterprise Security & Data Governance

- **3-Project Separation of Duties**: Isolates Data Asset storage (Project #1), Analytical Query Compute execution (Project #2), and AI Agent Platform hosting (Project #3).
- **Pluggable Query Authorization**: Supports both `USER_DELEGATION` (executing BigQuery SQL via OAuth Bearer token delegation to enforce database Row-Level Security) and `SERVICE_ACCOUNT` (automated backend execution).
- **Catalog Silo Enforcement**: Automatically filters Dataplex Knowledge Catalog search results (`_is_permitted`), restricting table schema discovery strictly to authorized departmental target datasets (`curated_analytics`).

## 3. Operational Model & Team Interaction

The platform is designed to allow individual departments (e.g., Marketing, Finance, Operations) to deploy highly tailored Conversational Analytics agents without managing core infrastructure. The interaction follows a structured **"Clone-Configure-Deploy"** workflow.

### The "Clone and Deploy" Workflow (Terraform)

Teams begin by cloning the centralized CADP repository, which contains both the platform core and the project-level blueprints.

- **Infrastructure as Code**: Teams use Terraform to spin up their dedicated environment within a standard GCP Project.
- **Scoped Deployment**: Terraform automates the provisioning of project-specific resources, including Cloud Run services, Firestore instances, and Secret Manager entries.
- **Platform vs. Project**: The **"Platform"** remains immutable, while teams focus exclusively on the **"Project"** components.

### Configuration-Driven Development (Templates)

The platform utilizes a **"fill-in-the-blanks"** approach using Templates to ensure consistency across the enterprise.

- **System Instruction Templates**: Teams define their agent's persona and specific business constraints via prompt templates.
- **Tools & Skills**: Teams can extend their agent by providing custom logic for specific data domains using standardized programmatic templates.

```mermaid
flowchart TB
  User["Interactive User / Frontend Application"]

  subgraph Core["ADK Multi-Agent Orchestration Core"]
    CR["Google Cloud Run Serverless Container (FastAPI Endpoint)"]
    Runner["ADK Runner (Lifecycle & Session Engine)"]
    Root["Root Router Agent (Intent Recognition & Delegation)"]
    QA["Query Agent (BigQuery SQL Discovery & Execution)"]
    VA["Visualization Agent (Apache ECharts JSON Generation)"]
  end

  subgraph Mem["Firestore Persistent State & Vector Memory"]
    ST["Short-Term Session Store (adk_sessions collection)"]
    LT["Long-Term KNN Vector Memory (users/email/memories subcollection)"]
  end

  subgraph Data["Enterprise Data & Semantic Layer"]
    Cat["Dataplex Knowledge Catalog (Dynamic Metadata Discovery)"]
    Gold["Golden Queries YAML (Few-Shot SQL Injection)"]
    BQ["Google BigQuery (Analytical Execution Engine)"]
  end

  User -->|"POST /chat SSE Streaming"| CR
  CR --> Runner
  Runner --> Root
  Runner <-->|"Automatic Dialogue History Persistence"| ST
  Root <-->|"Explicit Tool Calls: save_memory / search_memory"| LT
  Root <--> QA
  Root <--> VA
  QA <--> Cat
  QA <--> Gold
  QA <--> BQ
```

## 4. Orchestrator Framework - Google ADK

The CADP engine is built on top of the **Google Agent Development Kit (ADK)**, providing enterprise-grade multi-agent orchestration, native Gemini function calling, state management, and built-in observability. Rather than relying on unstructured monolithic prompts, ADK enforces modular separation between intent routing, semantic discovery, analytical execution, and visualization.

### 4.1 Multi-Agent Team Topology

[ADK Agent Teams](https://adk.dev/tutorials/agent-team/)

The platform organizes specialist capabilities into a collaborative, hierarchical agent team coordinating through structured delegation:

```mermaid
flowchart TB
  Root["root_agent (Primary Router & Conversation Manager)"]
  QA["query_agent (Discovery, SQL Formulation & Execution Specialist)"]
  VA["visualization_agent (ECharts Graph Specialist)"]

  subgraph Tools["Specialist Toolsets"]
    QT["search_catalog / get_metadata_context / run_sql_query"]
    VT["graph_skill_toolset (graph-generator skill)"]
  end

  Root -->|"1. Discover Catalog & Execute SQL"| QA
  Root -->|"2. Format Visual Output"| VA
  QA -.-> QT
  VA -.-> VT
```

- **`root_agent`**: The primary conversational router. Intercepts user requests, manages conversational memory and session continuity, and delegates specialized tasks to specialist domain agents.
- **`query_agent`**: SQL formulation and analytical compute specialist. Takes verified schema metadata and golden queries, formulates high-performance BigQuery SQL, and executes it via `run_sql_query`. Has access to semantic layer tools and can navigate enterprise metadata using `search_catalog` and `get_metadata_context`.
- **`visualization_agent`**: UI/UX formatting specialist. Receives structured tabular results from SQL executions and transforms them into interactive Apache ECharts configuration bundles using the `graph_skill_toolset`.

### 4.2 Standardized Toolsets

[ADK Multi-Tool Agents](https://adk.dev/tutorials/multi-tool-agent/)

ADK tools are exposed to Gemini models via structured Python type hints and docstrings that compile natively into OpenAPI function schemas:

- **`run_sql_query`**: Executes analytical queries against BigQuery. Integrates strict 45-second execution timeouts, dataset boundary validation, and dynamic OAuth Bearer token delegation (`bq_user_token`).
- **`search_catalog`**: Queries Dataplex Knowledge Catalog to discover relevant tables, views, and data products matching the user's natural language intent, filtered by permitted departmental datasets (`_is_permitted`).
- **`get_metadata_context`**: Retrieves rich schema documentation, column descriptions, and business glossary terms for specific BigQuery assets discovered during catalog search.
- **`graph_skill_toolset`**: A specialized toolset encapsulating visualization rendering logic, allowing agents to output clean, validated ECharts JSON configurations without polluting conversational text buffers.

### 4.3 Domain Skills Architecture

To avoid overloading agent system instructions with thousands of lines of documentation, CADP leverages ADK **Skills** for progressive disclosure of instructions:

- **`graph-generator` Skill**: Encapsulates data visualization best practices, color palettes, and JSON formatting rules. Loaded dynamically only when the `visualization_agent` is invoked.
- **Domain Analyst Skills**: Modular skill packages (such as enterprise SQL styling rules) that enforce corporate SQL standards (e.g., comparing sales using standardized currency columns and filtering on partition date columns).

### 4.4 Enterprise Observability, Tracing & Logging

[ADK Observability](https://adk.dev/observability/)

Production reliability requires comprehensive visibility into multi-agent reasoning trajectories, tool latency, and token consumption:

#### 4.4.1. Distributed Tracing ([ADK Traces](https://adk.dev/observability/traces/))

- The platform integrates OpenTelemetry distributed waterfall tracing (`init_tracing()`), streaming real-time span metrics directly to Google Cloud Trace (`roles/cloudtrace.agent`).
- Developers can trace an entire user interaction: from initial HTTP SSE request, through `root_agent` routing, `discovery_agent` catalog lookups, BigQuery job execution, and final visualization rendering.

#### 4.4.2. Structured Logging & Audit Trail ([ADK Logging](https://adk.dev/observability/logging/))

- Powered by ADK's `LoggingPlugin`, every reasoning step, tool call input, tool response payload, and error exception is emitted as structured JSON to Google Cloud Logging (`roles/logging.logWriter`).
- Production execution telemetry is simultaneously routed to a centralized BigQuery dataset (`adk_logs`), enabling data teams to build real-time Looker Studio dashboards tracking agent performance, query error rates, and user engagement metrics.

#### 4.4.3. Systematic Evaluation ([ADK Evaluation Criteria](https://adk.dev/evaluate/criteria/))

- To ensure consistent quality across platform upgrades and prompt revisions, CADP incorporates structured evaluation suites.
- Using ADK evaluation criteria, agent trajectories are benchmarked against ground-truth golden datasets to measure **Response Accuracy**, **SQL Correctness**, **Tool Utilization Efficiency**, and **Disambiguation Compliance**.

## 5. Deploying & Running the Platform Backend

The CADP backend is engineered to run seamlessly across both developer workstations (for local debugging and skill authoring) and Google Cloud Run (for production enterprise multi-tenant serving).

### 5.1. Local Workstation Execution

Running the agent locally connects your local Uvicorn development server to live Google Cloud APIs using Application Default Credentials (ADC).

#### 1. Prerequisites & Authentication

Ensure Python `>= 3.11` and the Google Cloud CLI (`gcloud`) are installed on your workstation. Authenticate your terminal session against Google Cloud:

```bash
gcloud auth login
gcloud auth application-default login
```

#### 2. Virtual Environment & Dependency Setup

From the repository root, create an isolated Python virtual environment and install the required dependencies:

```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

#### 3. Start the Local Serverless Host

Launch the FastAPI development server with hot-reloading enabled:

```bash
./venv/bin/python -m uvicorn ca_agent.app:fastapi_app --host 0.0.0.0 --port 8080 --reload
```

The backend server will initialize, verify connection to Google Cloud Firestore (`conversational-analytics-platform`), and start listening on `http://localhost:8080`.

#### 4. Verifying Local Streaming

Test the local Server-Sent Events (SSE) endpoint using `curl`:

```bash
curl -N -X POST "http://localhost:8080/chat" \
     -H "Content-Type: application/json" \
     -d '{"message": "Hello! What is your role?", "user_id": "test_developer@domain.com", "session_id": "local_dev_001"}'
```

You will observe incremental SSE tokens (`data: {"type": "content", ...}`) streaming in real-time.

### 5.2 Cloud Run Serverless Deployment

Production deployment automates infrastructure provisioning and container hosting across Google Cloud using **Terraform** and **Google Cloud Build**.

```mermaid
flowchart TB
  subgraph P3["Project #3: Platform Project (Application Hosting & State)"]
    CR["Google Cloud Run (ca-agent-runtime Service Account)"]
    Vertex["Vertex AI Gemini Models & text-embedding-005"]
    FS["Firestore Native Database (adk_sessions & users/memories)"]
    Obs["Cloud Trace, Cloud Logging & BigQuery adk_logs"]
  end

  subgraph P2["Project #2: Execution Project (Compute & FinOps)"]
    BQJob["BigQuery SQL Job Execution (Billed Compute Slots)"]
  end

  subgraph P1["Project #1: Data Project (Immutable Business Assets)"]
    Catalog["Dataplex Knowledge Catalog (Business Terms & Synonyms)"]
    BQData["BigQuery Reporting Datasets (curated_analytics.*)"]
  end

  CR <--> Vertex
  CR <--> FS
  CR <--> Obs
  CR -->|"1. Discovers Schema via MCP"| Catalog
  CR -->|"2. Submits Query Execution Job"| BQJob
  BQJob -->|"3. Scans Authorized Rows"| BQData
```

#### 5.2.1. The 3-Project Architectural Model

To enforce strict separation of duties, billing boundaries, and zero-trust security, the deployment model separates infrastructure into three distinct GCP projects:

| Project Role | Variable / Identifier | Responsibilities & Resources |
| :--- | :--- | :--- |
| **1) Data Project** | `bq_project` (`agent_config.yaml`) | Hosts physical BigQuery business tables, reporting datasets (`curated_analytics`), and Dataplex Knowledge Catalog metadata. No application compute resides here. |
| **2) Execution Project** | `bq_execution_project` (`terraform.tfvars`) | Where BigQuery SQL query jobs are executed and where analytical query compute slots and billing are charged. |
| **3) Platform Project** | `project_id` (`terraform.tfvars`) | Where all serverless application hosting and AI runtime state reside: **Cloud Run**, **Vertex AI Reasoning Engines**, **OpenTelemetry Tracing**, **Cloud Logging sinks**, and **Firestore Session / Vector Memory**. |

#### 5.2.2. Least-Privilege IAM Breakdown

Terraform automates role bindings across all three project scopes:

| Principal Scope | Required IAM Role | Operational Purpose |
| :--- | :--- | :--- |
| **Platform Project** (`serviceAccount:ca-agent-runtime`) | `roles/aiplatform.user` `roles/datastore.user` `roles/logging.logWriter` `roles/cloudtrace.agent` `roles/bigquery.dataEditor` | Invokes Gemini LLMs and text embeddings, reads/writes Firestore chat sessions and subcollection KNN vector memories, emits structured JSON log sinks, streams OpenTelemetry traces, and writes evaluation telemetry to `adk_logs`. |
| **Execution Project** (`serviceAccount:ca-agent-runtime`) | `roles/bigquery.jobUser` | Submits analytical SQL query execution jobs billed to Project #2. |
| **Data Project** (`serviceAccount:ca-agent-runtime`) | `roles/dataplex.catalogViewer` `roles/mcp.toolUser` `roles/bigquery.dataViewer` *(Dataset-Scoped)* | Discovers catalog metadata, executes MCP tools, and reads reporting datasets. |

#### 5.2.3. Step-by-Step Terraform Provisioning

Navigate to the `terraform/` directory and apply the declarative configuration:

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your project IDs, region, and authorized user emails
terraform init
terraform apply -auto-approve
```

- **What Terraform Provisions**:
  1. Activates required Google Cloud APIs (`aiplatform`, `run`, `firestore`, `bigquery`, `dataplex`, `cloudtrace`, `logging`).
  2. Creates the least-privilege runtime service account (`ca-agent-runtime@<project>.iam.gserviceaccount.com`).
  3. Provisions the serverless Firestore Native database (`conversational-analytics-platform`) and KNN vector composite index (`memories_vector_index`).
  4. Provisions the centralized BigQuery telemetry dataset (`adk_logs`) and audit tables.
  5. Deploys the Google Cloud Run V2 service (`conversational-analytics-v2`).

#### 5.2.4. Container Compilation & Continuous Deployment

Whenever domain business logic, golden queries, or Python tool wrappers are updated, build and deploy a new container revision:

1. **Submit Container Build to Cloud Build**: From the repository root, package the Docker image and push to Google Artifact Registry:

```bash
gcloud builds submit --tag us-central1-docker.pkg.dev/<PROJECT_ID>/conversational-analytics/agent:latest
```

*(The repository `.gcloudignore` automatically excludes `node_modules/`, `venv/`, and `terraform/` to ensure fast builds).*

2. **Roll Out Cloud Run Revision**: Update the running Cloud Run service to serve 100% of traffic from the new container image:

```bash
gcloud run services update conversational-analytics-v2 \
    --region=us-central1 \
    --image=us-central1-docker.pkg.dev/<PROJECT_ID>/conversational-analytics/agent:latest
```

#### 5.2.5. Authenticated Production Testing

Verify production serving against the deployed HTTPS Cloud Run URL using OAuth bearer token delegation:

```bash
curl -N -X POST "https://conversational-analytics-<PROJECT_NUMBER>.us-central1.run.app/chat" \
     -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
     -H "Content-Type: application/json" \
     -d '{"message": "Show me total sales compared to forecast", "user_id": "executive_user@domain.com", "session_id": "prod_session_001"}'
```

## 6. Semantic Layer

### 6.1 What is the semantic layer?

The **Enterprise Semantic Layer** is the centralized, dynamic metadata intelligence system of CADP, powered by Google Cloud Dataplex Knowledge Catalog and the Model Context Protocol (MCP).

Rather than relying on static, hardcoded schema files that quickly drift out of date, the semantic layer provides real-time discovery of BigQuery tables, views, business glossary definitions, and data quality metrics. It acts as the bridge between natural language business questions and physical data warehouse assets.

```mermaid
flowchart TB
  Intent["User Natural Language Intent: 'Show me regional sales in EUR'"]

  subgraph Semantic["Dataplex Knowledge Catalog Semantic Layer (Data Project #1)"]
    Agent["discovery_agent / query_agent"]
    Search["Universal Catalog Semantic Search"]
    Guard["Dataset Silo Guardrail (_is_permitted): Filters strictly to enterprise-data-warehouse-prod.curated_analytics"]
    Top["Top Discovered Table Resource Names"]
    Aspects["Catalog Aspects & Data Insights (Schema, Column Docs, Golden SQL)"]
  end

  QA["query_agent (SQL Formulation Specialist)"]
  BQ["Google BigQuery Warehouse (Execution Project #2)"]

  Intent --> Agent
  Agent -->|"1. search_catalog(intent='regional sales in EUR')"| Search
  Search --> Guard
  Guard --> Top
  Agent -->|"2. get_metadata_context(resources)"| Aspects
  Aspects -->|"Enriched Context Window YAML"| QA
  QA --> BQ
```

### 6.2 How does the Semantic Layer Work?

The semantic layer operates via a two-step MCP discovery pipeline enriched by programmatic security guardrails:

#### 6.2.1. Dynamic Resource Entries & Modular Aspects

- In Dataplex Knowledge Catalog, data assets are indexed as standardized entries (`projects/{project}/locations/{location}/entryGroups/{group}/entries/{entry}`).
- Each entry is enriched with **Aspects**: modular metadata bundles containing column data types, business taxonomy tags, owner contact info, and automated data quality scorecards.

#### 6.2.2. Two-Step MCP Discovery Pipeline

- **Step 1: Semantic Intent Search (`search_catalog`)**: When a user asks a question, the `discovery_agent` passes the natural language intent to `search_catalog`. The tool queries the Dataplex Universal Catalog over HTTP JSON-RPC (`https://dataplex.googleapis.com/mcp`), returning ranked table candidates.
- **Step 2: Context Retrieval (`get_metadata_context`)**: The agent takes the discovered resource names and calls `get_metadata_context`. This tool fetches the comprehensive schema documentation, column descriptions, and historical SQL query patterns mined from active BigQuery audit logs, formatting them into a clean YAML block injected directly into the LLM context window.

#### 6.2.3. Zero-Trust Dataset Silo Guardrails (`_is_permitted`)

To prevent data leakage in a multi-tenant enterprise where hundreds of tables exist in the central catalog, `knowledge_catalog_tools.py` implements a strict programmatic guardrail:

```python
def _is_permitted(resource_name: str) -> bool:
    # Extracts project and dataset from the discovered resource URI
    # Verifies against the permitted target_datasets configured in agent_config.yaml
```

- Any search result returned by Dataplex that does not belong to the departmental target dataset (e.g., `enterprise-data-warehouse-prod.curated_analytics`) is silently discarded before reaching the LLM.

### 6.3 Setup & Configuration

Deploying the semantic layer requires enabling GCP catalog services, binding least-privilege IAM roles, and configuring target dataset boundaries.

#### 1. Enable Required APIs

Ensure Dataplex and BigQuery APIs are active on your Data Project (#1) and Platform Project (#3):

```bash
gcloud services enable dataplex.googleapis.com bigquery.googleapis.com --project=<DATA_PROJECT_ID>
gcloud services enable aiplatform.googleapis.com run.googleapis.com --project=<PLATFORM_PROJECT_ID>
```

#### 2. Least-Privilege IAM Binding

Grant the runtime service account (`ca-agent-runtime`) read-only access to the central Knowledge Catalog in the Data Project (#1):

```bash
gcloud projects add-iam-policy-binding <DATA_PROJECT_ID> \
    --member="serviceAccount:ca-agent-runtime@<PLATFORM_PROJECT_ID>.iam.gserviceaccount.com" \
    --role="roles/dataplex.catalogViewer"
gcloud projects add-iam-policy-binding <DATA_PROJECT_ID> \
    --member="serviceAccount:ca-agent-runtime@<PLATFORM_PROJECT_ID>.iam.gserviceaccount.com" \
    --role="roles/mcp.toolUser"
```

#### 3. Configure Target Dataset Boundaries (`config/agent_config.yaml`)

In your project repository, define the authorized BigQuery reporting datasets:

```yaml
# config/agent_config.yaml
bq_project: "enterprise-data-warehouse-prod"
target_datasets:
  - "curated_analytics"
```

This configuration drives both the `_is_permitted` catalog search filter and the BigQuery tool execution boundaries.

### 6.4 Alternative Future Implementation: Dataplex Business Glossaries & Synonyms

Data engineering teams can implement native Dataplex Business Glossaries (`projects/<project>/locations/<location>/glossaries/<glossary_id>`) to enrich the semantic layer with canonical business terminology and synonyms.

#### 6.4.1. Architecture & Business Glossaries

In enterprise environments, users frequently query databases using colloquial vocabulary or acronyms (e.g., asking for "turnover" or "topline" when the physical BigQuery column is named `net_sales_eur`). Dataplex solves this without modifying physical table schemas:

- **Canonical Glossary Terms**: Data stewards define standard enterprise KPI terms (e.g., term: `Net Created Sales EUR`, definition: `Physical store sales generated at checkout after returns in EUR`).
- **Synonym & Acronym Arrays**: Within each term, stewards attach an array of accepted synonyms:

```json
["turnover", "net revenue", "store sales", "created sales eur", "topline sales"]
```

- **Column-Level Binding**: The Glossary Term is linked directly to the physical BigQuery column (`enterprise-data-warehouse-prod.curated_analytics.daily_sales.net_sales_eur`).

#### 6.4.2. Runtime Resolution Mechanics

`search_catalog & get_metadata_context`

1. **Synonym Discovery (`search_catalog`)**: When a user submits an informal query ("What was our regional store turnover last week?"), `query_agent` calls `search_catalog(query="regional store turnover")`. Dataplex indexes both physical column names and attached Glossary synonyms, matching "turnover" to `curated_analytics.daily_sales`.
2. **Context Injection (`get_metadata_context`)**: Before formulating SQL, `query_agent` calls `get_metadata_context`. Dataplex returns the full schema enriched with the attached Glossary definition and synonyms:

```yaml
columns:
  name: net_sales_eur
  type: FLOAT64
  glossary_term: "Net Created Sales EUR"
  synonyms: ["turnover", "net revenue", "store sales"]
  description: "Physical store sales after returns in EUR."
```

3. The LLM reads the explicit synonym link and writes accurate SQL:

```sql
SELECT SUM(net_sales_eur) AS turnover FROM `enterprise-data-warehouse-prod.curated_analytics.daily_sales`
```

#### 6.4.3. Setup Commands (Google Cloud CLI)

To provision a Dataplex Business Glossary and attach terms in your Data Project (#1):

```bash
# 1. Create a centralized Dataplex Business Glossary
gcloud dataplex glossaries create enterprise-domain-glossary \
    --location=us-central1 \
    --project=<DATA_PROJECT_ID> \
    --display-name="Enterprise Domain Semantic Glossary"

# 2. Create a Glossary Term with synonyms
gcloud dataplex glossaries terms create net-created-sales-eur \
    --location=us-central1 \
    --glossary=enterprise-domain-glossary \
    --project=<DATA_PROJECT_ID> \
    --display-name="Net Created Sales EUR" \
    --description="Physical store sales after returns in EUR. Synonyms: turnover, net revenue, store sales."
```

#### 6.4.4. Operational Implementation Standard

To support both Platform-wide and Project team-wide glossaries, a dedicated glossary can be maintained per scope:

- **Platform-Wide (Global) Terms**: Jargon, fiscal calendars, currency standards, and universal acronyms that apply uniformly across the entire organization (e.g., `FY = Fiscal Year, EUR = Euro currency`).
- **Project Team-Wide (Local) Terms**: Specific user preferences or domain definitions scoped to a project team (for example, applying a specific default business filter for a given domain).

To bridge the gap between human business jargon and accurate BigQuery SQL execution without causing cross-departmental formula collisions, the platform implements a Two-Tier Federated Business Glossary Architecture equipped with standalone Acronym-to-SQL Resolution.

In Google Cloud Dataplex Knowledge Catalog, Business Glossary Terms (`projects/{project}/locations/{location}/glossaries/{glossary_id}/terms/{term_id}`) do not need to be physically attached or bound to a specific BigQuery table column. They can exist as **standalone, unattached business concept definitions**.

To ensure the AI agent translates an acronym into the exact required SQL formula (`SUM(...) / COUNT(...)`) and mandatory `WHERE` clause filters, each Glossary Term embeds a standardized `[SQL MAPPING RULE]` block inside its `description` payload:

```yaml
displayName: "AOV (Average Order Value)"
synonyms: ["basket size", "average order", "aov", "average basket value"]
description: |
  Average Order Value represents the average gross revenue earned per completed customer transaction across retail and digital touchpoints.
  [SQL MAPPING RULE]:
  When formulating SQL for AOV using the `orders` table:
  1. Formula: `SUM(item_price_in_eur) / COUNT(DISTINCT order_id) AS average_order_value`
  2. Mandatory Filter: Always include `WHERE order_status = 'COMPLETED'` and `is_return = false`.
  3. Grouping: If requested across a time horizon, group by `DATE_TRUNC(order_timestamp, MONTH)` unless weekly/daily is explicitly specified.
  4. Disambiguation: Never divide by `COUNT(*)` as orders contain multiple line items per `order_id`.
```

```mermaid
flowchart LR
  subgraph Glossary["Dataplex Business Glossary (Two-Tier Federated Hierarchy)"]
    Global["Platform-Wide Global Glossary (Fiscal Calendar, Standard Currencies)"]
    Local["Project Team Local Glossary (Domain KPIs & Default Filters)"]
    Term["Standalone Term: 'AOV (Average Order Value)'"]
    Syn["Synonyms: ['basket size', 'average order', 'aov', 'average basket value']"]
    Rule["Embedded [SQL MAPPING RULE]: Formula, Mandatory WHERE Filters & Grouping"]
  end

  Query["User Query: 'What was our basket size last month?'"]
  Agent["query_agent (search_catalog + get_metadata_context)"]
  SQL["Generated BigQuery SQL: SUM(item_price_in_eur) / COUNT(DISTINCT order_id) WHERE order_status = 'COMPLETED' AND is_return = false"]

  Global --> Term
  Local --> Term
  Term --> Syn
  Term --> Rule
  Query --> Agent
  Syn --> Agent
  Rule --> Agent
  Agent --> SQL
```

## 7. Memory Architecture

Firestore Native Session & Vector Store

### 7.1 What Is the Memory Architecture

The CADP Memory Architecture provides persistent state and generative personalization across multi-turn user conversations. To balance immediate context window efficiency with long-term user adaptation, the platform divides memory into two distinct operational tiers, powered entirely by Google Cloud Firestore Native:

| Dimension | Short-Term Memory (Session History) | Long-Term Memory (Firestore Vector Search) |
| :--- | :--- | :--- |
| **What It Stores** | Chronological dialogue turn logs, recent BigQuery SQL query strings, executed tool payloads, and intermediate sub-agent scratchpads. | Standalone synthesized facts, user preferences, corporate governance rules, and formatting habits (e.g., "User prefers sales metrics in EUR" or "Always format visual charts as stacked bar graphs"). |
| **Lifecycle & Scope** | Scoped strictly to a single `session_id`. Resets whenever the user clicks "New Chat" or starts a fresh conversation thread. | Scoped directly to an individual user profile (`users/{user_id}/memories`) across all past and future sessions. Persists across months or years. |
| **How It Works** | Automatically appended to the LLM context window as a rolling sequence of message turns (`types.Content`) by the ADK Runner. | Asynchronously embedded via `text-embedding-005` (768 dimensions), stored in an isolated user subcollection, and dynamically retrieved via KNN cosine similarity matching. |
| **Storage Engine** | Google Cloud Firestore Native (`adk_sessions` collection) via `FirestoreSessionService`. | Google Cloud Firestore Native (`users/{user_id}/memories` subcollections) via `save_memory_tool` and `search_memory_tool`. |

### 7.2 How It Works

The two-tier memory system operates through modular session persistence and subcollection vector similarity mechanics:

1. **Short-Term Session History (`adk_sessions`)**
   - Natively managed by our custom `FirestoreSessionService` (extending ADK's `BaseSessionService`).
   - As user conversation turns occur, the service serializes dialogue messages (`types.Content`) directly into NoSQL document fields under `adk_sessions/{app_name}_{user_id}_{session_id}`.
   - Ensures serverless cold-start safety: if a Cloud Run instance scales down or restarts, the rolling conversation history is preserved intact.

2. **Why Subcollection Architecture for Long-Term Memory?**
   A common pitfall in NoSQL AI applications is placing all tenant memories into a single global table with a `"userId"` property filter. That anti-pattern requires complex composite indexing `(userId ASC + vector_embedding flat)`, risks cross-tenant data leaks if a filter is omitted, and creates a single point of contention.
   By structuring Firestore as a **document-subcollection hierarchy** `(users/{user_id}/memories/{memory_doc_id})`:
   - **Zero Composite Index Required**: Because all documents inside `users/{user_id}/memories` inherently belong 100% to that specific user, executing a similarity search on that subcollection requires only a single-field vector index on `vector_embedding`. No `userId` index field is needed.
   - **Physical Data Isolation**: A query against `db.collection("users").document("user_A").collection("memories")` is physically locked to that user's path. Total user privacy is guaranteed by database structure.

3. **Dynamic Identity Routing via `ContextVar`**
   How do background ADK tool functions (`save_memory` and `search_memory`) know who the logged-in frontend user is without hardcoding?
   - **Frontend Authentication**: When a user logs into the UI, their verified email / JWT ID is passed in the `X-Goog-Authenticated-User-Email` header to `POST /chat`.
   - **Context Binding (`ca_agent/app.py`)**: Before streaming ADK events, the endpoint binds their email to an asynchronous, thread-safe context variable in `ca_agent/config.py`:

```python
user_id_token = current_user_id.set(caller_user_id)  # e.g., "executive_user@company.com"
```

   - **Automatic Tool Resolution (`ca_agent/tools/memory_tools.py`)**: When an LLM agent invokes a memory tool (which often defaults `user_id="executive_user"`), `_resolve_user_id(...)` intercepts it and reads `current_user_id.get()`, automatically redirecting the read/write operation to the active user's subcollection.

4. **KNN Vector Similarity Retrieval in Action**
   When the user asks a question like "What chart or currency do I prefer?":
   - `search_memory_tool` takes the query string and passes it to Vertex AI's `text-embedding-005` model, returning a 768-dimensional float array.
   - It executes the official Python SDK KNN query against the user's subcollection:

```python
collection_ref = db.collection("users").document(target_user).collection("memories")
vector_query = collection_ref.find_nearest(
    vector_field="vector_embedding",
    query_vector=Vector(query_vector),
    distance_measure=DistanceMeasure.COSINE,
    limit=3,
)
```

   - Firestore calculates the cosine distance across the user's saved vector embeddings and returns the top 3 most semantically similar historical preference facts to the LLM prompt context.

### 7.3 Setup & Configuration

Both memory tiers are governed declaratively by Terraform and initialized in the FastAPI backend server.

1. **Automated Provisioning via Terraform (`terraform/main.tf`)**
   When you run `terraform apply`, Terraform provisions the database, assigns least-privilege roles, and configures the vector index automatically:

```hcl
resource "google_firestore_database" "session_db" {
  name        = "conversational-analytics-platform"
  location_id = "nam5"
  type        = "FIRESTORE_NATIVE"
}

resource "google_firestore_index" "memories_vector_index" {
  database   = google_firestore_database.session_db.name
  collection = "memories" # Applies to any subcollection named memories
  fields {
    field_path = "__name__"
    order      = "ASCENDING"
  }
  fields {
    field_path = "vector_embedding"
    vector_config {
      dimension = 768 # Exact dimension of text-embedding-005
      flat {}
    }
  }
}
```

2. **Google Cloud CLI Vector Index Creation**
   If provisioning manually without Terraform, execute the following `gcloud` command to build the KNN subcollection index:

```bash
gcloud firestore indexes composite create \
  --project=your-gcp-project-id \
  --database=conversational-analytics-platform \
  --collection-group=memories \
  --query-scope=COLLECTION \
  --field-config=field-path=vector_embedding,vector-config='{"dimension":"768", "flat": "{}"}'
```

3. **Backend Storage Toggle (`ADK_STORAGE_MODE`)**
   In your deployed environment or `.env` configuration, ensure `ADK_STORAGE_MODE=FIRESTORE` is toggled on. In `ca_agent/app.py`, the backend instantiates `FirestoreSessionService`:

```python
STORAGE_MODE = os.environ.get("ADK_STORAGE_MODE", "FIRESTORE").upper()
if STORAGE_MODE in ("FIRESTORE", "GCP", "GCP_FIRESTORE"):
    session_service = FirestoreSessionService(project=PROJECT_ID, database="conversational-analytics-platform")
```

### 7.4 Alternative Future Implementation

Vertex AI Memory Bank - `VertexAiMemoryBankService`

While CADP currently utilizes serverless Firestore Native Vector Search for explicit identity-scoped long-term memory, ADK also provides native support for Google Cloud Vertex AI Memory Bank via `VertexAiMemoryBankService`.

1. **Architecture & Prerequisites**
   Unlike Firestore NoSQL vector collections, Vertex AI Memory Bank operates as a managed generative subsystem attached directly to a Vertex AI Reasoning Engine (Agent Engine) resource in Google Cloud.
   - **Prerequisite GCP Resource**: You must deploy an Agent Engine instance in Google Cloud and obtain its numeric resource ID (`agent_engine_id`, e.g., `'123456789'`). Its full resource path follows the convention: `projects/<project>/locations/us-central1/reasoningEngines/<agent_engine_id>`.
   - **Required IAM Permissions**: The Cloud Run service account (`ca-agent-runtime@...`) must hold `roles/aiplatform.user` on the platform project to execute `aiplatform.reasoningEngines.memories.create`, `generate`, and `search` API requests.

2. **Python Initialization & ADK `Runner` Wiring**
   To implement `VertexAiMemoryBankService` in a future iteration, import and pass the service directly into ADK's canonical `Runner` alongside `session_service`:

```python
from google.adk.memory.vertex_ai_memory_bank_service import VertexAiMemoryBankService
from google.adk.runners import Runner

# 1. Instantiate the managed Vertex AI Memory Bank service
memory_service = VertexAiMemoryBankService(
    project=PROJECT_ID,
    location="us-central1",
    agent_engine_id="123456789"  # Deployed Reasoning Engine numeric ID
)

# 2. Attach both short-term session storage and long-term memory to the ADK Runner
runner = Runner(
    app=app,
    session_service=session_service,  # Short-Term dialogue memory (Firestore)
    memory_service=memory_service     # Long-Term managed Memory Bank (Vertex AI)
)
```

Once attached to `Runner`, ADK automatically intercepts completed session trajectories (`add_session_to_memory`) and triggers background summarization tasks that index key facts into the managed Reasoning Engine memory store.

3. **Trade-Off Comparison: Firestore Vector Tools vs. Vertex AI Memory Bank**

| Architectural Dimension | Current CADP Model (`Firestore Vector Tools`) | Managed ADK Model (`VertexAiMemoryBankService`) |
| :--- | :--- | :--- |
| **GCP Prerequisites** | Uses existing Firestore Native database | Requires a deployed Reasoning Engine (`agent_engine_id`) |
| **Control Model** | Explicit Tool-Driven: LLM explicitly chooses when to invoke `save_memory` vs. `search_memory` | Implicit Lifecycle Hook: ADK automatically ingests completed sessions into memory |
| **Tenant Isolation** | Explicit Email Subcollections: `users/{email}/memories` guarantees strict multi-tenant isolation | Scoped by Reasoning Engine instance or session metadata filters |
| **Cost & Latency** | Serverless pay-per-read/write; zero idle cost with sub-100ms KNN cosine distance queries | Managed Reasoning Engine compute infrastructure |

### 7.5 Multi-Agent & Multi-Project Long-Term Memory Architecture

- **Cross-Agent (Global) Memory**: Users have enterprise-wide preferences, formatting rules, and corporate governance habits that apply across every interaction regardless of which departmental agent they are conversing with (e.g., "Always format financial sales results in EUR currency" or "I prefer bulleted executive summaries").
- **Agent-Specific (Local) Memory**: Each specialist agent has domain-unique assumptions, default filtering rules, and workflow nuances that must remain strictly local to that agent's dataset (e.g., For `agent_A` (Retail Store Agent): "Default to in-store sales only"; For `agent_B` (Omnichannel Agent): "Always compare in-store sales against online e-commerce sales").

```mermaid
flowchart LR
  Call["Agent Tool Call: save_memory(fact, scope, category)"]
  Decide{"Analyze Intent & Scope"}
  Global["Scope = 'GLOBAL' (Exposed across ALL agent_ids)"]
  Local["Scope = 'AGENT_SPECIFIC' (Locked to current agent_id)"]
  Write["Firestore Write: users/{user_id}/memories/{doc_id}"]

  Call --> Decide
  Decide -->|"Universal Preference, Currency, Tone, Timezone, Executive Habit"| Global
  Decide -->|"Dataset-Specific Filter, Domain Rule, Local Assumption"| Local
  Global --> Write
  Local --> Write
```

To satisfy both requirements without duplicating data or introducing multi-query latency overhead, the platform utilizes a Centralized Memory Hub with Metadata-Driven Scope & Pre-Filtered Vector Search.

Rather than isolating long-term memory inside individual, siloed GCP project databases, all departmental agent deployments connect to a Shared Central Memory Firestore Project.

When an agent invokes the memory persistence tool (`save_memory`), the tool (or function calling schema) determines the appropriate `scope`:

1. **`scope = "GLOBAL"`**
   - **Criteria**: General user habits, formatting preferences, currency selections, tone of voice, or professional role descriptions that are universally true regardless of the departmental context.
   - **Examples**:
     - "Format all currency numbers in EUR."
     - "I am the VP of Retail Operations; keep summaries high-level and bulleted."
     - "Always include week-over-week (WoW) percentage change when showing time-series data."

2. **`scope = "AGENT_SPECIFIC"`**
   - **Criteria**: Analytical assumptions, specific table/metric filters, or domain rules that only make logical sense inside the current agent's dataset boundary.
   - **Examples**:
     - For `agent_A` (In-Store Retail Agent): "By default, only query physical store sales; exclude outlet locations unless asked."
     - For `agent_B` (Omnichannel Agent): "Always compare in-store sales against online e-commerce sales side-by-side."
     - For `agent_C` (Finance Agent): "When calculating gross margin, always use the post-tax revenue column."

## 8. AgentOps

(Evaluation, Traces, Observability & Logging)

In enterprise AI engineering, operating autonomous multi-agent systems at production scale requires a disciplined AgentOps operational framework. Rather than treating evaluation, tracing, observability, and logging as fragmented utilities, CADP consolidates all four operational pillars into a cohesive AgentOps Lifecycle powered natively by Google ADK, Google Cloud Operations, and BigQuery.

```mermaid
flowchart LR
  subgraph Runtime["CADP AgentOps Lifecycle & Operational Matrix"]
    CR["Cloud Run Container / ADK App Runner"]
    Job["Cloud Run Job / Pytest Regression Runner"]

    Log["8.4 Logging Pillar (ADK LoggingPlugin -> Cloud Logging)"]
    Trace["8.2 Traces Pillar (ADK OpenTelemetry -> Cloud Trace)"]
    Obs["8.3 Observability Pillar (ADK BigQueryAgentAnalyticsPlugin -> adk_logs)"]
    Eval["8.1 Evaluation Pillar (sync_evals_to_bigquery -> adk_logs.dim_metric_runs)"]

    Dash["Executive Dashboards & adk web UI"]

    CR -->|"1. Structured Logs"| Log
    CR -->|"2. Distributed Waterfalls"| Trace
    CR -->|"3. Production Analytics"| Obs
    Job -->|"4. Automated Scorecards"| Eval
    Obs -->|"5. SQL Queries"| Dash
    Eval -->|"5. SQL Queries"| Dash
  end
```

### 8.1 Evaluation ([ADK Evaluation Criteria](https://adk.dev/evaluate/criteria/))

Automated evaluation prevents prompt drift, schema hallucination, and regression across multi-agent toolchains before code reaches production.

#### 8.1.1. How It Is Set Up (Terraform Configuration)

BigQuery Scorecard Tables (`terraform/main.tf`): Declaratively provisions two centralized evaluation tables inside Platform Project (#3) dataset `adk_logs`:

1. `dim_metric_runs`: Records suite-level summary metrics, threshold pass/fail flags, and run timestamps.
2. `dim_metric_items`: Records turn-by-turn question/answer breakdowns and judge reasoning strings.

Cloud Run Evaluation Job (`terraform/main.tf`): Provisions an on-demand batch evaluation runner named `conversational-analytics-eval-job` using the exact same container image (`var.container_image`) and least-privilege service account (`google_service_account.agent_sa.email`) as the live web API.

#### 8.1.2. How It Works in Code

`tests/eval/test_agent.py` & `sync_evals_to_bigquery.py`

- Built on ADK's `LocalEvalService` and Pytest.
- Discovers and runs all golden domain KPI regression test suites (`domain_easy_kpis.evalset.json`, `domain_medium_kpis.evalset.json`, `domain_advanced_kpis.evalset.json`, and multi-turn clarification suite `domain_multiturn_clarification.evalset.json`).
- Applies LLM-as-a-Judge semantic rubrics (`final_response_match_v2` with threshold 0.3) to score answers against ground-truth expectations.
- Upon completion, executes `ca_agent/sync_evals_to_bigquery.py` to stream local `.adk/eval_history/` scorecard JSON records into BigQuery `adk_logs`.

#### 8.1.3. How to Use It

1. **Run in Google Cloud via Cloud Run Job (Recommended)**:

```bash
gcloud run jobs execute conversational-analytics-eval-job --region=us-central1
```

2. **Run Locally on Your Workstation**:

```bash
GOOGLE_CLOUD_PROJECT=<YOUR_PLATFORM_PROJECT_ID> make test
```

3. **View Results in BigQuery Console**: Navigate to `BigQuery -> Platform Project (#3) -> adk_logs -> dim_metric_runs / dim_metric_items` to query historical accuracy scorecards.

### 8.2 Traces ([ADK Traces](https://adk.dev/observability/traces/))

Distributed tracing maps every multi-agent turn, tool invocation, sub-agent handoff (`transfer_to_agent`), and BigQuery SQL execution as an interactive waterfall timing diagram.

#### 8.2.1. How It Is Set Up (Terraform Configuration)

- Enforces activation of `cloudtrace.googleapis.com` via `google_project_service.enabled_services`.
- Grants `roles/cloudtrace.agent` to the runtime service account (`google_service_account.agent_sa`), allowing containers to write OpenTelemetry span waterfalls directly to Google Cloud Trace.

#### 8.2.2. How It Works in Code (`ca_agent/tracing.py`)

- Built on OpenTelemetry SDK and ADK's native telemetry hook `google_cloud.get_gcp_exporters(enable_cloud_tracing=True)`.
- Initialized at application startup via `init_tracing()`.
- Binds an OpenTelemetry `Resource` tagged with `gcp.project_id` and registers the global tracer using `maybe_set_otel_providers()`.

#### 8.2.3. How to Use It

1. Navigate to Google Cloud Console -> Trace -> Trace Explorer.
2. Filter by service name `ca_agent` or inspect individual user sessions by adding the OpenTelemetry label filter:

```yaml
label:session_id="<your-session-id>"
```

3. Click any trace tree to inspect step-by-step latency breakdown across agent routing, Dataplex catalog lookup, and BigQuery execution.

To find in GCP:
- **Navigation Path**: Main Menu > Observability > Trace.
- **Where to look**: Click on Trace Explorer. Here you can investigate application latency, view trace timelines, and identify performance bottlenecks.

### 8.3 Observability ([ADK Observability](https://adk.dev/observability/))

Comprehensive observability combines live production conversation analytics with interactive visual inspection tools.

#### 8.3.1. How It Is Set Up (Terraform Configuration)

- Provisions dataset `adk_logs` and physical production table `conversational_analytics_production_logs` with day-partitioning (`timestamp`) and clustering (`event_type`, `agent`, `user_id`).

#### 8.3.2. How It Works in Code

(`ca_agent/app.py` lines 74–92)

- Implements ADK's `BigQueryAgentAnalyticsPlugin` (toggled via feature flag `ENABLE_BQ_LOGS=True`).
- **22 Virtual Analytics Views**: At container startup, the plugin automatically executes DDL scripts that build 22 clean analytical SQL views over the physical table (`v_llm_request`, `v_llm_response`, `v_tool_starting`, `v_tool_completed`, `v_tool_error`, `v_agent_transfer`, etc.) tagged with `adk_schema_version: 1`.

#### 8.3.3. How to Use It

1. **Local Interactive Inspection (`adk web`)**:

```bash
adk web ca_agent/
```

2. Launch the local ADK Web server and open `http://localhost:8000` to inspect step-by-step reasoning waterfalls and tool call payloads visually.

### 8.4 Logging ([ADK Logging](https://adk.dev/observability/logging/))

Structured logging captures application lifecycle events, container health, and detailed console output for Site Reliability Engineering (SRE) and audit compliance.

#### 8.4.1. How It Is Set Up (Terraform Configuration)

- Enforces activation of `logging.googleapis.com`.
- Grants `roles/logging.logWriter` to the runtime service account (`google_service_account.agent_sa`), allowing container stdout/stderr streams to be automatically ingested into Google Cloud Logging.

#### 8.4.2. How It Works in Code

(`ca_agent/app.py` lines 72 & 114)

- Attaches ADK's `LoggingPlugin()` directly to the root `App` instance:

```python
plugins_list = [LoggingPlugin()]
app = App(name=app_name, root_agent=root_agent, plugins=plugins_list)
```

- Every agent turn, tool input/output, and runtime warning is formatted cleanly as JSON.

#### 8.4.3. How to Use It

1. Navigate to Google Cloud Console -> Logs Explorer.
2. Filter by resource type to view live production chat logs or batch evaluation logs:

```yaml
resource.type="cloud_run_revision" AND resource.labels.service_name="conversational-analytics"
```

3. Or for automated evaluation executions:

```yaml
resource.type="cloud_run_job" AND resource.labels.job_name="conversational-analytics-eval-job"
```

To find in GCP:
- **Navigation Path**: Main Menu > Observability > Logging.
- **Where to look**: Click on Logs Explorer. This is the primary interface where you can write queries to search, filter, and analyze all log data ingested by GCP and your agents.

Suggested filters:

```yaml
resource.type="cloud_run_revision" resource.labels.service_name="conversational-analytics"
```

### 8.5 Multi-Project Telemetry & Observability Architecture

- **Central Platform Oversight (Global Tier)**: The central platform engineering and FinOps teams require 100% consolidated access to every reasoning step, LLM token count, BigQuery execution duration, and error traceback across all deployed agents in a single Central Platform Project (`central_platform_project`).
- **Project Team Self-Service (Local Tier)**: Departmental developers and data analysts managing `agent_A` need full visibility into their specific agent's execution logs and latency waterfall traces to debug prompts and optimize BigQuery SQL queries. However, they must never be granted read access to the Central Platform Project's raw data pool, as doing so would expose sensitive conversational prompts, internal user identities, and financial data belonging to `agent_B` (`team_project_B`).

Because Google Cloud Trace (`roles/cloudtrace.user`) is strictly **project-scoped** (lacking span-level or attribute-based IAM filters), granting project teams trace access on the central project is unviable.

To solve this without compromising self-service debugging, the platform implements Dual-Export OpenTelemetry Tracing alongside Cross-Project BigQuery Authorized Views.

#### 8.5.1 Dual-Export OpenTelemetry Tracing

To allow Project Team A to inspect their trace waterfalls in the native GCP Console Trace Explorer without accessing `central_platform_project`, the application's OpenTelemetry tracer provider registers two `CloudTraceSpanExporter` processors running simultaneously.

#### 8.5.2 Cross-Project BigQuery Authorized View

While OpenTelemetry dual-exports trace waterfalls directly to the local project, all structured JSON production logs (`conversational_analytics_production_logs`) and evaluation runs remain centralized inside `central_platform_project.adk_logs`.

To provide Project Team A with self-service query and dashboard access to their logs from within `team_project_A`—without granting direct `roles/bigquery.dataViewer` on the central dataset—we establish a BigQuery Authorized View.

## 9. Authentication & Authorization

### 9.1 Core Security Principles

When building an AI agent for a global enterprise, security is the highest priority. You cannot simply build an AI chatbot that connects to corporate financial tables with a root password, because any employee asking a question might accidentally see data they are not authorized to view.

To solve this, the CADP security architecture separates security into two concepts:

- **Authentication (Who are you?)**: Verifying that the person logging into the chat application is actually an authenticated corporate employee (e.g., `jane.doe@company.com`).
- **Authorization (What are you allowed to see and do?)**: Ensuring that when the AI agent generates a BigQuery SQL query, the database only returns the specific rows and columns that this exact human employee is legally permitted to view.

### 9.2 How It Works - The Two Identities & Two Modes

To understand how security works without getting lost in cloud jargon, it helps to understand that there are two distinct identities interacting inside the platform at all times:

#### 9.2.1 The Two Identities

1. **The Robot Identity (Service Account `ca-agent-runtime`)**: This is the automated service account attached to the serverless Cloud Run container. The Robot Identity needs permissions to wake up, call Gemini AI models, write system logs, and save chat transcripts in Firestore. However, in enterprise mode, the Robot Identity is NOT allowed to read sensitive business tables directly.
2. **The Human Identity (The Logged-in User)**: This is the real corporate employee sitting at their laptop typing into the chat UI (e.g., `jane.doe@company.com`).

#### 9.2.2 Pluggable Query Authorization Modes

(`USER_DELEGATION` vs `SERVICE_ACCOUNT`)

How does the backend decide whose identity to use when running BigQuery SQL? The platform provides a toggle in `terraform.tfvars` called `bq_auth_mode`:

**Mode A**: User Delegation Mode (`bq_auth_mode = "USER_DELEGATION"`) is recommended for Enterprise.

This is the gold standard for zero-trust data governance. Here is step-by-step how it works in plain English:

- When Jane logs into the React frontend, her web browser asks Google Identity Services to verify who she is.
- Google gives Jane's browser two digital security passes:
  - **An ID Token (JWT)**: Tells the backend "My email is `jane.doe@company.com`". The backend uses this to load Jane's private Firestore chat history and user memories (`current_user_id`).
  - **An OAuth Access Token**: A short-lived security key that allows the backend to perform actions on Jane's personal behalf. The backend stores this key in a thread-safe variable (`bq_user_token`).
- When the AI agent generates a BigQuery SQL query (e.g., `SELECT * FROM sales`), the tool `run_sql_query` does not use the Robot Identity to run the SQL. Instead, it attaches Jane's personal OAuth Access Token to the database request.
- **Why this works seamlessly**: Because BigQuery receives the request under Jane's personal identity, BigQuery Row-Level Security (RLS) and Column-Level Security rules automatically activate. If the database rules state that Jane is only allowed to view UK sales, BigQuery will automatically filter out US sales before the AI even sees the numbers.

**Mode B**: Service Account Mode (`bq_auth_mode = "SERVICE_ACCOUNT"`) is primarily for demos and automation.

In this mode, the backend ignores the human's OAuth token and executes all BigQuery SQL queries using the automated Robot Identity (`ca-agent-runtime`). Anyone chatting with the agent will see whatever data the Robot is authorized to view. This mode is useful for public demos, local simulation, or background scheduled tasks where no human user is signed in.

### 9.3 Setup & Configuration

Setting up authentication requires three steps: configuring frontend sign-in, assigning IAM permissions in Terraform, and toggling the backend mode.

1. **Configure Frontend Google Workspace Sign-In**
   In your frontend `.env` or configuration, set your Google Cloud OAuth Client ID:

```bash
VITE_GOOGLE_CLIENT_ID="123456789-abc.apps.googleusercontent.com"
```

When a user opens the web application, the Google One-Tap / OAuth popup prompts them to sign in with their corporate Google Workspace account, automatically supplying the ID Token and Access Token headers to `/chat`.

2. **Assign IAM Roles in Terraform (Who Needs What?)**
   In our 3-Project Architectural Model, Terraform assigns least-privilege permissions based on who is doing the work. Here is a table of the exact roles to assign:

| Who is asking? | GCP Project Scope | Exact IAM Role to Grant | Why do they need this role? (In plain English) |
| :--- | :--- | :--- | :--- |
| **The Robot** (`serviceAccount:ca-agent-runtime`) | Platform Project (#3) | `roles/aiplatform.user` `roles/datastore.user` `roles/logging.logWriter` `roles/cloudtrace.agent` | Allows the Cloud Run container to talk to Gemini LLMs, save chat logs in Firestore, and write debug logs and waterfall traces. |
| **The Robot** (`serviceAccount:ca-agent-runtime`) | Data Project (#1) | `roles/dataplex.catalogViewer` `roles/mcp.toolUser` | Allows the AI to search the Dataplex data dictionary to discover what table names and columns exist. |
| **The Human User** (`user:jane.doe@company.com`) | Platform Project (#3) | `roles/run.invoker` | Grants the human permission to open the web browser and send HTTP messages to the serverless Cloud Run URL. |
| **The Human User** (`user:jane.doe@company.com`) | Execution Project (#2) | `roles/bigquery.jobUser` | Required for User Delegation Mode. Grants the human permission to start a BigQuery SQL calculation job billed to this project. |
| **The Human User** (`user:jane.doe@company.com`) | Data Project (#1) | `roles/bigquery.dataViewer` *(on specific datasets)* | Grants the human legal permission to read data inside specific reporting datasets (allowing Row-Level Security rules to evaluate). |

3. **Toggle Auth Mode in `terraform/terraform.tfvars`**
   In your Terraform configuration file, declare which authorization mode you want to run in production:

```hcl
# terraform/terraform.tfvars
bq_auth_mode           = "USER_DELEGATION" # Switch to "SERVICE_ACCOUNT" for robot mode
authorized_human_users = [
  "user:jane.doe@company.com",
  "user:admin@company.com"
]
```

4. When you run `terraform apply`, Terraform automatically sets the container environment variable `BQ_AUTH_MODE=USER_DELEGATION` and binds `roles/run.invoker` to your authorized human users.

### 9.4 Additional Relevant Best Practices

#### 9.4.1 Overcoming Domain Restricted Sharing

(GCP Organization Policies)

In strict enterprise Google Cloud environments, corporate security policies (`constraints/iam.allowedPolicyMemberDomains`) forbid opening Cloud Run endpoints to the public internet (`allUsers`).

- If you try to deploy a public chatbot, Google Cloud will block the deployment with an organization policy error.
- Our architecture solves this out of the box: by listing your employees or Google Groups in `authorized_human_users`, Terraform explicitly binds `roles/run.invoker` to authenticated corporate identities, allowing secure access without violating enterprise org policies.

#### 9.4.2. Thread-Safe Token Caching (`ContextVar`)

When 50 employees chat with the Cloud Run server simultaneously, how do we make sure Jane's financial access token does not accidentally get used for another employee's SQL query?

- In asynchronous Python frameworks like FastAPI, using global variables is dangerous because concurrent requests share the same server RAM.
- CADP prevents token crossover by storing credentials inside Python `contextvars.ContextVar` (`ca_agent/config.py`):

```python
bq_user_token: ContextVar[str | None] = ContextVar("bq_user_token", default=None)
```

- A `ContextVar` acts as a thread-safe, request-isolated locker. When an HTTP request enters `/chat`, Jane's token is locked inside her specific asynchronous execution task and is automatically wiped clean the millisecond her chat stream completes. Total token isolation is guaranteed.

## 10. Summary and Recommendations

### 10.1 Strategic Alignment & Platform Standardization

The deployment of the Conversational Analytics Development Platform (CADP) represents a significant shift from isolated, bespoke AI agents to a unified, enterprise-grade architecture. To fully realize the value of this investment, existing departmental conversational tools must align with this central standard. Aligning disparate solutions ensures consistency, reduces operational overhead, and eliminates redundant infrastructure.

- **Phase-Out Legacy Solutions**: Establish a phased migration path for legacy chatbots and analytics solutions to transition their backend pipelines to the CADP Orchestrator.
- **Enforce Architectural Standards**: Require new conversational analytics initiatives to utilize the Google ADK and centralized BigQuery execution model to maintain architectural integrity.

### 10.2 Scalable Onboarding & Self-Service Enablement

Scaling conversational capabilities across the enterprise requires transitioning from high-touch, custom engineering to a self-service onboarding model. This enables diverse teams—regardless of their internal AI expertise—to deploy specialized agents quickly and safely.

- **Develop a Comprehensive Playbook**: Create step-by-step documentation, architectural blueprints, and template repositories to guide product teams through the "Clone-Configure-Deploy" workflow.
- **Establish Reusable Semantic Templates**: Provide baseline semantic layer templates for Dataplex Knowledge Catalog and MCP tool configurations, allowing teams to quickly plug in their datasets.

### 10.3 Governance, Platform Ownership, and Continuous Maintenance

A centralized platform cannot survive without defined, long-term ownership and robust governance structures. Without a dedicated team to maintain and update the platform core, system drift and technological decay will quickly compromise reliability and security.

- **Form a Dedicated Platform Team**: Establish a clear ownership structure with a dedicated platform engineering team responsible for core upgrades, security patches, and platform maintenance.
- **Track Ecosystem Evolutions**: Continuously monitor and adopt upstream releases of the Google Agent Development Kit (ADK) and Vertex AI services to leverage performance improvements and new capabilities.

### 10.4 Unified Front-End Portal Integration

The backend capabilities of CADP must be paired with an accessible, intuitive user experience. Utilizing the central corporate AI portal as the primary user interface is critical to driving broad adoption and ensuring a unified brand experience.

- **Prioritize API Integration**: Accelerate the technical integration between the Cloud Run backend SSE endpoints and the central corporate AI portal.
- **Implement a Phased UI Rollout**: Launch with a baseline chat interface to validate core connectivity and streaming, progressively introducing advanced UI features such as interactive ECharts rendering.

### 10.5 Quality Assurance, Testing, and Evaluation Rigor

The initial platform pilot has demonstrated the technical viability of the architecture, but transitioning to a production-ready system requires rigor in quality assurance and semantic correctness.

- **Expand Golden Query Datasets**: Partner with business stakeholders to develop a comprehensive catalog of golden queries, ground-truth SQL statements, and expected natural language responses.
- **Launch Structured Beta Programs**: Establish a feedback loop with a core group of business power users to gather raw interaction telemetry, identify edge-case failures, and iteratively tune semantic accuracy.

### 10.6 Advanced Functional Roadmaps and Future Extensions

While the immediate focus is operational stability, the platform architecture has been engineered to accommodate significant functional expansions. Future iterations should leverage advanced GCP capabilities to deliver deeper business insights.

- **Integrate BigQuery Conversational APIs**: Explore direct native integration of BigQuery Conversational Analytics features to streamline schema parsing and improve raw SQL execution efficiency.
- **Introduce Proactive Reasoning**: Evolve agent logic to propose contextual follow-up analysis, guiding business users to uncover deeper trends (e.g., automatically suggesting regional groupings after product queries).
