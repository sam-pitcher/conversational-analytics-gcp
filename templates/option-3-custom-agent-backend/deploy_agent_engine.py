#!/usr/bin/env python3
"""Deploy the Option 3 ADK Custom Agent to Vertex AI Agent Engine.

Usage:
    export GCP_PROJECT_ID="your-project"
    export GCP_LOCATION="us-central1"
    export VERTEX_STAGING_BUCKET="gs://your-staging-bucket"
    python3 deploy_agent_engine.py
"""

from __future__ import annotations

import vertexai
from vertexai import agent_engines
from vertexai.preview.reasoning_engines import AdkApp

from app.agents.root_agent import build_root_agent
from app.config import settings


def deploy() -> None:
    """Package and deploy the ADK Root Agent to Vertex AI Agent Engine."""
    vertexai.init(
        project=settings.gcp_project_id,
        location=settings.gcp_location,
        staging_bucket=settings.vertex_staging_bucket,
    )

    root_agent = build_root_agent()
    adk_app = AdkApp(
        agent=root_agent,
        enable_tracing=True,
    )

    remote_agent = agent_engines.create(
        adk_app,
        display_name="enterprise-conversational-analytics-orchestrator",
        description=(
            "Option 3 Custom Conversational Analytics Orchestrator combining "
            "OKF Attested Computations, Knowledge Catalog MCP, Looker MCP, "
            "BigQuery SQL, Configurable Domain Skills, A2A, and Vertex AI Memory Bank."
        ),
        requirements=[
            "google-adk>=1.0.0",
            "google-cloud-aiplatform[adk,agent_engines]>=1.88.0",
            "google-cloud-bigquery>=3.25.0",
            "google-cloud-dataplex>=2.4.0",
            "google-cloud-firestore>=2.16.0",
            "looker-sdk>=24.18.0",
            "sqlglot>=25.20.0",
            "pyyaml>=6.0.1",
            "httpx>=0.27.0",
        ],
        extra_packages=["app", "skills", "config"],
    )
    print(f"Successfully deployed to Vertex AI Agent Engine: {remote_agent.resource_name}")


if __name__ == "__main__":
    deploy()
