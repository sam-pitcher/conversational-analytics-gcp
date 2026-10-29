"""Unit tests for Option 1 Semantic Readiness Auditor, Knowledge Catalog Bootstrapper & Option Advisor."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

OPTION1_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = OPTION1_ROOT.parent.parent


def _load_module(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


audit_mod = _load_module(
    "audit_semantic_readiness",
    OPTION1_ROOT / "scripts" / "audit_semantic_readiness.py",
)
bootstrap_mod = _load_module(
    "bootstrap_knowledge_catalog",
    OPTION1_ROOT / "scripts" / "bootstrap_knowledge_catalog.py",
)
advisor_mod = _load_module(
    "ca_option_advisor",
    REPO_ROOT / "scripts" / "ca_option_advisor.py",
)


class TestReadinessBootstrapAndAdvisor(unittest.TestCase):
    def test_curated_sample_lookml_scores_100(self) -> None:
        report = audit_mod.audit_lookml_text(audit_mod.SAMPLE_LOOKML_CONTENT)
        self.assertEqual(report.total_score, 100)
        self.assertTrue(report.passed)

    def test_uncurated_lookml_fails_gate(self) -> None:
        bad_lookml = """
        explore: raw_orders {}
        view: raw_orders {
          dimension: order_id { type: number sql: ${TABLE}.id ;; }
          measure: total { type: sum sql: ${TABLE}.amount ;; }
        }
        """
        report = audit_mod.audit_lookml_text(bad_lookml, min_score=80)
        self.assertFalse(report.passed)
        self.assertLess(report.total_score, 50)

    def test_knowledge_catalog_seed_yaml_validates_cleanly(self) -> None:
        seed_path = OPTION1_ROOT / "config" / "knowledge_catalog_seed.yaml"
        seed = bootstrap_mod._load_seed_file(seed_path)
        res = bootstrap_mod.validate_and_build_payloads(seed, override_project_id="ent-data-prod")
        self.assertTrue(res.valid, f"Unexpected validation errors: {res.errors}")
        self.assertEqual(res.glossary_count, 2)
        self.assertEqual(res.term_count, 4)
        self.assertEqual(res.context_set_count, 1)

    def test_missing_sql_mapping_rule_is_rejected(self) -> None:
        invalid_seed = {
            "project_id": "test-proj",
            "location": "us-central1",
            "glossaries": [
                {
                    "glossary_id": "bad-glossary",
                    "terms": [
                        {
                            "term_id": "bad_term",
                            "description": "Missing the mandatory 4-part SQL mapping rule block.",
                        }
                    ],
                }
            ],
            "context_sets": [],
        }
        res = bootstrap_mod.validate_and_build_payloads(invalid_seed)
        self.assertFalse(res.valid)
        self.assertTrue(any("[SQL MAPPING RULE]" in e for e in res.errors))

    def test_global_context_set_location_is_rejected(self) -> None:
        seed_path = OPTION1_ROOT / "config" / "knowledge_catalog_seed.yaml"
        seed = bootstrap_mod._load_seed_file(seed_path)
        res = bootstrap_mod.validate_and_build_payloads(
            seed, override_project_id="ent-data-prod", override_location="global"
        )
        self.assertFalse(res.valid)
        self.assertTrue(any("regional" in e for e in res.errors))

    def test_option_advisor_routes_option_1_2_and_3(self) -> None:
        # Option 1 (OOTB)
        r1 = advisor_mod.evaluate_option(advisor_mod.EnterpriseRequirements())
        self.assertEqual(r1.option_id, 1)
        self.assertEqual(r1.template_dir, "templates/option-1-ootb-setup")

        # Option 2 (Direct CA API)
        r2 = advisor_mod.evaluate_option(
            advisor_mod.EnterpriseRequirements(
                surface="custom_portal",
                sources="ca_api_sources",
                ops_appetite="stateless_proxy",
            )
        )
        self.assertEqual(r2.option_id, 2)
        self.assertEqual(r2.template_dir, "templates/option-2-ca-api-backend")

        # Option 3 (Custom ADK + Dual-MCP)
        r3 = advisor_mod.evaluate_option(
            advisor_mod.EnterpriseRequirements(
                surface="multi_agent_copilot",
                sources="cross_platform",
                multi_agent=True,
                memory="semantic_vector",
                sql_guardrails="deterministic_ast",
            )
        )
        self.assertEqual(r3.option_id, 3)
        self.assertEqual(r3.template_dir, "templates/option-3-custom-agent-backend")


if __name__ == "__main__":
    unittest.main()
