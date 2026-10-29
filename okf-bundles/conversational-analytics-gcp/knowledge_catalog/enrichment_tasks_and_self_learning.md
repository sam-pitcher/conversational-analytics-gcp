---
type: Guide
title: "Autonomous Enrichment Tasks, Evaluation Sets & Self-Learning"
description: Automating metadata curation with Knowledge Studio Enrichment Tasks, external Knowledge Signals, JSONL evaluation guardrails, self-learning from trace logs, and custom ADK enrichment agents.
tags: [knowledge-catalog, knowledge-studio, enrichment-tasks, self-learning, evaluation-sets, adk]
status: stable
generated: { by: antigravity/gemini-2.5-pro, at: 2026-10-27T19:35:00Z }
verified: { by: human:architecture-board, at: 2026-10-27T19:35:00Z }
stale_after: 2027-04-27T00:00:00Z
sources:
  - id: kc-about-enrichment
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/about-enrichment-tasks
    title: About enrichment tasks in Knowledge Studio
    author: google-cloud-docs/1.0
    last_modified: 2026-10-22T00:00:00Z
  - id: kc-create-enrichment
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/create-enrichment-tasks
    title: Create enrichment tasks in Knowledge Studio
    author: google-cloud-docs/1.0
    last_modified: 2026-10-22T00:00:00Z
  - id: kc-build-agent-enrich
    resource: https://docs.cloud.google.com/knowledge-catalog/docs/build-agent-to-enrich-metadata
    title: Build an agent to enrich your metadata
    author: google-cloud-docs/1.0
    last_modified: 2026-10-23T00:00:00Z
---

# Knowledge Studio Enrichment Architecture

**Enrichment Tasks** in Knowledge Studio use autonomous Gemini agents to scan your data assets, query history, external documentation, and historical agent chat logs—proposing or auto-publishing rich business metadata directly into a target [Context Set](knowledge_studio_and_context_sets.md).[^kc-about-enrichment][^kc-create-enrichment]

## Core Hierarchy: Tasks, Jobs, and Runs

1. **Enrichment Task (`dataplex.agentTasks`):** The persistent blueprint defining the natural-language **Goal**, target **Context Set**, **Resources to Enrich** (BigQuery datasets/tables or Lakehouse assets), **Knowledge Signals**, **Evaluation Sets**, and **Execution Service Account**.[^kc-about-enrichment][^kc-create-enrichment]
2. **Enrichment Job:** A scheduled or on-demand execution instance of the Enrichment Task.[^kc-about-enrichment]
3. **Enrichment Run:** A single pass within a job that generates metadata change proposals, scores them against `.jsonl` evaluation benchmarks, and either stages them for human steward review or auto-publishes them if they exceed your confidence threshold.[^kc-about-enrichment][^kc-create-enrichment]

# Connecting External Knowledge Signals & Self-Learning

An Enrichment Task synthesizes context from two complementary input streams:[^kc-about-enrichment][^kc-create-enrichment]

## 1. Read-Only Knowledge Signals (Unstructured & Structured Docs)
* **Cloud Storage Buckets:** Whole buckets containing Markdown SOPs, PDFs, dbt/SQL scripts, or data dictionaries.[^kc-create-enrichment]
* **Knowledge Catalog Business Glossaries:** Existing curated glossary hierarchies located in the same region as the Context Set.[^kc-create-enrichment]
* **Third-Party Enterprise Platforms:**
  * **Google Workspace (Google Drive / Docs):** Accessed directly via the Execution Service Account's IAM permissions.[^kc-create-enrichment]
  * **GitHub Repositories, Atlassian Confluence & Microsoft SharePoint:** Connected via Knowledge Catalog Auth Providers (`projects/{project}/locations/{location}/authProviders/{provider}`) with wildcard URI patterns (e.g., `https://github.com/my-org/*`).[^kc-create-enrichment]

## 2. Agent Self-Learning from Trace Logs
Enrichment tasks can continuously learn from real user-agent interactions to close metadata gaps (such as user corrections, failed SQL generations, or thumbs-down feedback):[^kc-about-enrichment][^kc-create-enrichment]
* **Cloud Logging Scoped Log Views:** Reads Gemini Enterprise / Conversational Analytics interaction traces (`roles/logging.viewer`).[^kc-about-enrichment][^kc-create-enrichment]
* **BigQuery Agent Analytics Tables:** Reads structured conversational telemetry tables in BigQuery (`roles/bigquery.dataViewer`).[^kc-about-enrichment][^kc-create-enrichment]

# Regression Guardrails: Evaluation & Curation Sets (`.jsonl`)

