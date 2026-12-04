---
type: Concept
title: CA API Session State & Context Modes
description: Stateful ConversationReference vs. stateless DataAgentContext and InlineContext, plus retention and deletion policies.
tags: [memory, state-management, ca-api, stateful, stateless, conversations, retention]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:22:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:22:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-state-mgmt
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/state-management
    title: State management for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-sdk-guide
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-sdk
    title: Build a data agent using the Python SDK
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-retention
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/retention-deletion
    title: Data retention and deletion for Conversational Analytics API
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-a2a
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/orchestrate-agents-a2a
    title: Orchestrate data agents with A2A
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: looker-ca-best-practices
    resource: https://docs.cloud.google.com/looker/docs/best-practices/ca-apis-in-looker-api-best-practices
    title: Best practices for using the ConversationalAnalytics API endpoints in Looker's API
    author: google-cloud-docs/1.0
    last_modified: 2026-11-20T00:00:00Z
---

# The Three Mutually Exclusive `ChatRequest` Context Modes

The `DataChatServiceClient.chat` endpoint (`POST /v1/projects/*/locations/*:chat`) supports three mutually exclusive context parameters that dictate how conversation history and agent configuration are stored and retrieved:[^ca-state-mgmt]

| Mode | Statefulness | History Manager | Saved `DataAgent` Required? | `ChatRequest` Parameter | Required IAM Role |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Conversation Reference** | **Stateful** | Managed by Google Cloud | **Yes** | `conversation_reference` (`ConversationReference`) | `roles/geminidataanalytics.dataAgentUser`[^ca-state-mgmt] |
| **2. Data Agent Reference** | **Stateless** | Managed by your application (`messages[]`) | **Yes** | `data_agent_context` (`DataAgentContext`) | `roles/geminidataanalytics.dataAgentUser`[^ca-state-mgmt] |
| **3. Inline Context** | **Stateless** | Managed by your application (`messages[]`) | **No** | `inline_context` (`Context`) | `roles/geminidataanalytics.dataAgentStatelessUser`[^ca-state-mgmt] |

# Mode 1: Stateful Chat (`ConversationReference`)

Google Cloud recommends **Stateful Mode** for production multi-turn chat because the API persists the full internal reasoning trace, generated SQL, and schema resolution across turns while the client only sends the new `UserMessage` on each turn.[^ca-sdk-guide]

## Workflow
1. Create a persistent `Conversation` bound to one or more `DataAgent` resources (`POST /v1/projects/{project}/locations/{location}/conversations`).
2. Call `chat` passing `conversation_reference.conversation` and `conversation_reference.data_agent_context.data_agent`, with `messages` containing **only the current turn's `UserMessage`**.[^ca-sdk-guide]

```python
from google.cloud import geminidataanalytics

# Step 1: Create Conversation once per thread
conversation = geminidataanalytics.Conversation(
    name=f"projects/{project_id}/locations/{location}/conversations/{conversation_id}",
    agents=[f"projects/{project_id}/locations/{location}/dataAgents/{data_agent_id}"],
)
data_chat_client.create_conversation(
    request=geminidataanalytics.CreateConversationRequest(
        parent=f"projects/{project_id}/locations/{location}",
        conversation_id=conversation_id,
        conversation=conversation,
    )
)

# Step 2: Send only the new user message on each turn
conv_ref = geminidataanalytics.ConversationReference()
conv_ref.conversation = conversation.name
conv_ref.data_agent_context.data_agent = (
    f"projects/{project_id}/locations/{location}/dataAgents/{data_agent_id}"
)

request = geminidataanalytics.ChatRequest(
    parent=f"projects/{project_id}/locations/{location}",
    messages=[geminidataanalytics.Message(user_message={"text": user_question})],
    conversation_reference=conv_ref,
)
stream = data_chat_client.chat(request=request, timeout=300)
```

# Mode 2 & 3: Stateless Multi-Turn Chat (`DataAgentContext` & `InlineContext`)

Use **Stateless Mode** when:
* Regulatory or zero-data-retention policies prohibit storing conversation history in Google Cloud (or when using the `stateless/v1` extension over A2A).[^ca-a2a]
* You need to dynamically inject per-request `example_queries`, user-specific `system_instruction` rules, or filtered `table_references` via `inline_context` from [Custom Memory Stores](/memory/custom_memory_stores.md).

