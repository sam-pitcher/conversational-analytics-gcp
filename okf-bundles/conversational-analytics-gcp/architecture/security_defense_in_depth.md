---
type: Architecture
title: "Enterprise Security & Defense-in-Depth for Conversational Analytics"
description: Multi-layered security architecture covering IAM least privilege, per-user OAuth and RLS, Google Cloud Model Armor prompt/response screening, VPC Service Controls, CMEK, Secret Manager, and SQL AST guardrails.
tags: [architecture, security, iam, rls, model-armor, vpc-sc, cmek, secret-manager, guardrails]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-28T10:10:00Z }
verified: { by: human:architecture-board, at: 2026-10-28T10:10:00Z }
stale_after: 2027-04-28T00:00:00Z
sources:
  - id: ca-security
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/security-compliance
    title: Conversational Analytics API security and compliance
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-access
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/access-control
    title: Conversational Analytics API access control with IAM
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: ca-auth
    resource: https://docs.cloud.google.com/gemini/data-agents/conversational-analytics-api/authentication
    title: Authenticate user identity and connect to a data source
    author: google-cloud-docs/1.0
    last_modified: 2026-10-20T00:00:00Z
  - id: kc-remote-mcp
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/use-remote-mcp
    title: Use the Knowledge Catalog remote MCP server
    author: google-cloud-docs/1.0
    last_modified: 2026-10-22T00:00:00Z
---

# Six-Layer Defense-in-Depth Architecture

Production conversational analytics deployments must enforce security across six independent layers so that a prompt injection or misconfigured prompt can never bypass data governance:

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ Layer 1: Edge & Identity (Cloud Armor WAF + Google IAP + Per-User Rate Limit)│
├──────────────────────────────────────────────────────────────────────────────┤
│ Layer 2: Prompt & Response Safety (Google Cloud Model Armor + DLP Screening) │
├──────────────────────────────────────────────────────────────────────────────┤
│ Layer 3: Semantic & Catalog Governance (Knowledge Catalog `GOLD_CRITICAL`)   │
├──────────────────────────────────────────────────────────────────────────────┤
│ Layer 4: Deterministic Execution Guardrails (SQLGlot Read-Only + Dry-Run Cap)│
├──────────────────────────────────────────────────────────────────────────────┤
│ Layer 5: Data-Plane Row/Column Security (Per-User OAuth, BQ RLS/CLS, Looker) │
├──────────────────────────────────────────────────────────────────────────────┤
│ Layer 6: Network & Encryption Perimeter (VPC-SC, CMEK, Zero Data Retention)  │
└──────────────────────────────────────────────────────────────────────────────┘
```

# Layer 1: Edge Authentication, IAP & Rate Limiting

* **Identity-Aware Proxy (IAP) & JWT Verification:** Front Cloud Run services with Google Cloud Load Balancing + **Cloud Armor** and **Identity-Aware Proxy (IAP)**. Verify the `X-Goog-IAP-Jwt-Assertion` or OAuth 2.0 `Authorization: Bearer` header in FastAPI middleware before processing any request.
* **Sliding-Window Per-User Rate Limiting:** Enforce per-principal request quotas (e.g., 30 requests/minute per user) at the API gateway and FastAPI middleware layer to prevent denial-of-wallet or BigQuery slot exhaustion.
* **Secret Manager Integration:** Never store `LOOKER_CLIENT_SECRET` or database passwords in `.env` files or container images in production. Mount secrets directly from **Google Cloud Secret Manager** (`roles/secretmanager.secretAccessor`).[^ca-auth]

# Layer 2: Google Cloud Model Armor (Prompt Injection & DLP)

Use **Google Cloud Model Armor** (`modelarmor.googleapis.com`) to inspect both incoming user prompts and outgoing LLM/tool responses for prompt injection, jailbreaks, malicious URLs, and sensitive PII leakage:[^kc-remote-mcp]

1. **Application-Layer Screening (`sanitizeUserPrompt` / `sanitizeModelResponse`):**
   Call `POST https://modelarmor.googleapis.com/v1/projects/{project}/locations/{location}/templates/{template}:sanitizeUserPrompt` in your backend security middleware before forwarding user messages to `geminidataanalytics` or ADK.
