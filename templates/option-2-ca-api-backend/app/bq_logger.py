import os
import json
import datetime
import uuid
from google.cloud import bigquery
from google.api_core.exceptions import NotFound

from app.config import settings

class BigQueryLogger:
    def __init__(self):
        configured_proj = (
            os.environ.get("GOOGLE_CLOUD_PROJECT")
            or os.environ.get("GCP_PROJECT_ID")
            or settings.gcp_project_id
        )
        self.project_id = (
            configured_proj
            if configured_proj and configured_proj != "your-gcp-project-id"
            else None
        )
        if not self.project_id:
            self.client = None
            return

        self.client = bigquery.Client(project=self.project_id)
        self.dataset_id = "conversation_logs"
        self.table_id = "interaction_logs"
        self.dataset_ref = self.client.dataset(self.dataset_id)
        self.table_ref = self.dataset_ref.table(self.table_id)

    def init_schema(self):
        """Initializes the dataset and table if they don't exist."""
        if not self.client:
            return

        # 1. Create Dataset if not exists
        try:
            self.client.get_dataset(self.dataset_ref)
            print(f"Dataset {self.dataset_id} already exists.")
        except NotFound:
            dataset = bigquery.Dataset(self.dataset_ref)
            dataset.location = "US" # Or your preferred location
            self.client.create_dataset(dataset)
            print(f"Dataset {self.dataset_id} created.")

        # 2. Create interaction_logs table if not exists
        interaction_schema = [
            bigquery.SchemaField("timestamp", "TIMESTAMP", mode="REQUIRED"),
            bigquery.SchemaField("conversation_id", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("message_id", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("agent_id", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("interaction_type", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("content", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("summary", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("duration", "FLOAT", mode="NULLABLE"),
            bigquery.SchemaField("part_duration", "FLOAT", mode="NULLABLE"),
            bigquery.SchemaField("total_duration", "FLOAT", mode="NULLABLE"),
            bigquery.SchemaField("user_query", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("interaction_id", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("event_id", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("raw_json", "STRING", mode="NULLABLE"),
        ]

        try:
            self.client.get_table(self.table_ref)
            print(f"Table {self.table_id} already exists.")
        except NotFound:
            table = bigquery.Table(self.table_ref, schema=interaction_schema)
            self.client.create_table(table)
            print(f"Table {self.table_id} created.")
        
        # Ensure interaction_logs has all columns (reconciliation)
        table = self.client.get_table(self.table_ref)
        existing_cols = [field.name for field in table.schema]
        new_cols = []
        for field in interaction_schema:
            if field.name not in existing_cols:
                new_cols.append(field)
        
        if new_cols:
            print(f"Adding new columns to {self.table_id}: {[f.name for f in new_cols]}")
            table.schema += new_cols
            self.client.update_table(table, ["schema"])

        # 3. Create lookml_gaps table if not exists
        gap_table_id = "lookml_gaps"
        gap_table_ref = self.dataset_ref.table(gap_table_id)
        gap_schema = [
            bigquery.SchemaField("timestamp", "TIMESTAMP", mode="REQUIRED"),
            bigquery.SchemaField("conversation_id", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("message_id", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("agent_id", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("query", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("reason", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("missing_fields", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("source", "STRING", mode="NULLABLE"), # 'auto' or 'manual'
        ]

        try:
            self.client.get_table(gap_table_ref)
            print(f"Table {gap_table_id} already exists.")
        except NotFound:
            table = bigquery.Table(gap_table_ref, schema=gap_schema)
            self.client.create_table(table)
            print(f"Table {gap_table_id} created.")

    def log_interaction(self, conversation_id, agent_id, interaction_type, content, summary=None, duration=None, part_duration=None, total_duration=None, message_id=None, user_query=None, interaction_id=None, raw_json=None):
        """Inserts a log record into BigQuery."""
        if not self.client:
            return

        rows_to_insert = [
            {
                "timestamp": datetime.datetime.utcnow().isoformat(),
                "conversation_id": conversation_id,
                "message_id": message_id,
                "user_query": user_query,
                "agent_id": agent_id,
                "interaction_type": interaction_type,
                "content": str(content) if content else None,
                "summary": summary,
                "duration": duration,
                "part_duration": part_duration,
                "total_duration": total_duration,
                "interaction_id": interaction_id,
                "event_id": str(uuid.uuid4()),
                "raw_json": json.dumps(raw_json) if raw_json else None
            }
        ]
        
        print(f"DEBUG: Inserting into {self.table_ref}")

        try:
            errors = self.client.insert_rows_json(self.table_ref, rows_to_insert)
            if errors:
                print(f"Encountered errors while inserting rows: {errors}")
            else:
                print(f"Logged {interaction_type} to BigQuery.")
        except NotFound:
            print(f"Table {self.table_id} not found. Attempting to initialize schema...")
            self.init_schema()
            # Retry once
            try:
                errors = self.client.insert_rows_json(self.table_ref, rows_to_insert)
                if errors:
                    print(f"Retry failed with errors: {errors}")
                else:
                    print(f"Successfully logged {interaction_type} after schema initialization.")
            except Exception as e:
                print(f"Failed to log to BigQuery even after retry: {e}")
        except Exception as e:
            print(f"An unexpected error occurred during BigQuery logging: {e}")

    def log_lookml_gap(self, conversation_id, agent_id, query, reason=None, missing_fields=None, source="auto", message_id=None):
        """Logs a LookML modeling gap."""
        if not self.client:
            return

        table_ref = self.dataset_ref.table("lookml_gaps")
        rows_to_insert = [
            {
                "timestamp": datetime.datetime.utcnow().isoformat(),
                "conversation_id": conversation_id,
                "message_id": message_id,
                "agent_id": agent_id,
                "query": query,
                "reason": reason,
                "missing_fields": missing_fields,
                "source": source
            }
        ]

        errors = self.client.insert_rows_json(table_ref, rows_to_insert)
        if errors:
            print(f"Encountered errors while logging LookML gap: {errors}")
        else:
            print(f"Logged LookML gap ({source}) to BigQuery.")

# Generic singleton instance
bq_logger = BigQueryLogger()
