# Activity Log — GCP Conversational Analytics OKF Bundle

## 2026-10-27

- Ingested 22 official Google Cloud Conversational Analytics API documentation pages (`https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/overview` and child pages) covering architecture, key concepts, integration patterns, state management, A2A orchestration, authentication, IAM access control, Python SDK, HTTP REST, system instructions, BigQuery/Looker/Database authored context, Vega-Lite chart rendering, cost management, quotas, limitations, locations, security/compliance, retention, and troubleshooting.
- Created root bundle index [index.md](index.md) (`okf_version: "0.2"`).
- Created ` architecture/` section ([architecture/index.md](architecture/index.md)):
  - [architecture/decision_matrix.md](architecture/decision_matrix.md) (`Overview`)
  - [architecture/semantic_layer_readiness.md](architecture/semantic_layer_readiness.md) (`Overview`)
  - [architecture/knowledge_catalog_and_context_graph.md](architecture/knowledge_catalog_and_context_graph.md) (`Architecture` — Google Cloud Knowledge Catalog `lookupContext` API, Remote MCP Server `https://dataplex.googleapis.com/mcp`, Business Glossaries, Custom Aspects, and BigQuery Data Insights)
  - [architecture/authentication_and_rls.md](architecture/authentication_and_rls.md) (`Overview`)
  - [architecture/evaluation_and_observability.md](architecture/evaluation_and_observability.md) (`Overview`)
  - [architecture/local_dev_vs_production_deployment.md](architecture/local_dev_vs_production_deployment.md) (`Playbook`)
  - [architecture/performance_and_latency_engineering.md](architecture/performance_and_latency_engineering.md) (`Architecture`)
  - [architecture/security_defense_in_depth.md](architecture/security_defense_in_depth.md) (`Architecture`)
- Created `knowledge_catalog/` section ([knowledge_catalog/index.md](knowledge_catalog/index.md)):
  - [knowledge_catalog/knowledge_studio_and_context_sets.md](knowledge_catalog/knowledge_studio_and_context_sets.md) (`Concept` — Knowledge Studio, Context Graph, Context Sets `type="context-set"`, 4 entry types `query-templates_*`, `semantic-models_*`, `concepts_*`, `documents_*`, and 3-tier agent consultation hierarchy)
  - [knowledge_catalog/enrichment_tasks_and_self_learning.md](knowledge_catalog/enrichment_tasks_and_self_learning.md) (`Guide` — Enrichment Tasks/Jobs/Runs, Knowledge Signals, `.jsonl` evaluation guardrails, self-learning from traces, and custom ADK enrichment agents)
  - [knowledge_catalog/lookup_context_and_discovery_agent.md](knowledge_catalog/lookup_context_and_discovery_agent.md) (`Guide` — Two-step `search_entries` `semantic_search=True` + `lookup_context` ADK pattern, `LookupEntryLinks`, and Looker Core live sync)
  - [knowledge_catalog/knowledge_catalog_mcp_and_lineage.md](knowledge_catalog/knowledge_catalog_mcp_and_lineage.md) (`Guide` — Local MCP Toolbox `--prebuilt dataplex`, Remote MCP `dataplex.googleapis.com/mcp`, Data Lineage MCP `datalineage.googleapis.com/mcp`, 4 MCP skills, Model Armor, and Antigravity CLI `agy` testing)
- Created `memory/` section ([memory/index.md](memory/index.md)):
  - [memory/memory_taxonomy.md](memory/memory_taxonomy.md) (`Overview`)
  - [memory/ca_api_session_and_context.md](memory/ca_api_session_and_context.md) (`Overview`)
  - [memory/agent_engine_memory_bank.md](memory/agent_engine_memory_bank.md) (`Overview`)
  - [memory/custom_memory_stores.md](memory/custom_memory_stores.md) (`Overview`)
- Created `option_1_ootb/` section ([option_1_ootb/index.md](option_1_ootb/index.md)):
  - [option_1_ootb/looker_conversational_analytics.md](option_1_ootb/looker_conversational_analytics.md) (`Overview`)
  - [option_1_ootb/bigquery_conversational_analytics.md](option_1_ootb/bigquery_conversational_analytics.md) (`Overview`)
  - [option_1_ootb/lookml_optimization_playbook.md](option_1_ootb/lookml_optimization_playbook.md) (`Playbook`)
  - [option_1_ootb/bigquery_metadata_playbook.md](option_1_ootb/bigquery_metadata_playbook.md) (`Playbook`)
