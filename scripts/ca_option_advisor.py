#!/usr/bin/env python3
"""Enterprise Conversational Analytics Option Advisor & Setup Generator.

Evaluates 8 enterprise qualification dimensions to recommend the optimal
Google Cloud Conversational Analytics implementation option:
  - Option 1: Out-of-the-Box (OOTB) in Looker & BigQuery Studio
  - Option 2: Direct Conversational Analytics API (`CA API`) Backend
  - Option 3: Custom Multi-Agent Platform (`google-adk` + Dual-MCP)

Usage:
  # Interactive wizard:
  python3 scripts/ca_option_advisor.py

  # Non-interactive CLI with markdown runbook output:
  python3 scripts/ca_option_advisor.py \
    --surface custom_portal \
    --sources ca_api_sources \
    --multi-agent false \
    --memory native_thread \
    --sql-guardrails managed \
    --charts native_or_vega \
    --project-id my-enterprise-gcp-proj \
    --output SETUP_RUNBOOK.md
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional


@dataclass
class EnterpriseRequirements:
    """8-Dimension Enterprise Qualification Inputs."""

    surface: str = "native_console"
    # Options:
    #   native_console: Looker UI, BigQuery Studio, Gemini Enterprise, or Looker Iframe Embed
    #   custom_portal: Custom Web App, Looker Extension, Customer Portal, Slack / Teams Bot
    #   multi_agent_copilot: Enterprise Multi-Agent Copilot, IDE/MCP Client, Cross-Domain Workflow

    sources: str = "single_source"
    # Options:
    #   single_source: Looker Explores OR BigQuery tables within native console
    #   ca_api_sources: Looker (<=5 Explores), BigQuery, AlloyDB, Spanner, or Cloud SQL
    #   cross_platform: Looker + BigQuery + Knowledge Catalog MCP + External REST APIs / Unstructured RAG

    multi_agent: bool = False
    # True if specialist sub-agent delegation (Looker + BQ + Visualization + MCP) is required

    memory: str = "native_thread"
    # Options:
    #   native_thread: Console thread history or CA API native ConversationReference
    #   semantic_vector: Cross-session user preferences via Firestore 768-dim KNN Vector Memory or Vertex Memory Bank

    sql_guardrails: str = "managed"
    # Options:
    #   managed: Standard BigQuery quotas, Looker always_filter, or parameterized secure views
    #   deterministic_ast: Pre-execution sqlglot read-only AST check, 10GB dry-run byte cap, 45s timeout & Attested SQL

    charts: str = "native_or_vega"
    # Options:
    #   native_or_vega: Native Looker/BQ charts or CA API Vega-Lite v5 specs
    #   apache_echarts: Custom interactive Apache ECharts + Vega-Lite + Looker embed URLs

    auth_mode: str = "user_oauth"
    # Options:
    #   user_oauth: Per-user OAuth 2.0 RLS/CLS passthrough (Looker session / X-User-Token / ContextVar)
    #   service_account: Shared backend Service Account execution

    ops_appetite: str = "zero_code"
    # Options:
    #   zero_code: Zero custom backend code (LookML, BigQuery metadata & Knowledge Catalog Context Set curation only)
    #   stateless_proxy: Thin stateless FastAPI proxy on Cloud Run (no google-adk, no Firestore)
    #   full_agentops: Full 3-Project AgentOps platform on Cloud Run Multi-Container or Vertex AI Agent Engine


@dataclass
class OptionRecommendation:
    """Structured recommendation and setup plan."""

    option_id: int
    option_name: str
    tdd_track: str
    official_pattern: str
    template_dir: str
    tdd_path: str
    okf_guide_path: str
    summary_rationale: list[str]
    architectural_guardrails: list[str]
    setup_commands: list[str]


def evaluate_option(
    req: EnterpriseRequirements,
    project_id: str = "your-gcp-project-id",
    region: str = "us-central1",
) -> OptionRecommendation:
    """Deterministically evaluate the 8 enterprise dimensions and return an OptionRecommendation."""
    option_3_triggers: list[str] = []
    if req.surface == "multi_agent_copilot":
        option_3_triggers.append(
            "Surface requires multi-agent enterprise copilot or direct MCP client orchestration."
        )
    if req.sources == "cross_platform":
        option_3_triggers.append(
            "Data sources span multiple systems in a single turn (Looker MCP + Knowledge Catalog MCP + BigQuery + external APIs/RAG)."
        )
    if req.multi_agent:
        option_3_triggers.append(
            "Workflow requires hierarchical specialist sub-agent delegation (`root_agent`, `looker_agent`, `query_agent`, `visualization_agent`)."
        )
    if req.memory == "semantic_vector":
        option_3_triggers.append(
            "Memory requires cross-session semantic user preferences via Two-Tier Firestore 768-dim KNN Vector Memory (`GLOBAL` vs `AGENT_SPECIFIC`) or Vertex AI Memory Bank."
        )
    if req.sql_guardrails == "deterministic_ast":
        option_3_triggers.append(
            "Governance requires 3-layer deterministic pre-execution SQL guardrails (`sqlglot` AST check, 10 GB dry-run byte cap, `_is_permitted` dataset silo, and OKF Attested Computations)."
        )
    if req.charts == "apache_echarts":
        option_3_triggers.append(
            "Frontend requires custom interactive Apache ECharts specifications alongside Vega-Lite and Looker drill-through URLs."
        )
    if req.ops_appetite == "full_agentops":
        option_3_triggers.append(
            "Team requires the 3-Project GCP separation of duties (`bq_data_project_id`, `bq_execution_project_id`, `project_id`) and 4-Pillar AgentOps telemetry."
        )

    if option_3_triggers:
        return OptionRecommendation(
            option_id=3,
            option_name="Option 3: Custom Conversational Analytics Platform (`google-adk` + Dual-MCP)",
            tdd_track="Track C — 10-Chapter Custom ADK Multi-Agent Platform TDD",
            official_pattern="Patterns 5–11 (ADK Multi-Agent + Looker MCP + Knowledge Catalog MCP + A2A)",
            template_dir="templates/option-3-custom-agent-backend",
            tdd_path="templates/option-3-custom-agent-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md",
            okf_guide_path="okf-bundles/conversational-analytics-gcp/option_3_custom_agent/index.md",
            summary_rationale=option_3_triggers,
            architectural_guardrails=[
                "Enforce 3-Project GCP separation of duties (`bq_data_project_id`, `bq_execution_project_id`, `project_id`).",
                "Use request-isolated `ContextVar`s (`current_user_id`, `bq_user_token`, `looker_user_token`) so concurrent requests never leak OAuth credentials.",
                "Apply the 3-tier Looker MCP `tool_filter` (`LOOKER_ANALYTICS_MCP_TOOLS`) to block LookML project/branch deletion tools in production.",
                "Enforce `_is_permitted` Zero-Trust Dataset Silo validation, Knowledge Catalog Context Sets (`type='context-set'`), and Two-Tier Business Glossary `[SQL MAPPING RULE]` blocks before running BigQuery SQL.",
            ],
            setup_commands=[
                "# 1. Audit semantic layer readiness & preview Knowledge Catalog glossaries/context sets:",
                "python3 templates/option-1-ootb-setup/scripts/audit_semantic_readiness.py --sample",
                "python3 templates/option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py --config templates/option-1-ootb-setup/config/knowledge_catalog_seed.yaml --dry-run",
                "",
                "# 2. Configure 3-Project IDs, target datasets, and Dual-MCP endpoints:",
                "cp templates/option-3-custom-agent-backend/.env.example templates/option-3-custom-agent-backend/.env",
                "# Edit templates/option-3-custom-agent-backend/config/agent_config.yaml",
                "",
                "# 3. Provision 3-Project IAM, Firestore 768-dim KNN Vector Index, BigQuery `adk_logs` & Cloud Run via Terraform:",
                "make -C templates/option-3-custom-agent-backend tf-init",
                f"make -C templates/option-3-custom-agent-backend tf-apply PROJECT_ID={project_id} REGION={region}",
                "",
                "# 4. Deploy Custom ADK Multi-Agent Backend (Cloud Run Multi-Container OR Vertex AI Agent Engine):",
                f"make -C templates/option-3-custom-agent-backend deploy-cloudrun PROJECT_ID={project_id}",
                "# Or: make -C templates/option-3-custom-agent-backend deploy-agent-engine",
                "",
                "# 5. Build & connect the Unified React Web / Looker Extension Frontend:",
                "cd templates/frontend-web-and-looker-extension && npm install && npm run build:web",
            ],
        )

    option_2_triggers: list[str] = []
    if req.surface == "custom_portal":
        option_2_triggers.append(
            "Surface is a custom web portal, Looker Extension, customer portal, or Slack/Teams bot requiring REST/SSE integration."
        )
    if req.sources == "ca_api_sources":
        option_2_triggers.append(
            "Data sources use managed CA API connectors (Looker Explores, BigQuery, AlloyDB, Spanner, or Cloud SQL `queryData`)."
        )
    if req.ops_appetite == "stateless_proxy":
        option_2_triggers.append(
            "Team prefers a lightweight, stateless FastAPI backend delegating reasoning and state to Google Cloud CA API or Looker 4.0 CA API."
        )

    if option_2_triggers:
        return OptionRecommendation(
            option_id=2,
            option_name="Option 2: Direct Conversational Analytics API (`CA API`) Backend",
            tdd_track="Track B — 8-Chapter Stateless CA API Proxy TDD",
            official_pattern="Patterns 2–4 (Google Cloud `geminidataanalytics` API & Native Looker 4.0 `ConversationalAnalytics` API)",
            template_dir="templates/option-2-ca-api-backend",
            tdd_path="templates/option-2-ca-api-backend/docs/TECHNICAL_DESIGN_DOCUMENT.md",
            okf_guide_path="okf-bundles/conversational-analytics-gcp/option_2_ca_api/index.md",
            summary_rationale=option_2_triggers,
            architectural_guardrails=[
                "DO NOT add `google-adk` or `google-cloud-firestore` to Option 2 — the managed CA API (`geminidataanalytics` or Looker 4.0) is already the agent engine.",
                "Use 100% native CA API `ConversationReference` (`projects/*/locations/global/conversations/*`) or Looker 4.0 `/api/4.0/conversations/*` (with automatic post-turn `POST /api/4.0/conversations/{id}/messages` persistence when `LOOKER_CA_ENGINE=looker_api`) for stateful multi-turn memory (zero Firestore needed).",
                "DO NOT make Knowledge Catalog API (`lookupContext`) or MCP calls from the Option 2 backend — the managed `chat` / `queryData` endpoint automatically resolves Knowledge Catalog metadata, Data Insights, Business Glossaries, and Context Sets in the background.",
                "Forward the end-user's OAuth 2.0 token (`Authorization: Bearer` / `X-Looker-Token`) on every call so BigQuery RLS/CLS and Looker `access_filter` rules are enforced.",
            ],
            setup_commands=[
                "# 1. Audit semantic layer readiness & bootstrap Knowledge Catalog glossaries/context sets:",
                "python3 templates/option-1-ootb-setup/scripts/audit_semantic_readiness.py --sample",
                "python3 templates/option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py --config templates/option-1-ootb-setup/config/knowledge_catalog_seed.yaml --dry-run",
                "",
                "# 2. Configure Option 2 environment variables (pick your engine in .env):",
                "cp templates/option-2-ca-api-backend/.env.example templates/option-2-ca-api-backend/.env",
                "#   - Native Looker 4.0 API (UI-visible Agents, Dashboard Agents, LookML export):",
                "#       CA_DATASOURCE_TYPE=looker, LOOKER_CA_ENGINE=looker_api, LOOKER_INSTANCE_URI=..., LOOKER_AUTO_PERSIST_MESSAGES=true",
                "#   - Google Cloud CA API (BigQuery, Looker Explores, or AlloyDB/Spanner/Cloud SQL):",
                "#       GCP_PROJECT_ID=..., CA_DATASOURCE_TYPE=bigquery|looker, LOOKER_CA_ENGINE=gcp_ca_api",
                "",
                "# 2b. Run locally & test (Swagger UI at http://127.0.0.1:8080/docs):",
                "make -C templates/option-2-ca-api-backend install && make -C templates/option-2-ca-api-backend dev",
                "",
                "# 3. Provision Cloud Run, Least-Privilege Service Account, Secret Manager & BigQuery `conversation_logs` via Terraform:",
                "make -C templates/option-2-ca-api-backend tf-init",
                f"make -C templates/option-2-ca-api-backend tf-apply PROJECT_ID={project_id} REGION={region}",
                "",
                "# 4. Deploy Stateless FastAPI CA API Backend to Cloud Run:",
                f"make -C templates/option-2-ca-api-backend deploy-cloudrun PROJECT_ID={project_id}",
                "",
                "# 5. Build & connect the Unified React Web / Looker Extension Frontend:",
                "cd templates/frontend-web-and-looker-extension && npm install && npm run build:web",
            ],
        )

    return OptionRecommendation(
        option_id=1,
        option_name="Option 1: Out-of-the-Box (OOTB) Conversational Analytics",
        tdd_track="Track A — 7-Chapter Semantic Readiness & OOTB Governance TDD",
        official_pattern="Pattern 1 (Native Looker Conversational Analytics UI, BigQuery Studio UI & Looker Iframe Embed)",
        template_dir="templates/option-1-ootb-setup",
        tdd_path="templates/option-1-ootb-setup/docs/TECHNICAL_DESIGN_DOCUMENT.md",
        okf_guide_path="okf-bundles/conversational-analytics-gcp/option_1_ootb/index.md",
        summary_rationale=[
            "Users interact directly inside Looker (Google Cloud Core), BigQuery Studio, Gemini Enterprise, or a Looker Iframe Embed.",
            "No custom backend API server, multi-agent tool routing, or custom vector database is required.",
            "Fastest time-to-value: 100% of engineering effort focuses on LookML curation, BigQuery metadata, Knowledge Catalog Context Sets (`type='context-set'`), and Golden Verified Queries.",
        ],
        architectural_guardrails=[
            "Zero custom backend code required — do not deploy unnecessary Cloud Run proxies or custom agent loops.",
            "Scope Looker Explores to <= 5 curated Spoke Explores per agent with explicit `description`, `tags`/`synonyms`, `always_filter` partition pruning, and `aggregate_table` rollups.",
            "Enable Looker Core live metadata sync (`--catalog-integration-enabled`), BigQuery Data Insights, Two-Tier Business Glossaries, and regional Knowledge Studio Context Sets (`concepts_*`, `documents_*`, `query-templates_*`, `semantic-models_*`).",
            "Rely on native Looker session (`access_grant`, `access_filter`) and BigQuery OAuth (`SESSION_USER()`) for row-level and column-level security.",
        ],
        setup_commands=[
            "# 1. Run the LookML & BigQuery Semantic Readiness Auditor (0-100 rubric):",
            "python3 templates/option-1-ootb-setup/scripts/audit_semantic_readiness.py --sample",
            "",
            "# 2. Validate & seed Two-Tier Business Glossaries and Knowledge Studio Context Sets (`type='context-set'`):",
            "python3 templates/option-1-ootb-setup/scripts/bootstrap_knowledge_catalog.py --config templates/option-1-ootb-setup/config/knowledge_catalog_seed.yaml --dry-run",
            "",
            "# 3. Provision GCP APIs, Least-Privilege OOTB IAM Roles & FinOps Audit Views via Terraform:",
            "make -C templates/option-1-ootb-setup tf-init",
            f"make -C templates/option-1-ootb-setup tf-apply PROJECT_ID={project_id} REGION={region}",
            "",
            "# 4. Apply Knowledge Catalog Glossaries & Context Sets to Dataplex:",
            f"make -C templates/option-1-ootb-setup bootstrap-catalog-apply PROJECT_ID={project_id} LOCATION={region}",
            "",
            "# 5. Author your OOTB Agent & Golden Verified Queries using `templates/option-1-ootb-setup/config/agent_definition.yaml`.",
        ],
    )


def format_markdown_report(
    req: EnterpriseRequirements,
    rec: OptionRecommendation,
) -> str:
    """Render a complete Markdown architecture decision record and setup runbook."""
    rationale_bullets = "\n".join(f"- {r}" for r in rec.summary_rationale)
    guardrail_bullets = "\n".join(f"- {g}" for g in rec.architectural_guardrails)
    commands_block = "\n".join(rec.setup_commands)

    return f"""# Enterprise Conversational Analytics — Option Recommendation & Setup Runbook

