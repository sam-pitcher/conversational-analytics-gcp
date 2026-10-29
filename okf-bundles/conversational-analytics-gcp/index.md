---
okf_version: "0.2"
---

# Conversational Analytics on GCP — Knowledge Bundle

* [Architecture & Cross-Cutting Decisions](architecture/) - Decision matrix, authentication/RLS, semantic layer readiness, Knowledge Catalog active context, and evaluation across all three implementation options.
* [Google Cloud Knowledge Catalog & Active Context](knowledge_catalog/) - Knowledge Studio, Context Graph, Context Sets (`type="context-set"`), autonomous Enrichment Tasks, `lookupContext` API, Discovery Agent, Looker Core live sync, and Knowledge Catalog / Data Lineage MCP servers.
* [Memory & State Management](memory/) - Short-term session state, episodic Memory Bank, semantic few-shot retrieval, and custom persistence across CA API, Vertex AI Agent Engine, and Cloud Run.
* [Option 1: Out-of-the-Box (OOTB) Agents](option_1_ootb/) - Managed Gemini in Looker and BigQuery Conversational Analytics with zero custom backend code.
* [Option 2: Conversational Analytics API](option_2_ca_api/) - Embedding Google's managed `geminidataanalytics` API and Native Looker 4.0 `ConversationalAnalytics` API into custom applications, Slack/Teams bots, and portals.
* [Option 3: Custom Agent Implementation](option_3_custom_agent/) - Full-control multi-agent systems built with Google ADK, Looker MCP, BigQuery Toolsets, Knowledge Catalog MCP, and deployed on Vertex AI Agent Engine or Cloud Run.
* [Attested Computations](computations/) - Sanctioned, deterministically verifiable SQL and Looker telemetry queries for auditing agent cost and accuracy.
* [References, Executors & Attesters](references/) - IAM matrices, API error catalogs, executor skills, and deterministic attestation scripts.
