"""Configuration settings and request-scoped ContextVars for Option 3 Custom Agent Backend."""

from __future__ import annotations

from contextvars import ContextVar
import os
from pathlib import Path
from typing import Any, Literal, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
import yaml

# Request-scoped ContextVars for strict concurrent tenant isolation (TDD §2.1.3, §7.2, §9.2)
current_user_id: ContextVar[str] = ContextVar("current_user_id", default="anonymous")
bq_user_token: ContextVar[Optional[str]] = ContextVar("bq_user_token", default=None)
looker_user_token: ContextVar[Optional[str]] = ContextVar("looker_user_token", default=None)


class Settings(BaseSettings):
    """Environment-driven settings for the Custom ADK / Agent Engine Backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 3-Project Separation of Duties (Platform Project, Data Project, Execution Project)
    gcp_project_id: str = "your-gcp-project-id"
    bq_data_project_id: str = ""
    bq_execution_project_id: str = ""
    gcp_location: str = "us-central1"
    vertex_staging_bucket: str = "gs://your-agent-engine-staging-bucket"

    # Primary Data Source Mode:
    # - "looker":   Knowledge Catalog MCP (Business Glossaries & Explore discovery) + Looker MCP (LookML queries)
    # - "bigquery": Knowledge Catalog MCP (Glossaries, lookupContext & [SQL MAPPING RULE]) + BigQuery SQL execution
    # - "hybrid":   Both Looker (looker_agent) and BigQuery (query_agent) active
    datasource_mode: Literal["looker", "bigquery", "hybrid"] = "hybrid"

    # Zero-Trust Dataset Silo Guardrail & Pluggable BigQuery Auth Mode
    target_datasets: str = "curated_analytics,thelook_ecommerce"
    bq_auth_mode: Literal["USER_DELEGATION", "SERVICE_ACCOUNT"] = "USER_DELEGATION"
    bq_query_timeout_seconds: float = 45.0

    # Two-Tier Federated Business Glossary URIs
    global_glossary_id: str = (
        "projects/enterprise-data-gov/locations/global/glossaries/enterprise-global-glossary"
    )
    local_glossary_id: str = ""
    agent_config_path: str = "config/agent_config.yaml"

    gemini_model: str = "gemini-2.5-pro"
    agent_engine_id: str = ""
    enable_vertex_memory_bank: bool = False

    # Two-Tier Firestore Native Memory & Vector Search settings
    adk_storage_mode: Literal["FIRESTORE", "VERTEX_MEMORY_BANK", "IN_MEMORY"] = "IN_MEMORY"
    firestore_database: str = "conversational-analytics-platform"
    embedding_model: str = "text-embedding-005"
    embedding_dimensions: int = 768

    # Looker MCP & Knowledge Catalog MCP settings (Managed Remote vs. MCP Toolbox Sidecar)
    mcp_toolbox_url: str = "http://127.0.0.1:5000"
    enable_mcp_toolbox: bool = False

    # 1. Looker MCP & Looker Semantic Layer settings (`looker-mcp-skill`)
    enable_looker_mcp: bool = False
    looker_mcp_mode: Literal["looker_managed_remote", "mcp_toolbox_sidecar"] = (
        "looker_managed_remote"
    )
    looker_instance_uri: str = ""
    looker_mcp_url: str = ""
    looker_client_id: str = ""
    looker_client_secret: str = ""
    looker_access_token: str = ""
    enable_looker_mcp_content_creation: bool = False
    enable_looker_mcp_dev_tools: bool = False

    # 2. Google Cloud Knowledge Catalog MCP Server settings
    enable_knowledge_catalog_mcp: bool = False
    knowledge_catalog_mcp_mode: Literal["cloud_remote", "mcp_toolbox_sidecar"] = (
        "cloud_remote"
    )
    knowledge_catalog_mcp_url: str = "https://dataplex.googleapis.com/mcp"
    knowledge_catalog_data_products_mcp_url: str = (
        "https://dataplex.googleapis.com/mcp/data-products"
    )

    # 3. Google Cloud Data Lineage Remote MCP settings
    enable_data_lineage_mcp: bool = False
    data_lineage_mcp_url: str = "https://datalineage.googleapis.com/mcp"

    knowledge_catalog_location: str = "us"
    knowledge_catalog_context_budget: int = 4000
    knowledge_catalog_context_set_id: str = ""
    knowledge_catalog_cache_ttl_seconds: int = 300

    # Enterprise Security, Rate Limiting & AgentOps Observability settings
    rate_limit_requests_per_minute: int = 60
    enable_model_armor: bool = False
    model_armor_template_name: str = ""
    enable_structured_json_logs: bool = False
    enable_bq_logs: bool = False
    bq_log_dataset: str = "adk_logs"
    bq_log_table: str = "conversational_analytics_production_logs"
    central_trace_project_id: str = ""

    # Guardrails & OKF Attestation
    bq_max_bytes_billed: int = 10_737_418_240  # 10 GB default cap
    okf_bundle_path: str = "../../okf-bundles/conversational-analytics-gcp"

    @property
    def effective_data_project_id(self) -> str:
        """Return Project #1 (Data & Semantic Layer Project) ID."""
        return self.bq_data_project_id or self.gcp_project_id

    @property
    def effective_execution_project_id(self) -> str:
        """Return Project #2 (BigQuery Slot Execution & Billing Project) ID."""
        return self.bq_execution_project_id or self.gcp_project_id

    @property
    def effective_looker_mcp_url(self) -> str:
        """Resolve Looker MCP endpoint for either Looker-Managed Remote (`/mcp`) or Sidecar (`:5000/mcp`)."""
        if self.looker_mcp_url:
            return self.looker_mcp_url.rstrip("/")
        if self.looker_mcp_mode == "looker_managed_remote" and self.looker_instance_uri:
            return f"{self.looker_instance_uri.rstrip('/')}/mcp"
        return f"{self.mcp_toolbox_url.rstrip('/')}/mcp"

    @property
    def parsed_target_datasets(self) -> list[str]:
        """Return list of approved BigQuery datasets for the Zero-Trust Dataset Silo Guardrail."""
        return [d.strip() for d in self.target_datasets.split(",") if d.strip()]

    def load_agent_yaml(self) -> dict[str, Any]:
        """Load `config/agent_config.yaml` if present."""
        path = Path(self.agent_config_path)
        if not path.exists():
            return {}
        with path.open("r", encoding="utf-8") as handle:
            return yaml.safe_load(handle) or {}

    def render_system_instruction(self, override_template: Optional[str] = None) -> str:
        """Render the dynamic system instruction with `{{GLOBAL_GLOSSARY_ID}}`, `{{LOCAL_GLOSSARY_ID}}`, and `{{TARGET_DATASETS}}`."""
        yaml_cfg = self.load_agent_yaml()
        template = (
            override_template
            or yaml_cfg.get("system_instruction_template")
            or "You are an enterprise Conversational Analytics Orchestrator."
        )
        global_glossary = yaml_cfg.get("global_glossary_id") or self.global_glossary_id
        local_glossary = yaml_cfg.get("local_glossary_id") or self.local_glossary_id
        datasets = ", ".join(self.parsed_target_datasets)
        return (
            template.replace("{{GLOBAL_GLOSSARY_ID}}", str(global_glossary))
            .replace("{{LOCAL_GLOSSARY_ID}}", str(local_glossary))
            .replace("{{TARGET_DATASETS}}", datasets)
        )


settings = Settings()

# Configure google-genai / google-adk environment variables for Vertex AI when no API key is explicitly set
if not os.environ.get("GOOGLE_API_KEY") and not os.environ.get("GEMINI_API_KEY"):
    os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
    if settings.gcp_project_id and settings.gcp_project_id != "your-gcp-project-id":
        os.environ.setdefault("GOOGLE_CLOUD_PROJECT", settings.gcp_project_id)
    if settings.gcp_location:
        os.environ.setdefault(
            "GOOGLE_CLOUD_LOCATION",
            "us-central1" if settings.gcp_location == "global" else settings.gcp_location,
        )
