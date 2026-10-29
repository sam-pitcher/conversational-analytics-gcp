---
type: Playbook
title: Streaming Responses, UI Views, and Vega-Lite Rendering
description: Parsing SystemMessage streams (THOUGHT, PROGRESS, DataQuery, DataResult, ChartResult), Main Answer vs. Full Details UI patterns, and Altair/Vega-Lite rendering.
tags: [option-2, ca-api, streaming, vega-lite, altair, looker-ui, grpc, playbook]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:26:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:26:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-render-viz
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/render-visualization
    title: Render an agent response as a visualization
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-render-looker
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/render-looker-data
    title: Render agent responses for Looker data sources
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-troubleshoot
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/troubleshoot-ca-errors
    title: Troubleshoot Conversational Analytics API errors
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Why You Should Always Use the gRPC Python SDK for Streaming

When calling the streaming `:chat` endpoint over standard HTTP/REST, if a fatal error (such as a permission denial or timeout) occurs mid-stream after HTTP 200 headers have already been flushed, the server places the actual error code inside **HTTP/2 trailing headers (trailers)**. Standard REST clients cannot parse HTTP/2 trailers and crash with a generic `Connection reset by peer` (503) or `Internal error encountered` (500).[^ca-troubleshoot]

**Rule:** Always use the official Google Cloud gRPC client library (`google-cloud-geminidataanalytics` `DataChatServiceClient.chat`) in your backend (`templates/option-2-ca-api-backend`)—it parses HTTP/2 trailers natively and surfaces the true root cause—and forward clean Server-Sent Events (SSE) to your browser frontend.[^ca-troubleshoot]

# Anatomy of the `SystemMessage` Stream

Each chunk in `data_chat_client.chat(request=request, timeout=300)` contains a `system_message` with one of four payload types (`text`, `schema`, `data`, `chart`).[^ca-render-viz][^ca-render-looker]

## Recommended Two-Mode UI Pattern: Main Answer View vs. Full Details View
Google Cloud recommends displaying a concise **Main Answer View** by default, with a **"Show reasoning" / "How was this calculated?" toggle** that expands into the **Full Details View**:[^ca-render-looker]

| `SystemMessage` Field & Subtype | Main Answer View (Default) | Full Details View ("Show Reasoning" Expanded) |
| :--- | :--- | :--- |
| **`text` (`TextType.THOUGHT`)** | **Hide body**; optionally display `parts[0]` (thought summary) as a transient loading status indicator.[^ca-render-looker] | **Render both:** `parts[0]` (thought summary heading) and `parts[1]` (full internal reasoning text).[^ca-render-looker] |
| **`text` (`TextType.PROGRESS`)** | **Hide** (or use `parts[0]` in transient spinner). Emitted for Looker sources.[^ca-render-looker] | **Render both:** `parts[0]` (progress summary) and `parts[1]` (full progress detail).[^ca-render-looker] |
| **`text` (`TextType.FINAL_RESPONSE`)** | **Render prominently** as the final natural language summary.[^ca-render-looker] | **Render prominently** at the end of the turn.[^ca-render-looker] |
| **`data.query` / `data.generated_sql` (`DataQuery`)** | **Render inside a collapsed toggle** (`"How was this calculated?"`) **only if** its corresponding `DataResult` is rendered. **Suppress** if `query.name` ends in `_sample_values` or if `DataResult.data` is empty.[^ca-render-looker] | **Render all**, including queries whose `name` ends in `_sample_values` (intermediate field value lookups) and queries that returned an empty `DataResult`.[^ca-render-looker] |
| **`data.result` (`DataResult`)** | **Render data table**, **except** when `name` ends in `_sample_values` or when `data` is empty.[^ca-render-looker] | **Render data tables**, including `_sample_values` tables behind a toggle. Never render an empty table (`data` empty).[^ca-render-looker] |
| **`chart.result` (`ChartResult`)** | **Render all charts** using Vega-Lite / Altair.[^ca-render-viz][^ca-render-looker] | **Render all charts** (plus `chart.query.instructions` in reasoning trace).[^ca-render-viz] |

# Converting Protobuf `vega_config` & Rendering Vega-Lite Charts

The API supports **Area, Bar, Geoshape, Heatmap, Line (Time series), Pie, and Scatter** charts via Vega-Lite JSON (`resp.system_message.chart.result.vega_config`), plus optional SVG images for Looker sources in `v1alpha`/`v1beta`.[^ca-render-viz]

Because `vega_config` is returned as a `proto.marshal.collections.maps.MapComposite` object, convert it recursively to a plain Python `dict` before passing it to your frontend or rendering it with `altair`:[^ca-render-viz]

```python
import altair as alt
import proto
from google.protobuf.json_format import MessageToDict

def proto_to_dict(val):
    if isinstance(val, proto.marshal.collections.maps.MapComposite):
        return {k: proto_to_dict(v) for k, v in val.items()}
    if isinstance(val, proto.marshal.collections.RepeatedComposite):
        return [proto_to_dict(el) for el in val]
    if isinstance(val, (int, float, str, bool, type(None))):
        return val
    return MessageToDict(val)

def extract_vega_spec(chart_msg) -> dict | None:
    if hasattr(chart_msg, "result") and hasattr(chart_msg.result, "vega_config"):
        return proto_to_dict(chart_msg.result.vega_config)
    return None
```

[^ca-render-viz]: Render an agent response as a visualization
[^ca-render-looker]: Render agent responses for Looker data sources
[^ca-troubleshoot]: Troubleshoot Conversational Analytics API errors
