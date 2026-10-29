---
type: Playbook
title: Custom Memory Stores (AlloyDB pgvector & Firestore)
description: Implementing dynamic few-shot example retrieval, user KPI preferences, and feedback loops in custom backends.
tags: [memory, alloydb, pgvector, firestore, few-shot, rag, feedback-loop, playbook]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:22:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:22:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: bq-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-bq
    title: Define data agent context for BigQuery data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: looker-authored-context
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/data-agent-authored-context-looker
    title: Define data agent context for Looker data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-state-mgmt
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/state-management
    title: State management for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# When to Build a Custom Memory Store (Option 3 vs. Option 2)

> **Architectural Boundary:** **Option 2 (`templates/option-2-ca-api-backend`) does NOT require Firestore or a custom vector database.** Option 2 uses 100% native CA API `ConversationReference` (`projects/*/locations/global/conversations/*` or Looker `/api/4.0/conversations/*`) for multi-turn memory and native `published_context` / `inline_context` for verified queries.
>
> Use the **Custom Memory Store (Firestore KNN Vector / AlloyDB `pgvector`)** patterns below only in **Option 3 (`templates/option-3-custom-agent-backend`)** or when an enterprise explicitly outgrows static `published_context` limits:

While `DataAgent.published_context` supports static `example_queries` and `looker_golden_queries` (recommended 30–50 pairs),[^bq-authored-context][^looker-authored-context] large Option 3 deployments often have:
1. **Hundreds or thousands of verified SQL/Looker queries** across many departments that would exceed prompt token limits if stuffed into a single `published_context`.
2. **Continuous user feedback loops (Thumbs Up / Verified by Analyst)** where newly approved query pairs must become immediately retrievable as few-shot examples.
3. **Cross-session semantic user preferences** (`GLOBAL` vs. `AGENT_SPECIFIC` scopes in Firestore `users/{user_id}/memories`).

# Reference Architecture: Dynamic Few-Shot & Episodic Memory

Combine **Firestore** (low-latency session history & user profile lookup) with **AlloyDB for PostgreSQL (`pgvector` / `google_ml_integration`)** (semantic retrieval of verified SQL/Looker queries and glossary terms):

```
User Question
     │
     ▼
1. Load User Profile & Session History (Firestore / VertexAiSessionService)
     │
     ▼
2. Embed Question (`text-embedding-005`) & Query AlloyDB `pgvector`
   ├── Top-K (e.g. K=5) Verified `ExampleQuery` / `LookerGoldenQuery`
   └── Top-K Relevant `Glossary` & `Table` definitions
     │
     ▼
3. Assemble Dynamic `inline_context` (Option 2) or ADK Prompt Context (Option 3)
     │
     ▼
4. Execute `DataChatServiceClient.chat` or ADK Sub-Agent
     │
     ▼
5. On User 👍 + Analyst Approval -> Upsert into AlloyDB Verified Query Bank
```

# Schema: AlloyDB Verified Query & Glossary Memory Bank

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE verified_query_memory (
    memory_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id TEXT NOT NULL,
    datasource_type TEXT NOT NULL CHECK (datasource_type IN ('bigquery', 'looker', 'database')),
    natural_language_question TEXT NOT NULL,
    verified_sql_or_looker_json TEXT NOT NULL,
    parameters_json JSONB DEFAULT '[]'::jsonb,
    verified_by TEXT NOT NULL,            -- e.g. 'human:analyst_id'
    usage_count INTEGER DEFAULT 0,
    last_verified_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    question_embedding vector(768) NOT NULL
);

CREATE INDEX idx_verified_query_embedding
ON verified_query_memory
USING hnsw (question_embedding vector_cosine_ops);
```

# Dynamic Context Injection into `InlineContext` (Option 2)

When using [Stateless InlineContext](/memory/ca_api_session_and_context.md) in `templates/option-2-ca-api-backend`, retrieve the top-K matching `ExampleQuery` records from AlloyDB and inject them directly into `inline_context.example_queries`:[^bq-authored-context]

```python
from google.cloud import geminidataanalytics

def build_dynamic_inline_context(
    base_tables: list[geminidataanalytics.BigQueryTableReference],
    retrieved_examples: list[dict],
    user_preferences: dict,
) -> geminidataanalytics.Context:
    ctx = geminidataanalytics.Context()
    ctx.datasource_references.bq.table_references = base_tables
    ctx.example_queries = [
        geminidataanalytics.ExampleQuery(
            natural_language_question=ex["natural_language_question"],
            sql_query=ex["verified_sql_or_looker_json"],
        )
        for ex in retrieved_examples
    ]
    ctx.system_instruction = (
        f"- system_instruction: You are an enterprise analytics agent.\n"
        f"- additional_descriptions:\n"
        f"  - text: User preferred currency is {user_preferences.get('currency', 'USD')}.\n"
        f"  - text: User default region filter is {user_preferences.get('region', 'GLOBAL')}.\n"
    )
    return ctx
```

# Promotion Governance (Preventing Memory Poisoning)

Never auto-promote an unverified agent-generated query into `verified_query_memory` based solely on a single end-user thumbs-up:
1. **Stage in `candidate_queries`** when a user gives positive feedback (`👍`).
2. **Validate deterministically** against [Deterministic Guardrails and Attestation](/option_3_custom_agent/deterministic_guardrails_and_attestation.md) or require sign-off by a data steward (`human:<id>`).
3. **Promote to `verified_query_memory`** (or update the `DataAgent.published_context` via `update_data_agent_sync`) so all future sessions benefit from the verified pattern.

[^bq-authored-context]: Define data agent context for BigQuery data sources
[^looker-authored-context]: Define data agent context for Looker data sources
[^ca-state-mgmt]: State management for data agents
