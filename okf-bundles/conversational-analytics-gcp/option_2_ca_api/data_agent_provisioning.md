---
type: Playbook
title: Data Agent Provisioning & Lifecycle Playbook
description: Creating, updating (FieldMask), sharing (getIamPolicy/setIamPolicy), and managing DataAgent resources synchronously and asynchronously.
tags: [option-2, ca-api, provisioning, data-agent, iam, lifecycle, playbook]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:26:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:26:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-sdk-guide
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/build-agent-sdk
    title: Build a data agent using the Python SDK
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-access-control
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/access-control
    title: Conversational Analytics API access control with IAM
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-retention
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/retention-deletion
    title: Data retention and deletion for Conversational Analytics API
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Step 1: Initialize Location-Aware Clients

Always match the client's `api_endpoint` to the target `location` (`global`, `us`, `eu`, `us-east4`):[^ca-sdk-guide]

```python
from google.api_core import client_options
from google.cloud import geminidataanalytics

def get_ca_clients(location: str = "global"):
    if not location or location == "global":
        endpoint = "geminidataanalytics.googleapis.com"
    elif "-" in location:
        endpoint = f"geminidataanalytics-{location}.googleapis.com"
    else:
        endpoint = f"geminidataanalytics.{location}.rep.googleapis.com"

    opts = client_options.ClientOptions(api_endpoint=endpoint)
    return (
        geminidataanalytics.DataAgentServiceClient(client_options=opts),
        geminidataanalytics.DataChatServiceClient(client_options=opts),
    )
```

# Step 2: Create a `DataAgent` Synchronously (`create_data_agent_sync`)

For CI/CD pipelines, Terraform scripts, or interactive provisioning, prefer `create_data_agent_sync` (`POST /v1/projects/*/locations/*/dataAgents:createSync`) so your script waits until indexing completes. The principal creating the agent requires `roles/geminidataanalytics.dataAgentCreator` and is automatically granted `roles/geminidataanalytics.dataAgentOwner` on the created agent.[^ca-sdk-guide][^ca-access-control]

```python
data_agent = geminidataanalytics.DataAgent(
    name=f"projects/{project_id}/locations/{location}/dataAgents/{agent_id}",
    description="Enterprise Sales & Revenue Analytics Agent",
)
data_agent.data_analytics_agent.published_context = published_context

# Optional CMEK encryption
if kms_key_name:
    data_agent.kms_key = kms_key_name

request = geminidataanalytics.CreateDataAgentRequest(
    parent=f"projects/{project_id}/locations/{location}",
    data_agent_id=agent_id,
    data_agent=data_agent,
)
created_agent = data_agent_client.create_data_agent_sync(request=request)
```

# Step 3: Update Context via `FieldMask` (`update_data_agent_sync`)

When updating an agent's `published_context` or `description` (requires `geminidataanalytics.dataAgents.update` via `dataAgentEditor` or `dataAgentOwner`), always supply an explicit `FieldMask`:[^ca-sdk-guide]

```python
from google.protobuf import field_mask_pb2

data_agent = geminidataanalytics.DataAgent(
    name=f"projects/{project_id}/locations/{location}/dataAgents/{agent_id}",
    description="Updated Sales Agent with Q4 Golden Queries",
)
data_agent.data_analytics_agent.published_context = updated_published_context

update_mask = field_mask_pb2.FieldMask(
    paths=["description", "data_analytics_agent.published_context"]
)
updated = data_agent_client.update_data_agent_sync(
    request=geminidataanalytics.UpdateDataAgentRequest(
        data_agent=data_agent,
        update_mask=update_mask,
    )
)
```

# Step 4: Share an Agent Using Read-Modify-Write IAM (`get_iam_policy` -> `set_iam_policy`)

> **Critical Warning:** Calling `set_iam_policy` **overwrites the entire IAM policy** on the `DataAgent` resource. Always call `get_iam_policy` first, append or modify bindings, and write the merged policy back.[^ca-sdk-guide][^ca-access-control]

```python
from google.iam.v1 import iam_policy_pb2, policy_pb2

resource_name = f"projects/{project_id}/locations/{location}/dataAgents/{agent_id}"

# 1. Read existing policy
policy = data_agent_client.get_iam_policy(
    request=iam_policy_pb2.GetIamPolicyRequest(resource=resource_name)
)

# 2. Append new binding without clobbering existing owners/editors
new_binding = policy_pb2.Binding(
    role="roles/geminidataanalytics.dataAgentUser",
    members=["user:analyst@example.com", "group:sales-team@example.com"],
)
policy.bindings.append(new_binding)

# 3. Write updated policy back
updated_policy = data_agent_client.set_iam_policy(
    request=iam_policy_pb2.SetIamPolicyRequest(
        resource=resource_name,
        policy=policy,
    )
)
```

# Step 5: Soft Deletion & 30-Day Retention

When `delete_data_agent_sync` (`DELETE /v1/projects/*/locations/*/dataAgents/*:deleteSync`) is called, the `DataAgent` enters a **30-day soft-deletion state** during which it cannot be recovered and its `data_agent_id` cannot be reused.[^ca-sdk-guide][^ca-retention] Use versioned agent IDs (e.g., `sales_agent_v1`, `sales_agent_v2`) in automated deployments.

[^ca-sdk-guide]: Build a data agent using the Python SDK
[^ca-access-control]: Conversational Analytics API access control with IAM
[^ca-retention]: Data retention and deletion for Conversational Analytics API
