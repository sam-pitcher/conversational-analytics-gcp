---
type: Architecture
title: Authentication, Endpoints, and Row-Level Security
description: Configuring regional endpoints, Looker OAuth vs. API keys, BigQuery IAM, database credentials, CMEK, and VPC-SC.
tags: [architecture, authentication, iam, rls, looker, bigquery, cmek, vpc-sc, endpoints]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T16:20:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T16:20:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: ca-auth
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/authentication
    title: Authenticate user identity and connect to a data source
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-access-control
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/access-control
    title: Conversational Analytics API access control with IAM
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-locations
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/locations
    title: Conversational Analytics API locations
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-limitations
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/known-limitations
    title: Conversational Analytics API known limitations
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
---

# Two-Layer Security Model

Access control in Google Cloud Conversational Analytics operates across **two distinct layers**:[^ca-access-control]

1. **Agent Control Plane (Google Cloud IAM):** Controls who can create, update, share, or chat with a `DataAgent` resource (`roles/geminidataanalytics.*`). Granting access to an agent **never** grants access to underlying data, nor does it allow a user to view conversations created by other users (unless granted `cloudaicompanion.topicAdmin`).[^ca-access-control]
2. **Data Plane (Data Source Credentials & RLS):** The API queries the connected data source using the **caller's identity or supplied Looker credentials**, enforcing BigQuery Row/Column-Level Security, LookML `access_filter`/`access_grant`/`sql_always_where`, and database IAM roles.[^ca-auth][^ca-access-control]

For the complete list of IAM roles and permissions, see [IAM Roles Matrix](/references/iam_roles_matrix.md).

# Regional & Multi-Regional Endpoint Routing

The location in your request path (`projects/{project}/locations/{location}`) **must strictly match** the API endpoint hostname:[^ca-auth][^ca-locations]

| Location Type | Supported `location` Values | Endpoint Hostname Pattern | Data Residency Notes |
| :--- | :--- | :--- | :--- |
| **Global (Default)** | `global` | `geminidataanalytics.googleapis.com` | Does **not** restrict data-at-rest geography.[^ca-locations] |
| **Multi-Regional** | `us`, `eu` | `geminidataanalytics.{location}.rep.googleapis.com` | Restricts data at rest to US or EU member states.[^ca-locations] |
| **Regional** | `us-east4`, `northamerica-northeast1` (BQ only), `northamerica-northeast2` (BQ only) | `geminidataanalytics-{location}.googleapis.com` | Restricts data at rest to the specific single region.[^ca-locations] |

```python
def resolve_ca_endpoint(location: str) -> str:
    if not location or location == "global":
        return "geminidataanalytics.googleapis.com"
    if "-" in location:
        return f"geminidataanalytics-{location}.googleapis.com"
    return f"geminidataanalytics.{location}.rep.googleapis.com"
```

# Data Source Authentication & Row-Level Security (RLS)

## 1. Looker Data Sources
Connecting to Looker via the Conversational Analytics API requires the user/service account to hold a Looker role with `access_data` and `gemini_in_looker` permissions (plus `develop` when generating access tokens for `Get LookML Model Explore` and `Run Inline Query`).[^ca-auth]

| User Type / Scenario | Auth Method (`Credentials.oauth`) | Looker (Original) | Looker (Google Cloud Core Public IP) | Looker (Google Cloud Core Private IP Only) | RLS Enforcement (`access_filter`, `access_grant`, `sql_always_where`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Multi-Tenant / Embed Users** | **OAuth Access Token** (`credentials.oauth.token.access_token`) | `login_user` | `login_user` | `login_user` | **Yes** — enforces per-user LookML row and column security.[^ca-auth] |
| **Standard Individual Users** | **OAuth Access Token** (`credentials.oauth.token.access_token`) | `login_user` or OAuth client | OAuth client | OAuth client | **Yes** — enforces target user's LookML permissions.[^ca-auth] |
| **Shared Service Account** | **Looker API Key** (`credentials.oauth.secret.client_id` + `client_secret`) | Client ID & Secret | Client ID & Secret | **Not Supported** (Must use `access_token`)[^ca-auth] | **No** — all users share the service account's Looker access level.[^ca-auth] |

> **VPC-SC & CMEK Limitation for Looker Private IP:** For connections to Looker (Google Cloud core) instances configured with private IP, the Conversational Analytics API does not support instances using CMEK or VPC Service Controls.[^ca-limitations]

## 2. BigQuery Data Sources
* Queries execute under the Google Cloud OAuth2 identity of the principal calling `chat` (or the service account of the backend if using a shared service account).[^ca-auth][^ca-access-control]
* To enforce BigQuery **Row-Level Security (RLS)** and **Policy Tags (Column-Level Security)** per end user in [Option 2](/option_2_ca_api/ca_api_overview.md) or [Option 3](/option_3_custom_agent/custom_agent_architecture.md), pass the end user's OAuth2 access token when constructing `DataChatServiceClient` credentials, or use Workforce Identity Federation.

## 3. Operational Databases (AlloyDB, Spanner, Cloud SQL)
* Database data agents authenticate using the IAM credentials of the calling user.[^ca-auth][^ca-limitations]
* Required database IAM roles:[^ca-auth]
  * **AlloyDB for PostgreSQL:** `roles/alloydb.databaseUser`
  * **GoogleSQL for Spanner:** `roles/spanner.databaseReader`
  * **Cloud SQL (MySQL / PostgreSQL):** `roles/cloudsql.studioUser` and `roles/cloudsql.instanceUser` (with `--data-api-access=ALLOW_DATA_API` enabled on the instance)[^ca-auth]
* **Security Warning:** Specifying `table_ids` in a database reference only guides the agent on which tables to focus on; it is **not** a security boundary. If the authenticating database user has `SELECT` privileges on `table3`, the agent may still query `table3`.[^ca-limitations] Enforce table/row restrictions via native database grants and PostgreSQL RLS policies.

# Customer-Managed Encryption Keys (CMEK)

Both `DataAgent` and `Conversation` resources support CMEK encryption via the `kms_key` field (`projects/{kms_project}/locations/{location}/keyRings/{key_ring}/cryptoKeys/{key_name}`), and A2A requests support CMEK via the `kms/v1` extension.[^ca-auth]

[^ca-auth]: Authenticate user identity and connect to a data source
[^ca-access-control]: Conversational Analytics API access control with IAM
[^ca-locations]: Conversational Analytics API locations
[^ca-limitations]: Conversational Analytics API known limitations