Before proposed metadata changes are merged into a production Context Set, Knowledge Studio can benchmark them:[^kc-about-enrichment][^kc-create-enrichment]
* **Evaluation Set (`gs://.../eval.jsonl`):** A ground-truth benchmark of natural-language questions paired with verified Golden SQL. If a proposed metadata edit causes accuracy on the Evaluation Set to drop, Knowledge Studio flags or blocks the change.[^kc-about-enrichment][^kc-create-enrichment]
* **Curation Set (`gs://.../curation.jsonl`):** Seed questions that guide the enrichment agent on which tables, joins, and metrics matter most to business users.[^kc-create-enrichment]
* **Auto-Publish Governance:** When **Enable auto-publish** is checked (requires `roles/dataplex.workflowApprover` / `dataplex.changeRequests.use`), proposals scoring above your confidence threshold are published automatically; lower-scoring proposals remain queued as draft change requests for human review.[^kc-create-enrichment]

# IAM Matrix for Knowledge Studio Enrichment Tasks

Enrichment tasks involve three distinct principals:[^kc-create-enrichment]

| Principal | Target Resource | Required IAM Roles | Purpose |
| :--- | :--- | :--- | :--- |
| **End User (Steward)** | Project | `roles/dataplex.dataScanEditor` (`dataplex.agentTasks.*`) | Create, update, run, and cancel enrichment tasks.[^kc-create-enrichment] |
| **End User (Steward)** | Execution Service Account | `roles/iam.serviceAccountUser` (`iam.serviceAccounts.actAs`) | Attach the Execution Service Account to the enrichment task.[^kc-create-enrichment] |
| **Execution Service Account** | Project & Target Tables | `roles/serviceusage.serviceUsageConsumer`<br>`roles/bigquery.dataViewer`<br>`roles/dataplex.catalogEditor`<br>`roles/dataplex.catalogViewer`<br>`roles/dataplex.workflowApprover` *(if auto-publish)*<br>`roles/logging.viewer` *(if trace self-learning)* | Profile BigQuery tables, read Knowledge Signals/traces, and write/approve Context Set entries.[^kc-create-enrichment] |
| **Knowledge Catalog Service Agent**<br>(`service-PROJECT_NUMBER@gcp-sa-dataplex.iam.gserviceaccount.com`) | Execution Service Account & Project | `roles/iam.serviceAccountTokenCreator` *(on Execution SA)*<br>`roles/bigquery.resourceViewer` *(on Project)* | Impersonate the Execution Service Account during background runs and read BigQuery job history/profiles.[^kc-create-enrichment] |

# Building a Custom ADK Enrichment Agent (`UpdateEntryRequest`)

In addition to managed Knowledge Studio tasks, you can build a custom Google ADK enrichment agent (based on `github.com/GoogleCloudPlatform/knowledge-catalog/tree/main/samples/enrichment`) that reads internal wikis via MCP and publishes Markdown documentation to the `dataplex-types.global.overview` aspect of BigQuery tables:[^kc-build-agent-enrich]

```python
import google.cloud.dataplex_v1 as dataplex
import google.protobuf.field_mask_pb2 as field_mask_pb2
import google.protobuf.json_format as jsonpb

OVERVIEW_ASPECT_TYPE = "projects/dataplex-types/locations/global/aspectTypes/overview"
OVERVIEW_ASPECT_KEY = "dataplex-types.global.overview"

def publish_table_overview_markdown(
    project_id: str,
    location: str,
    dataset_id: str,
    table_id: str,
    markdown_content: str,
) -> None:
    """Publishes AI-generated Markdown documentation to a BigQuery table's Overview aspect."""
    catalog = dataplex.CatalogServiceClient()
    entry_name = (
        f"projects/{project_id}/locations/{location}/entryGroups/@bigquery/entries/"
        f"bigquery.googleapis.com/projects/{project_id}/datasets/{dataset_id}/tables/{table_id}"
    )
    entry_data = {
        "name": entry_name,
        "aspects": {
            OVERVIEW_ASPECT_KEY: {
                "aspectType": OVERVIEW_ASPECT_TYPE,
                "data": {
                    "content": markdown_content,
                    "contentType": "MARKDOWN",
                },
            }
        },
    }
    entry = dataplex.Entry()
    jsonpb.ParseDict(entry_data, entry._pb)
    catalog.update_entry(
        request=dataplex.UpdateEntryRequest(
            entry=entry,
            update_mask=field_mask_pb2.FieldMask(paths=["aspects"]),
            aspect_keys=[OVERVIEW_ASPECT_KEY],
        )
    )
```

See also:
* [Knowledge Studio, Context Graph & Context Sets](knowledge_studio_and_context_sets.md)
* [LookupContext API, Discovery Agent & Looker Core Metadata Sync](lookup_context_and_discovery_agent.md)

[^kc-about-enrichment]: About enrichment tasks in Knowledge Studio
[^kc-create-enrichment]: Create enrichment tasks in Knowledge Studio
[^kc-build-agent-enrich]: Build an agent to enrich your metadata
