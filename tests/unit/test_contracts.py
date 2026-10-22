from __future__ import annotations

import json
import tempfile
from pathlib import Path
import unittest

from agentic_framework.contracts import evaluate_contract, load_contract
from agentic_framework.diagnostics import FrameworkError


ROOT = Path(__file__).resolve().parents[2]


def minimal_contract(rule: dict) -> dict:
    return {
        "contract": "agentic-contract/v0.1",
        "artifact_format": "fixture/v0.1",
        "root": rule,
    }


class ContractDefinitionTests(unittest.TestCase):
    def load_value(self, value: dict):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "contract.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            return load_contract(path)

    def assert_definition_error(self, value: dict) -> None:
        with self.assertRaises(FrameworkError) as raised:
            self.load_value(value)
        self.assertEqual("CONTRACT_DEFINITION", raised.exception.code)

    def test_all_five_internal_contracts_load(self) -> None:
        paths = sorted((ROOT / "contracts").glob("*.contract.json"))
        self.assertEqual(5, len(paths))
        for path in paths:
            with self.subTest(path=path.name):
                load_contract(path)

    def test_json_schema_marker_is_rejected(self) -> None:
        with self.assertRaises(FrameworkError) as raised:
            load_contract(ROOT / "tests/fixtures/contracts/unsupported-schema.contract.json")
        self.assertEqual("CONTRACT_DEFINITION", raised.exception.code)
        self.assertIn("$schema", raised.exception.message)

    def test_artifact_format_must_bind_required_metadata_format(self) -> None:
        contract = {
            "contract": "agentic-contract/v0.1",
            "artifact_format": "fixture/v0.1",
            "root": {
                "kind": "object",
                "fields": {
                    "format": {
                        "kind": "string",
                        "required": True,
                        "equals": "different/v0.1",
                    }
                },
            },
        }
        self.assert_definition_error(contract)

    def test_duplicate_json_keys_are_rejected(self) -> None:
        duplicate = '''{
          "contract": "agentic-contract/v0.1",
          "artifact_format": "fixture/v0.1",
          "artifact_format": "different/v0.1",
          "root": {"kind": "object"}
        }'''
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "contract.json"
            path.write_text(duplicate, encoding="utf-8")
            with self.assertRaises(FrameworkError) as raised:
                load_contract(path)
        self.assertEqual("CONTRACT_DEFINITION", raised.exception.code)
        self.assertIn("duplicate JSON key", raised.exception.message)

    def test_unknown_rule_key_kind_and_semantic_are_rejected(self) -> None:
        cases = (
            {"kind": "string", "pattern": ".*"},
            {"kind": "number"},
            {"kind": "string", "semantic": "email"},
        )
        for rule in cases:
            with self.subTest(rule=rule):
                self.assert_definition_error(minimal_contract(rule))

    def test_keyword_applicability_is_closed(self) -> None:
        cases = (
            {"kind": "string", "items": {"kind": "string"}},
            {"kind": "array", "items": {"kind": "string"}, "fields": {}},
            {"kind": "object", "unique": True},
            {"kind": "integer", "min_length": 1},
            {"kind": "string", "min_value": 1},
            {"kind": "string", "required": True},
        )
        for rule in cases:
            with self.subTest(rule=rule):
                self.assert_definition_error(minimal_contract(rule))

    def test_conflicting_and_invalid_bounds_are_rejected(self) -> None:
        cases = (
            {"kind": "string", "allowed": ["a"], "equals": "a"},
            {"kind": "string", "allowed": ["a", "a"]},
            {"kind": "string", "min_length": 2, "max_length": 1},
            {"kind": "integer", "min_value": 2, "max_value": 1},
            {
                "kind": "array",
                "items": {"kind": "string"},
                "min_items": 2,
                "max_items": 1,
            },
        )
        for rule in cases:
            with self.subTest(rule=rule):
                self.assert_definition_error(minimal_contract(rule))


class ContractEvaluationTests(unittest.TestCase):
    def test_nested_fields_and_unknown_fields(self) -> None:
        contract = minimal_contract(
            {
                "kind": "object",
                "allow_unknown": False,
                "fields": {
                    "name": {"kind": "string", "required": True, "min_length": 1},
                    "count": {"kind": "integer", "required": True, "min_value": 1},
                },
            }
        )
        diagnostics = evaluate_contract(
            {"name": "", "count": True, "extra": 1}, contract, display_path="x.md"
        )
        self.assertEqual(
            ["FIELD_MIN_LENGTH", "FIELD_TYPE", "FIELD_UNKNOWN"],
            sorted(item.code for item in diagnostics),
        )

    def test_closed_semantics(self) -> None:
        cases = (
            ("artifact-id", "TASK-001", False),
            ("artifact-id", "task-001", True),
            ("skill-name", "task-definition", False),
            ("skill-name", "Task Definition", True),
            ("rfc3339-offset", "2026-10-22T12:00:00-05:00", False),
            ("rfc3339-offset", "2026-10-22T12:00:00", True),
            ("rfc3339-offset", "2026-02-30T12:00:00-05:00", True),
            ("repo-relative-path", "docs/file.md", False),
            ("repo-relative-path", "C:outside.txt", True),
        )
        for semantic, value, expect_error in cases:
            with self.subTest(semantic=semantic, value=value):
                contract = minimal_contract({"kind": "string", "semantic": semantic})
                diagnostics = evaluate_contract(value, contract, display_path="x.md")
                self.assertEqual(expect_error, bool(diagnostics))

    def test_diagnostics_have_stable_order(self) -> None:
        contract = minimal_contract(
            {
                "kind": "object",
                "allow_unknown": False,
                "fields": {
                    "z": {"kind": "string", "required": True},
                    "a": {"kind": "string", "required": True},
                },
            }
        )
        first = evaluate_contract({}, contract, display_path="x.md")
        second = evaluate_contract({}, contract, display_path="x.md")
        self.assertEqual([item.render() for item in first], [item.render() for item in second])
        self.assertEqual(["a", "z"], [item.location for item in first])


if __name__ == "__main__":
    unittest.main()