## Recommended Architecture: **{rec.option_name}**

- **TDD Blueprint Track:** `{rec.tdd_track}`
- **Official Google Cloud Pattern:** `{rec.official_pattern}`
- **Production Template Directory:** [`{rec.template_dir}`]({rec.template_dir})
- **Reference Technical Design Document (TDD):** [`{rec.tdd_path}`]({rec.tdd_path})
- **OKF v0.2 Knowledge Guide:** [`{rec.okf_guide_path}`]({rec.okf_guide_path})

---

## 1. Why This Option Was Selected

{rationale_bullets}

### Input Qualification Profile
| Dimension | Selected Value |
| :--- | :--- |
| **1. Primary User Surface** | `{req.surface}` |
| **2. Data Sources** | `{req.sources}` |
| **3. Multi-Agent Specialist Routing** | `{req.multi_agent}` |
| **4. Conversation & Preference Memory** | `{req.memory}` |
| **5. SQL Guardrails & Determinism** | `{req.sql_guardrails}` |
| **6. Chart & Visualization Engine** | `{req.charts}` |
| **7. Security & RLS/CLS Delegation** | `{req.auth_mode}` |
| **8. Engineering & Operations Appetite** | `{req.ops_appetite}` |

---

## 2. Mandatory Enterprise Architectural Guardrails