- Created `option_2_ca_api/` section ([option_2_ca_api/index.md](option_2_ca_api/index.md)):
  - [option_2_ca_api/ca_api_overview.md](option_2_ca_api/ca_api_overview.md) (`Service`)
  - [option_2_ca_api/looker_native_ca_api.md](option_2_ca_api/looker_native_ca_api.md) (`Service`)
  - [option_2_ca_api/data_agent_provisioning.md](option_2_ca_api/data_agent_provisioning.md) (`Playbook`)
  - [option_2_ca_api/published_vs_inline_context.md](option_2_ca_api/published_vs_inline_context.md) (`Architecture`)
  - [option_2_ca_api/streaming_and_chart_rendering.md](option_2_ca_api/streaming_and_chart_rendering.md) (`Playbook`)
  - [option_2_ca_api/ca_api_deployment_playbook.md](option_2_ca_api/ca_api_deployment_playbook.md) (`Playbook`)
- Created `option_3_custom_agent/` section ([option_3_custom_agent/index.md](option_3_custom_agent/index.md)):
  - [option_3_custom_agent/custom_agent_architecture.md](option_3_custom_agent/custom_agent_architecture.md) (`Overview`)
  - [option_3_custom_agent/vertex_ai_agent_engine_deployment.md](option_3_custom_agent/vertex_ai_agent_engine_deployment.md) (`Playbook`)
  - [option_3_custom_agent/cloud_run_custom_deployment.md](option_3_custom_agent/cloud_run_custom_deployment.md) (`Playbook`)
  - [option_3_custom_agent/mcp_and_looker_integration.md](option_3_custom_agent/mcp_and_looker_integration.md) (`Overview`)
  - [option_3_custom_agent/a2a_multi_agent_orchestration.md](option_3_custom_agent/a2a_multi_agent_orchestration.md) (`Overview`)
  - [option_3_custom_agent/deterministic_guardrails_and_attestation.md](option_3_custom_agent/deterministic_guardrails_and_attestation.md) (`Overview`)
- Created `computations/` section ([computations/index.md](computations/index.md)):
  - [computations/bq_ca_cost_and_job_audit.md](computations/bq_ca_cost_and_job_audit.md) (`Attested Computation`)
  - [computations/looker_ca_query_telemetry.md](computations/looker_ca_query_telemetry.md) (`Attested Computation`)
- Created `references/` section ([references/index.md](references/index.md)):
  - [references/iam_roles_matrix.md](references/iam_roles_matrix.md) (`Reference`)
  - [references/quotas_limits_and_errors.md](references/quotas_limits_and_errors.md) (`Reference`)
  - [references/skills/index.md](references/skills/index.md)
  - [references/skills/run-on-bq.md](references/skills/run-on-bq.md) (`Playbook`)
  - [references/skills/run-on-looker.md](references/skills/run-on-looker.md) (`Playbook`)
  - `references/attesters/sql-equality.py`

## 2026-10-28

- Added [architecture/tdd_blueprint_and_authoring_guide.md](architecture/tdd_blueprint_and_authoring_guide.md) (`Playbook`) defining Track A (Option 1 OOTB), Track B (Option 2 Direct CA API Backend), and Track C (Option 3 Custom ADK Multi-Agent Platform) TDD blueprints.
- Added [references/skills/write-ca-tdd.md](references/skills/write-ca-tdd.md) (`Playbook`) and [references/skills/assess-and-setup-option.md](references/skills/assess-and-setup-option.md) (`Playbook`) for enterprise option qualification, TDD authoring, and production setup.

## 2026-11-26

- **Update**: Upgraded [option_2_ca_api/looker_native_ca_api.md](option_2_ca_api/looker_native_ca_api.md), [option_2_ca_api/streaming_and_chart_rendering.md](option_2_ca_api/streaming_and_chart_rendering.md), [memory/ca_api_session_and_context.md](memory/ca_api_session_and_context.md), and [option_2_ca_api/index.md](option_2_ca_api/index.md) to Looker API `4.0.26.24` (`ConversationalAnalytics`) and official best practices (`ca-apis-in-looker-api-best-practices`): incremental HTTP streaming on `POST /api/4.0/conversational_analytics/chat`, mandatory post-turn message persistence via `POST /api/4.0/conversations/{id}/messages` (`WriteConversationMessages`), `thinking_mode` (`FAST` default vs `THINKING`), Dashboard Agents (`dashboard_id`, `project_name`), Python Code Interpreter `AnalysisMessage` parsing, read-only `GoldenQuery.is_active` (50/agent cap), and official `?id=...` query parameter on batch `DELETE` endpoints.
- **Update**: Fixed Pattern 2 cross-link in [architecture/decision_matrix.md](architecture/decision_matrix.md) to point to [option_2_ca_api/looker_native_ca_api.md](option_2_ca_api/looker_native_ca_api.md).
