---
type: Reference
title: Feedback Capture
description: 5-star + comment feedback control - UI, turn correlation, and BigQuery storage.
tags: [conversational-analytics, feedback, bigquery]
timestamp: 2026-09-18T00:00:00Z
---

# User Feedback Capture (star rating + comment)

A lightweight feedback control on each agent response is the cheapest signal you have for improving `system_instruction` and golden queries over time (see `data-agent-context.md`) — treat it as a standard component, not an afterthought.

## UI

- **5-star rating**: five clickable stars under each `FINAL_RESPONSE`. Filling a star submits immediately — don't gate it behind a separate "submit" button, most users won't take a second step.
- **Optional comment field**: a text input that appears once a rating is given (or stays visible but collapsed), for free-text detail ("wrong region filter", "chart type didn't fit the data"). Submit on blur or on an explicit small "send" affordance next to it — don't require it.
- **Non-blocking**: feedback submission is fire-and-forget. Never block or error out the chat UI if the feedback call fails; log it client-side and move on.
- **One rating per response**: once submitted, replace the stars with a static "Thanks!" or the chosen rating (disabled) rather than allowing silent re-submission — simpler to reason about than upsert semantics on both ends.

See `templates/frontend_feedback.jsx` for a minimal implementation, wired into `templates/frontend_chat.jsx`.

## Correlating feedback with a turn

**Don't rely on the API's own `messageId`** to key feedback — in testing it was consistently returned as an empty string (`""`) on both `THOUGHT` and `FINAL_RESPONSE` messages. Instead, generate a client-side turn id the moment the user sends a message (`crypto.randomUUID()`), keep it attached to that turn's rendered messages in frontend state, and send it with the feedback payload. This is simpler anyway: it doesn't depend on an API field that may change behavior across versions.

Send at least: `session_id` (or `conversation` resource name if available), `turn_id`, the user's question text, the agent's final answer text, `rating` (1-5), and `comment` (nullable).

## Storing feedback

Write feedback to **BigQuery** — it makes joining feedback against golden-query coverage or usage analysis trivial later, and is the default this skill's templates use.

Create the table once (BigQuery doesn't auto-create tables on insert):

```sql
CREATE TABLE `PROJECT_ID.analytics.feedback` (
  session_id STRING,
  turn_id STRING,
  question STRING,
  answer STRING,
  rating INTEGER,
  comment STRING,
  created_at TIMESTAMP
);
```

Then stream rows in from the backend with `insert_rows_json` — see `templates/backend_sse_relay.py` for the full `POST /feedback` endpoint.

**Deduplicating append-only rows:** Because clicking a star submits immediately (`comment = NULL`) and adding an optional comment appends a second row for the same `turn_id`, deduplicate by `turn_id` when computing analytics (`AVG(rating)`, counts, etc.):

```sql
SELECT *
FROM `PROJECT_ID.analytics.feedback`
QUALIFY ROW_NUMBER() OVER (PARTITION BY turn_id ORDER BY created_at DESC) = 1;
```

**IAM:** grant the Cloud Run service account `roles/bigquery.dataEditor`, scoped to the dataset (not project-wide) — streaming inserts via `insert_rows_json` only need write access to the table, no `jobUser` role required. See the least-privilege note in `backend-deployment.md`.

**If the app's data source isn't BigQuery** (e.g. Looker-only):
- For **Option 2** backends (which must **not** add Firestore per [`AGENTS.md`](../../../AGENTS.md)), use a dedicated BigQuery feedback table (aligned with `conversation_logs` in `templates/option-2-ca-api-backend/app/bq_logger.py`) — including when using the Native Looker 4.0 CA API (`LOOKER_CA_ENGINE=looker_api`), since Looker `4.0.26.24`'s `PATCH /api/4.0/conversations/{conversation_id}/messages/{message_id}` overwrites the raw `WriteConversationMessage` payload (`type` + `message` JSON) rather than storing a dedicated star-rating field (see [Native Looker 4.0 CA API](../../../okf-bundles/conversational-analytics-gcp/option_2_ca_api/looker_native_ca_api.md)).
- For **Option 3 (`google-adk`)** backends that already provision Firestore, storing feedback in Firestore (`roles/datastore.user`) is a lower-setup schemaless alternative.
