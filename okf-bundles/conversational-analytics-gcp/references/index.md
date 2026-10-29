# References, Skills & Attesters

Reference matrices, quotas, error catalogs, execution skills, and deterministic attester scripts supporting the GCP Conversational Analytics OKF bundle.

## Reference Concepts in this Directory

- [IAM Roles & Permissions Matrix (`iam_roles_matrix`)](iam_roles_matrix.md) — Complete IAM reference for `geminidataanalytics` roles, BigQuery roles, Looker permissions, and Vertex AI Agent Engine roles.
- [Quotas, Limits & Error Troubleshooting (`quotas_limits_and_errors`)](quotas_limits_and_errors.md) — API quotas, structural limits (5 Explores per agent, 300s stream timeout, 50K Looker cells), regional availability, and error troubleshooting catalog.

## Subdirectories

- [Execution Skills (`skills/`)](skills/index.md) — Actionable playbooks for selecting options, authoring TDDs, and executing BigQuery and Looker attested computations.
  - [Assess & Setup the Right Conversational Analytics Option (`assess-and-setup-option`)](skills/assess-and-setup-option.md)
  - [Author a Conversational Analytics Technical Design Document (`write-ca-tdd`)](skills/write-ca-tdd.md)
  - [Run on BigQuery (`run-on-bq`)](skills/run-on-bq.md)
  - [Run on Looker (`run-on-looker`)](skills/run-on-looker.md)
- **Attesters (`attesters/`)**:
  - `attesters/sql-equality.py` — Deterministic Python verification script for SQL equivalence and schema validation.

## Related Sections

- [Bundle Index](../index.md)
- [Attested Computations](../computations/index.md)
