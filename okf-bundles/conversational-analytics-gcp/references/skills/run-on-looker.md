---
type: Playbook
title: Execute Attested Computation on Looker
description: Step-by-step instructions for executing Looker JSON query specifications via the Looker MCP Server (query_run_inline) or the Looker Python SDK.
generated:
  by: antigravity-agent/1.0
  at: "2026-10-27T15:20:00Z"
verified:
  by: human:architecture-board
  at: "2026-10-27T15:20:00Z"
sources:
  - id: ca-render-looker
    type: doc
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/render-looker-data
---

# Execute Attested Computation on Looker (`run-on-looker`)

Use this playbook whenever executing an `Attested Computation` with `runtime: Looker` (such as [Looker Conversational Analytics Query Telemetry](../../computations/looker_ca_query_telemetry.md)) [^ca-render-looker].

## Option A: Execute via Looker MCP Server

Pass the JSON block from the `# Computation` section directly to the Looker MCP `query` or `run_inline_query` tool:

```json
{
  "tool": "run_inline_query",
  "arguments": {
    "result_format": "json",
    "body": "<JSON_FROM_COMPUTATION_BLOCK>"
  }
}
```

## Option B: Execute via Looker Python SDK

```python
import json
import looker_sdk
from looker_sdk import models40

sdk = looker_sdk.init40()
query_spec = json.loads(COMPUTATION_JSON)

result = sdk.run_inline_query(
    result_format="json",
    body=models40.WriteQuery(**query_spec),
)
print(result)
```

## Related Concepts

- [Looker Conversational Analytics Query Telemetry](../../computations/looker_ca_query_telemetry.md)
- [MCP Toolbox for Databases & Looker MCP Integration](../../option_3_custom_agent/mcp_and_looker_integration.md)
