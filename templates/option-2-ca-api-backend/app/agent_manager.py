"""Provisioning, Context Management & IAM Sharing for CA API DataAgents."""

from __future__ import annotations

from typing import Optional
from google.cloud import geminidataanalytics
from google.iam.v1 import iam_policy_pb2, policy_pb2
from google.protobuf import field_mask_pb2

from app.auth import get_data_agent_client
from app.config import Settings, settings


def build_datasource_references(
    cfg: Settings = settings,
    datasource_type_override: Optional[str] = None,
) -> geminidataanalytics.DatasourceReferences:
    """Build DatasourceReferences for BigQuery tables or Looker Explores (max 5 Explores)."""
    ds_type = datasource_type_override or cfg.ca_datasource_type
    if ds_type == "looker":
        if not cfg.looker_instance_uri or not cfg.looker_model or not cfg.looker_explore:
            raise ValueError(
                "LOOKER_INSTANCE_URI, LOOKER_MODEL, and LOOKER_EXPLORE must be set for Looker datasource."
            )
        explores = [e.strip() for e in cfg.looker_explore.split(",") if e.strip()]
        if len(explores) > 5:
            raise ValueError(
                f"CA API supports at most 5 Looker Explores per DataAgent (got {len(explores)})."
            )
        return geminidataanalytics.DatasourceReferences(
            looker=geminidataanalytics.LookerExploreReferences(
                explore_references=[
                    geminidataanalytics.LookerExploreReference(
                        looker_instance_uri=cfg.looker_instance_uri,
                        lookml_model=cfg.looker_model,
                        explore=explore_name,
                    )
                    for explore_name in explores
                ]
            )
        )

    table_refs = [
        geminidataanalytics.BigQueryTableReference(
            project_id=proj,
            dataset_id=dataset,
            table_id=table,
        )
        for proj, dataset, table in cfg.parsed_bq_tables
    ]
    return geminidataanalytics.DatasourceReferences(
        bq=geminidataanalytics.BigQueryTableReferences(table_references=table_refs)
    )


def build_conversation_options(
    cfg: Settings = settings,
    datasource_type_override: Optional[str] = None,
) -> geminidataanalytics.ConversationOptions:
    """Build ConversationOptions enabling Google's managed Python sandbox and BigQuery dry-run byte cap."""
    ds_type = datasource_type_override or cfg.ca_datasource_type
    options = geminidataanalytics.ConversationOptions()
    options.analysis.python.enabled = cfg.ca_enable_python_analysis
    if ds_type == "bigquery" and cfg.bq_max_billed_bytes > 0:
        options.datasource.big_query_max_billed_bytes = cfg.bq_max_billed_bytes
    return options


def create_or_update_data_agent(
    agent_id: str,
    display_name: str,
    description: str,
    system_instruction_yaml: str,
    example_queries: Optional[list[tuple[str, str]]] = None,
    publish_to_prod: bool = False,
    cfg: Settings = settings,
) -> geminidataanalytics.DataAgent:
    """Create a new DataAgent or update an existing one using an explicit FieldMask."""
    client = get_data_agent_client()
    agent_name = f"{cfg.parent}/dataAgents/{agent_id}"

    examples = [
        geminidataanalytics.ExampleQuery(
            natural_language_question=nlq,
            sql_query=sql,
        )
        for nlq, sql in (example_queries or [])
    ]

    context = geminidataanalytics.Context(
        system_instruction=system_instruction_yaml,
        datasource_references=build_datasource_references(cfg),
        example_queries=examples,
        options=build_conversation_options(cfg),
    )

    data_agent_spec = geminidataanalytics.DataAgent(
        name=agent_name,
        display_name=display_name,
        description=description,
        data_analytics_agent=geminidataanalytics.DataAnalyticsAgent(
            staging_context=context,
            published_context=context if publish_to_prod else None,
        ),
    )

    try:
        client.get_data_agent(
            request=geminidataanalytics.GetDataAgentRequest(name=agent_name)
        )
        exists = True
    except Exception:
        exists = False

    if not exists:
        return client.create_data_agent_sync(
            request=geminidataanalytics.CreateDataAgentRequest(
                parent=cfg.parent,
                data_agent_id=agent_id,
                data_agent=data_agent_spec,
            )
        )

    paths = [
        "display_name",
        "description",
        "data_analytics_agent.staging_context",
    ]
    if publish_to_prod:
        paths.append("data_analytics_agent.published_context")

    return client.update_data_agent_sync(
        request=geminidataanalytics.UpdateDataAgentRequest(
            data_agent=data_agent_spec,
            update_mask=field_mask_pb2.FieldMask(paths=paths),
        )
    )


def get_cloud_data_agent(
    agent_id: str,
    cfg: Settings = settings,
) -> geminidataanalytics.DataAgent:
    """Fetch a cloud-persisted DataAgent by ID."""
    client = get_data_agent_client()
    return client.get_data_agent(
        request=geminidataanalytics.GetDataAgentRequest(
            name=f"{cfg.parent}/dataAgents/{agent_id}"
        )
    )


def list_cloud_data_agents(
    accessible_only: bool = True,
    cfg: Settings = settings,
) -> list[dict[str, str]]:
    """List DataAgents in the project (either all agents or caller-accessible agents)."""
    client = get_data_agent_client()
    if accessible_only and hasattr(client, "list_accessible_data_agents"):
        pager = client.list_accessible_data_agents(
            request=geminidataanalytics.ListAccessibleDataAgentsRequest(
                parent=cfg.parent
            )
        )
    else:
        pager = client.list_data_agents(
            request=geminidataanalytics.ListDataAgentsRequest(parent=cfg.parent)
        )
    return [
        {
            "name": agent.name,
            "display_name": agent.display_name,
            "description": agent.description,
        }
        for agent in pager
    ]


def delete_cloud_data_agent(
    agent_id: str,
    cfg: Settings = settings,
) -> None:
    """Soft-delete a cloud-persisted DataAgent (30-day retention)."""
    client = get_data_agent_client()
    client.delete_data_agent_sync(
        request=geminidataanalytics.DeleteDataAgentRequest(
            name=f"{cfg.parent}/dataAgents/{agent_id}"
        )
    )


def grant_data_agent_iam_role(
    agent_id: str,
    member: str,
    role: str = "roles/geminidataanalytics.dataAgentUser",
    cfg: Settings = settings,
) -> policy_pb2.Policy:
    """Safely grant an IAM role on a DataAgent using the read-modify-write pattern.

    Args:
        agent_id: ID of the DataAgent resource.
        member: Principal string, e.g. 'user:alice@example.com' or 'group:analysts@example.com'.
        role: IAM role, e.g. 'roles/geminidataanalytics.dataAgentUser'.
        cfg: Application settings.
    """
    client = get_data_agent_client()
    resource_name = f"{cfg.parent}/dataAgents/{agent_id}"

    policy = client.get_iam_policy(
        request=iam_policy_pb2.GetIamPolicyRequest(resource=resource_name)
    )

    binding_found = False
    for binding in policy.bindings:
        if binding.role == role:
            if member not in binding.members:
                binding.members.append(member)
            binding_found = True
            break

    if not binding_found:
        policy.bindings.append(policy_pb2.Binding(role=role, members=[member]))

    return client.set_iam_policy(
        request=iam_policy_pb2.SetIamPolicyRequest(
            resource=resource_name,
            policy=policy,
        )
    )