2. **Remote MCP Server Floor Settings (`GOOGLE_MCP_SERVER`):**
   Enforce organization/project-wide Model Armor inspection on all Google Cloud Remote MCP servers (`dataplex.googleapis.com/mcp` and `datalineage.googleapis.com/mcp`):[^kc-remote-mcp]
   ```bash
   gcloud model-armor floorsettings update \
     --full-uri=projects/PROJECT_ID/locations/global/floorSetting \
     --add-integrated-services=GOOGLE_MCP_SERVER \
     --google-mcp-server-enforcement-type=INSPECT_AND_BLOCK \
     --enable-floor-setting-enforcement=true
   ```

# Layer 3: Knowledge Catalog Permission Boundaries & Trust Tiers

* **Source-System Permission Inheritance:** Knowledge Catalog never exposes table schemas, `LookupEntryLinks` relationships, or `lookupContext` metadata unless the caller holds view permissions on the underlying source asset (e.g., `bigquery.tables.get` or `roles/looker.schemaViewer`).
* **Certified Asset Enforcement (`OfficialDataProductSpec`):** Tag production marts with `product_tier: GOLD_CRITICAL` and `is_certified: true` in Knowledge Catalog, and instruct agents to reject uncertified sandbox tables (`BRONZE_ADHOC`) for executive reporting.

# Layer 4: Deterministic SQL & Tool Guardrails (Option 3)

Never rely solely on LLM system instructions to prevent destructive queries or runaway scans:
1. **Read-Only Tool Configuration:** Configure ADK `BigQueryToolset(bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED))` and MCP Toolbox read-only database roles.
2. **SQLGlot AST Verification:** Parse every candidate SQL query with `sqlglot` (`read="bigquery"`) and block any AST where the root node is not `exp.Select`, `exp.Union`, or `exp.With` (rejecting `DROP`, `DELETE`, `UPDATE`, `INSERT`, `MERGE`, `GRANT`, `CALL`, and multi-statement `;` injections).
3. **BigQuery Dry-Run Byte Cap (`maximum_bytes_billed`):** Execute a `QueryJobConfig(dry_run=True)` check before execution and reject queries exceeding your byte threshold (e.g., `10 GB`).

# Layer 5: Per-User Identity Propagation & Row-Level Security (RLS)

* **BigQuery Per-User OAuth Pass-Through:** Forward the end-user's Google OAuth token so BigQuery evaluates **Row-Level Security (`CREATE ROW ACCESS POLICY`)** and **Column-Level Security (Policy Tags / Data Masking)** against the human user's identity—not a shared backend service account.[^ca-auth][^ca-access]
* **Looker `access_filter` & User Attributes:** Use per-user Looker OAuth tokens or Signed SSO Embed (`user_attributes`) so Looker enforces `access_filter` and `sql_always_where` row restrictions per tenant.[^ca-auth]

# Layer 6: VPC Service Controls (VPC-SC), CMEK & Data Retention

* **VPC Service Controls Perimeter:** Include `geminidataanalytics.googleapis.com`, `dataplex.googleapis.com`, `bigquery.googleapis.com`, and `aiplatform.googleapis.com` inside your VPC Service Controls perimeter to prevent data exfiltration.[^ca-security]
* **Zero Training on Customer Data:** Google Cloud Conversational Analytics API and Vertex AI do not use customer prompts, schemas, or query results to train foundation models.[^ca-security]

See also:
* [Authentication, Identity Propagation & Row-Level Security](authentication_and_rls.md)
* [Deterministic Guardrails & OKF Attested Computations](/option_3_custom_agent/deterministic_guardrails_and_attestation.md)
* [IAM Roles & Permissions Matrix](/references/iam_roles_matrix.md)

[^ca-security]: Conversational Analytics API security and compliance
[^ca-access]: Conversational Analytics API access control with IAM
[^ca-auth]: Authenticate user identity and connect to a data source
[^kc-remote-mcp]: Use the Knowledge Catalog remote MCP server
