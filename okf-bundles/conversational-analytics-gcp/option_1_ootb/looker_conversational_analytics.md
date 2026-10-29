---
type: Service
title: Looker Conversational Analytics & Iframe Embedding
description: Native Looker UI, Looker Studio Pro, Looker Iframe Embeds (Private & Signed SSO), and Looker API ConversationalAnalytics methods.
tags: [option-1, looker, ootb, iframe, embed-sdk, looker-api, conversational-analytics]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:25:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:25:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-integration-patterns
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/integration-patterns
    title: Integration patterns for data agents
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-auth
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/authentication
    title: Authenticate user identity and connect to a data source
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Overview: The Looker Track

When your primary semantic layer lives in **Looker (original)** or **Looker (Google Cloud core)**, Google Cloud offers three progressive ways to deliver Conversational Analytics—two of which stay entirely inside Looker's security and governance boundary without requiring separate Google Cloud IAM or backend agent management:[^ca-integration-patterns]

| Looker Pattern | Where Agents Live | Auth Boundary | UI Control | Cross-Platform Portability |
| :--- | :--- | :--- | :--- | :--- |
| **1a. Native Looker UI & Iframe Embed** | Inside Looker | Looker only (Private or Signed SSO) | Standard Looker Chat UI | Looker only (Instance must be Looker-hosted)[^ca-integration-patterns] |
| **1b. Looker API & SDKs (`ConversationalAnalytics`)** | Inside Looker | Looker only | Full custom frontend | Looker only (Not accessible to ADK/A2A/Gemini Enterprise)[^ca-integration-patterns] |
| **2. Conversational Analytics API (`geminidataanalytics`)** | Google Cloud `DataAgent` resource | Google Cloud IAM + Looker token/keys | Full custom frontend | Portable across Web, Google Chat, Gemini Enterprise, ADK, MCP, A2A[^ca-integration-patterns] |

# Pattern 1a: Embed with Iframes (Looker Embed SDK)

Iframe embedding delivers a production-ready chat experience outside the Looker console with **zero backend orchestration or API state management**.[^ca-integration-patterns]

## Embeddable Surfaces
Using preformatted Looker embed URLs or the **Looker Embed SDK** (which manages secure URL generation, iframe lifecycles, and JS postMessage event passing), you can embed:[^ca-integration-patterns]
* The **Agents** directory page
* The **Conversations** history page
* A **specific Conversation** thread

## Authentication Modes for Iframe Embeds
1. **Private Embedding:** Authenticates users with their existing Looker credentials inside the iframe. Automatically enforces Looker roles, content access, and row/column permissions (`access_filter`, `access_grant`, `sql_always_where`) with no token mapping required.[^ca-integration-patterns][^ca-auth]
2. **Signed Embedding (SSO):** Authenticates users silently through your host application using a signed SSO embed URL that specifies the Conversational Analytics content path, user attributes, and permissions dynamically.[^ca-integration-patterns]

> **Prerequisite:** Your Looker instance must be Looker-hosted, and users must hold a Looker role containing `access_data` and `gemini_in_looker` on the target models.[^ca-integration-patterns][^ca-auth]

# Pattern 1b: Build with the Looker API & SDKs

When teams need a custom-styled chat frontend inside an application that already uses the Looker API/SDK—and only query Looker data sources—they can call the **`ConversationalAnalytics` methods in the Looker API** directly:[^ca-integration-patterns]

* **Advantages:** Single authentication layer (Looker only; no Google Cloud IAM or `geminidataanalytics.googleapis.com` setup required), full control over chart/table rendering, and native LookML semantic governance.[^ca-integration-patterns]
* **When to Graduate to Option 2 ([CA API Overview](/option_2_ca_api/ca_api_overview.md)):** Agents created inside Looker Conversational Analytics are managed strictly by Looker and **cannot** be shared with Google Chat, Gemini Enterprise, ADK `DataAgentToolset`, or combined with BigQuery/operational databases in a multi-agent workflow.[^ca-integration-patterns]

[^ca-integration-patterns]: Integration patterns for data agents
[^ca-auth]: Authenticate user identity and connect to a data source
