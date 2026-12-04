"""Configuration settings for Option 2 Conversational Analytics API Backend."""

from __future__ import annotations

from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven settings for the CA API backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gcp_project_id: str = "your-gcp-project-id"
    gcp_location: str = "global"

    # DataAgent & Reasoning settings
    ca_data_agent_id: str = "sales_analytics_agent"
    ca_context_version: Literal["STAGING", "PUBLISHED"] = "STAGING"
    ca_default_mode: Literal["stateful", "stateless_agent", "inline"] = "stateful"
    ca_thinking_mode: Literal["UNSPECIFIED", "FAST", "THINKING"] = "THINKING"
    ca_system_instruction: str = (
        "You are a precise enterprise data analytics assistant. "
        "Always exclude Cancelled and Returned orders when calculating net revenue."
    )
    ca_stream_timeout_seconds: float = 300.0
    ca_max_history_turns: int = 20
    ca_enable_python_analysis: bool = True
    bq_max_billed_bytes: int = 10_737_418_240  # 10 GB default per-query dry-run byte cap

    # Data source configuration
    ca_datasource_type: Literal["bigquery", "looker"] = "bigquery"
    bq_tables: str = (
        "bigquery-public-data.thelook_ecommerce.order_items,"
        "bigquery-public-data.thelook_ecommerce.products"
    )

    # Enterprise Security, Rate Limiting & Observability settings
    rate_limit_requests_per_minute: int = 60
    enable_model_armor: bool = False
    model_armor_template_name: str = ""
    enable_structured_json_logs: bool = False
    enable_bq_logging: bool = True
    central_trace_project_id: str = ""

    # Looker settings
    # Engine selection when CA_DATASOURCE_TYPE=looker:
    #   - "gcp_ca_api": Calls geminidataanalytics.googleapis.com with LookerExploreReference
    #   - "looker_api": Calls Looker's native /api/4.0/conversational_analytics/chat streaming endpoint
    looker_ca_engine: Literal["gcp_ca_api", "looker_api"] = "gcp_ca_api"
    looker_instance_uri: str = ""
    looker_model: str = ""
    looker_explore: str = ""
    looker_agent_id: str = ""
    looker_enable_dev_mode: bool = False
    # Looker 4.0 POST /conversational_analytics/chat does NOT auto-persist turns;
    # keep enabled so the backend calls POST /conversations/{id}/messages after each turn.
    looker_auto_persist_messages: bool = True
    looker_auth_type: Literal["oauth", "api_key"] = "api_key"
    looker_client_id: str = ""
    looker_client_secret: str = ""

    # Operational Database settings (for /v1/db/query-data: AlloyDB, Spanner, Cloud SQL)
    db_context_set_id: str = ""
    db_parameterized_secure_views_only: bool = True

    @property
    def parent(self) -> str:
        """Return resource parent path projects/{project}/locations/{location}."""
        return f"projects/{self.gcp_project_id}/locations/{self.gcp_location}"

    @property
    def data_agent_name(self) -> str:
        """Return full resource name of the default DataAgent."""
        return f"{self.parent}/dataAgents/{self.ca_data_agent_id}"

    @property
    def parsed_bq_tables(self) -> list[tuple[str, str, str]]:
        """Parse comma-separated project.dataset.table strings into 3-tuples."""
        results: list[tuple[str, str, str]] = []
        for raw in self.bq_tables.split(","):
            item = raw.strip()
            if not item:
                continue
            parts = item.split(".")
            if len(parts) != 3:
                raise ValueError(
                    f"Invalid BigQuery table reference '{item}'. Expected 'project.dataset.table'."
                )
            results.append((parts[0], parts[1], parts[2]))
        return results


settings = Settings()