{guardrail_bullets}

---

## 3. Step-by-Step Production Setup Commands

```bash
{commands_block}
```
"""


def _prompt_choice(question: str, options: list[tuple[str, str]], default_idx: int = 0) -> str:
    print(f"\n{question}")
    for idx, (key, desc) in enumerate(options, start=1):
        marker = " (default)" if (idx - 1) == default_idx else ""
        print(f"  [{idx}] {key}: {desc}{marker}")
    raw = input(f"Select [1-{len(options)}] (Enter for {default_idx + 1}): ").strip()
    if not raw:
        return options[default_idx][0]
    try:
        choice = int(raw)
        if 1 <= choice <= len(options):
            return options[choice - 1][0]
    except ValueError:
        for key, _ in options:
            if raw.lower() == key.lower():
                return key
    return options[default_idx][0]


def run_interactive_wizard() -> tuple[EnterpriseRequirements, str, str]:
    print("=" * 78)
    print(" Google Cloud Conversational Analytics — Enterprise Option Advisor")
    print("=" * 78)
    surface = _prompt_choice(
        "1. Where will business users primarily interact with Conversational Analytics?",
        [
            ("native_console", "Looker UI, BigQuery Studio, Gemini Enterprise, or Looker Iframe Embed"),
            ("custom_portal", "Custom Web Portal, Looker Extension, Customer Portal, or Slack/Teams Bot"),
            ("multi_agent_copilot", "Custom Multi-Agent Copilot, IDE/CLI via MCP, or Cross-Domain Workflow"),
        ],
    )
    sources = _prompt_choice(
        "2. Which data sources must be queried?",
        [
            ("single_source", "Looker Explores OR BigQuery tables inside the native console"),
            ("ca_api_sources", "Looker (<=5 Explores/agent), BigQuery, AlloyDB, Spanner, or Cloud SQL via API"),
            ("cross_platform", "Looker MCP + Knowledge Catalog MCP + BigQuery + External APIs / Unstructured RAG"),
        ],
    )
    multi_agent_str = _prompt_choice(
        "3. Do you require hierarchical specialist sub-agents (Orchestrator + Looker + SQL + Chart specialists)?",
        [
            ("no", "Single managed domain agent is sufficient"),
            ("yes", "Yes — route across specialist sub-agents and MCP servers"),
        ],
    )
    memory = _prompt_choice(
        "4. What type of conversation state and user preference memory is required?",
        [
            ("native_thread", "Console thread history or native CA API ConversationReference (zero Firestore)"),
            ("semantic_vector", "Two-Tier Firestore 768-dim KNN Vector Memory (GLOBAL vs AGENT_SPECIFIC) or Vertex Memory Bank"),
        ],
    )
    sql_guardrails = _prompt_choice(
        "5. What level of SQL execution guardrails is mandated by your security/FinOps team?",
        [
            ("managed", "Standard BigQuery quotas, Looker always_filter, or parameterized secure views"),
            ("deterministic_ast", "3-Layer Deterministic Guardrails (sqlglot AST, 10GB dry-run cap, 45s timeout, Attested SQL)"),
        ],
    )
    charts = _prompt_choice(
        "6. Which visualization format does your frontend require?",
        [
            ("native_or_vega", "Native Looker/BigQuery charts or CA API Vega-Lite v5 JSON specs"),
            ("apache_echarts", "Custom Apache ECharts JSON + Vega-Lite + Looker embed/drill URLs"),
        ],
    )
    auth_mode = _prompt_choice(
        "7. How should data permissions (RLS / CLS) be enforced?",
        [
            ("user_oauth", "Per-user OAuth 2.0 identity passthrough (BigQuery RLS/CLS & Looker access_filter)"),
            ("service_account", "Dedicated backend Service Account"),
        ],
    )
    ops_appetite = _prompt_choice(
        "8. What level of backend infrastructure does your team want to operate?",
        [
            ("zero_code", "Zero custom backend code (focus 100% on LookML, BigQuery metadata & Knowledge Catalog)"),
            ("stateless_proxy", "Thin stateless FastAPI proxy on Cloud Run (zero google-adk, zero Firestore)"),
            ("full_agentops", "Full 3-Project AgentOps platform on Cloud Run Multi-Container or Vertex AI Agent Engine"),
        ],
    )
    project_id = input("\nTarget GCP Project ID [your-gcp-project-id]: ").strip() or "your-gcp-project-id"
    region = input("Target GCP Region [us-central1]: ").strip() or "us-central1"

    return (
        EnterpriseRequirements(
            surface=surface,
            sources=sources,
            multi_agent=(multi_agent_str == "yes"),
            memory=memory,
            sql_guardrails=sql_guardrails,
            charts=charts,
            auth_mode=auth_mode,
            ops_appetite=ops_appetite,
        ),
        project_id,
        region,
    )


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Enterprise Option Advisor & Setup Generator for Conversational Analytics on GCP."
    )
    parser.add_argument(
        "--surface",
        choices=["native_console", "custom_portal", "multi_agent_copilot"],
        help="Primary UI surface.",
    )
    parser.add_argument(
        "--sources",
        choices=["single_source", "ca_api_sources", "cross_platform"],
        help="Data sources required.",
    )
    parser.add_argument(
        "--multi-agent",
        choices=["true", "false", "yes", "no"],
        default="false",
        help="Whether specialist multi-agent routing is required.",
    )
    parser.add_argument(
        "--memory",
        choices=["native_thread", "semantic_vector"],
        default="native_thread",
        help="Conversation and user preference memory model.",
    )
    parser.add_argument(
        "--sql-guardrails",
        choices=["managed", "deterministic_ast"],
        default="managed",
        help="SQL guardrail enforcement level.",
    )
    parser.add_argument(
        "--charts",
        choices=["native_or_vega", "apache_echarts"],
        default="native_or_vega",
        help="Chart rendering engine.",
    )
    parser.add_argument(
        "--auth-mode",
        choices=["user_oauth", "service_account"],
        default="user_oauth",
        help="Row-level and column-level security authentication mode.",
    )
    parser.add_argument(
        "--ops-appetite",
        choices=["zero_code", "stateless_proxy", "full_agentops"],
        default="zero_code",
        help="Operational appetite for backend infrastructure.",
    )
    parser.add_argument(
        "--project-id",
        default="your-gcp-project-id",
        help="Target GCP Project ID for generated commands.",
    )
    parser.add_argument(
        "--region",
        default="us-central1",
        help="Target GCP Region for generated commands.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output recommendation as JSON.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional path to write the Markdown setup runbook.",
    )

    args = parser.parse_args(argv)

    if args.surface is None and args.sources is None and sys.stdin.isatty():
        req, project_id, region = run_interactive_wizard()
    else:
        req = EnterpriseRequirements(
            surface=args.surface or "native_console",
            sources=args.sources or "single_source",
            multi_agent=args.multi_agent.lower() in ("true", "yes"),
            memory=args.memory,
            sql_guardrails=args.sql_guardrails,
            charts=args.charts,
            auth_mode=args.auth_mode,
            ops_appetite=args.ops_appetite,
        )
        project_id = args.project_id
        region = args.region

    rec = evaluate_option(req, project_id=project_id, region=region)

    if args.json:
        print(
            json.dumps(
                {"requirements": asdict(req), "recommendation": asdict(rec)},
                indent=2,
            )
        )
        return 0

    markdown = format_markdown_report(req, rec)
    if args.output:
        args.output.write_text(markdown, encoding="utf-8")
        print(f"Wrote enterprise recommendation and setup runbook to {args.output}")
    else:
        print(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