## Critical Implementation Rule for Stateless Multi-Turn
To maintain context in stateless mode, your backend **must append both the `UserMessage` AND every streamed `SystemMessage` response** (`text`, `schema`, `data`, `chart`) to the `conversation_messages` list and replay the full list on subsequent turns:[^ca-sdk-guide]

```python
# Client-managed history list (passed by the caller on each turn — no Firestore needed)
conversation_messages: list[geminidataanalytics.Message] = []

def stateless_turn(question: str):
    user_msg = geminidataanalytics.Message()
    user_msg.user_message.text = question
    conversation_messages.append(user_msg)

    request = geminidataanalytics.ChatRequest(
        parent=f"projects/{project_id}/locations/{location}",
        messages=conversation_messages,
        data_agent_context=geminidataanalytics.DataAgentContext(
            data_agent=f"projects/{project_id}/locations/{location}/dataAgents/{data_agent_id}"
        ),
    )
    for response in data_chat_client.chat(request=request, timeout=300):
        # IMPORTANT: Append every SystemMessage back into history for follow-up turns
        if response.system_message:
            conversation_messages.append(
                geminidataanalytics.Message(system_message=response.system_message)
            )
```

# Native Looker 4.0 Conversation Persistence (`/api/4.0/conversations`)

When running Option 2 with `LOOKER_CA_ENGINE=looker_api`, conversation threads are stored natively in Looker (`/api/4.0/conversations/{conversation_id}`), **without Firestore**, but follow an explicit two-step persistence contract:[^looker-ca-best-practices]

1. **Stream the Turn (`POST /api/4.0/conversational_analytics/chat`):** Pass `conversation_id`, `user_message`, and optional `thinking_mode` (`"FAST"` default or `"THINKING"`). **Looker's chat endpoint does not auto-persist the turn.**[^looker-ca-best-practices]
2. **Persist User + System Messages (`POST /api/4.0/conversations/{conversation_id}/messages`):** Immediately after the stream completes, send `WriteConversationMessages` (`{"messages": [{"type": "user", "message": {"userMessage": {"text": "..."}, "timestamp": "..."}}, {"type": "system", "message": {...}}, ...]}`) so subsequent turns retain full conversational history.[^looker-ca-best-practices]

In `templates/option-2-ca-api-backend`, this step is executed automatically at the end of every Looker native chat turn whenever `LOOKER_AUTO_PERSIST_MESSAGES=true` (the default). See [Native Looker 4.0 ConversationalAnalytics REST API](/option_2_ca_api/looker_native_ca_api.md).

# Conversation Privacy, Retention, and Deletion

* **User Isolation:** Calling `list_conversations` (or Looker `GET /api/4.0/conversations/search`) returns **only conversations created by the calling user**. Even if a user has `dataAgentOwner` on an agent, they cannot read other users' conversations unless granted the **Topic Admin** role (`roles/cloudaicompanion.topicAdmin`).[^ca-sdk-guide]
* **Listing Messages:** Calling `list_messages` (`GET /v1/projects/*/locations/*/conversations/*/messages`) requires `cloudaicompanion.topics.get` on the conversation.[^ca-sdk-guide]
* **Deleting Conversations:** Calling `delete_conversation` (`DELETE /v1/projects/*/locations/*/conversations/*`) requires `cloudaicompanion.topics.delete` (included in `roles/cloudaicompanion.topicAdmin`). On Looker 4.0, use `DELETE /api/4.0/conversations?id=<id1,id2>`.[^ca-sdk-guide]
* **Data Agent Soft Deletion:** Deleting a `DataAgent` places it into a **30-day soft-deletion period** during which its ID cannot be reused or recovered.[^ca-retention][^ca-sdk-guide]

[^ca-state-mgmt]: State management for data agents
[^ca-sdk-guide]: Build a data agent using the Python SDK
[^ca-retention]: Data retention and deletion for Conversational Analytics API
[^ca-a2a]: Orchestrate data agents with A2A
[^looker-ca-best-practices]: Best practices for using the ConversationalAnalytics API endpoints in Looker's API
