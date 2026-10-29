-- =============================================================================
-- AgentOps BigQuery Analytics Views & Cross-Project Authorized View (TDD §8.3)
-- =============================================================================
-- Target Dataset: `adk_logs`
-- Base Table: `adk_logs.conversational_analytics_production_logs`
-- Partitioned by `DATE(timestamp)`, Clustered by `agent`, `event_type`, `session_id`

-- 1. LLM Request View (`v_llm_request`)
CREATE OR REPLACE VIEW `adk_logs.v_llm_request` AS
SELECT
  timestamp,
  session_id,
  invocation_id,
  user_id,
  agent,
  JSON_VALUE(content, '$.model') AS model_name,
  JSON_VALUE(content, '$.prompt') AS prompt_preview
FROM `adk_logs.conversational_analytics_production_logs`
WHERE event_type = 'LLM_REQUEST';

-- 2. LLM Response & Token Consumption View (`v_llm_response`)
CREATE OR REPLACE VIEW `adk_logs.v_llm_response` AS
SELECT
  timestamp,
  session_id,
  invocation_id,
  user_id,
  agent,
  CAST(JSON_VALUE(content, '$.usage_metadata.prompt_token_count') AS INT64) AS prompt_tokens,
  CAST(JSON_VALUE(content, '$.usage_metadata.candidates_token_count') AS INT64) AS completion_tokens,
  CAST(JSON_VALUE(content, '$.usage_metadata.total_token_count') AS INT64) AS total_tokens,
  CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64) AS latency_ms
FROM `adk_logs.conversational_analytics_production_logs`
WHERE event_type = 'LLM_RESPONSE';

-- 3. Tool Execution Views (`v_tool_starting`, `v_tool_completed`, `v_tool_error`)
CREATE OR REPLACE VIEW `adk_logs.v_tool_starting` AS
SELECT
  timestamp,
  session_id,
  invocation_id,
  user_id,
  agent,
  JSON_VALUE(content, '$.tool_name') AS tool_name,
  JSON_QUERY(content, '$.tool_args') AS tool_args
FROM `adk_logs.conversational_analytics_production_logs`
WHERE event_type = 'TOOL_STARTING';

CREATE OR REPLACE VIEW `adk_logs.v_tool_completed` AS
SELECT
  timestamp,
  session_id,
  invocation_id,
  user_id,
  agent,
  JSON_VALUE(content, '$.tool_name') AS tool_name,
  CAST(JSON_VALUE(latency_ms, '$.total_ms') AS FLOAT64) AS tool_latency_ms
FROM `adk_logs.conversational_analytics_production_logs`
WHERE event_type = 'TOOL_COMPLETED';

CREATE OR REPLACE VIEW `adk_logs.v_tool_error` AS
SELECT
  timestamp,
  session_id,
  invocation_id,
  user_id,
  agent,
  JSON_VALUE(content, '$.tool_name') AS tool_name,
  error_message
FROM `adk_logs.conversational_analytics_production_logs`
WHERE event_type = 'TOOL_ERROR' OR status = 'ERROR';

-- 4. Multi-Agent Delegation View (`v_agent_transfer`)
CREATE OR REPLACE VIEW `adk_logs.v_agent_transfer` AS
SELECT
  timestamp,
  session_id,
  invocation_id,
  user_id,
  agent AS source_agent,
  JSON_VALUE(content, '$.target_agent') AS target_agent
FROM `adk_logs.conversational_analytics_production_logs`
WHERE event_type = 'AGENT_TRANSFER';

-- 5. Cross-Project Tenant-Isolated Authorized View (TDD §8.3.5)
-- Grants a departmental team self-service SQL access to ONLY their own agent's telemetry
-- without exposing other departments' rows in the central `adk_logs` dataset.
CREATE OR REPLACE VIEW `team_telemetry_mart.v_my_department_agent_logs` AS
SELECT
  timestamp,
  event_type,
  agent,
  session_id,
  invocation_id,
  user_id,
  content,
  latency_ms,
  status,
  error_message
FROM `adk_logs.conversational_analytics_production_logs`
WHERE agent IN ('sales_analytics_agent', 'conversational_analytics_orchestrator', 'query_agent', 'visualization_agent');
